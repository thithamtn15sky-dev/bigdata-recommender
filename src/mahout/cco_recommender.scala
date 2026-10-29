import org.apache.mahout.math.cf.SimilarityAnalysis
import org.apache.mahout.math.{Matrix, RandomAccessSparseVector, SequentialAccessSparseVector,
  SparseMatrix, SparseRowMatrix, Vector}
import scala.collection.JavaConverters._
import scala.collection.mutable
import java.io.{File, PrintWriter}

def runJob(): Unit = {
  val env = sys.env
  val HDFS = "hdfs://namenode:9000/data/recommender/mahout"
  val SPLIT = env.getOrElse("SPLIT", "per_user_val")
  val SIGNAL = env.getOrElse("SIGNAL", "all")
  val KIND = env.getOrElse("K_INDICATOR", "50").toInt
  val MAX_INTER = env.getOrElse("MAX_INTERACTIONS", "500").toInt
  val TOPN = env.getOrElse("TOPN", "20").toInt
  val SEED = env.getOrElse("SEED", "1234").toInt
  val BASELINES = env.getOrElse("BASELINES", "1") == "1"
  val PARTS = env.getOrElse("PARTITIONS", "16").toInt
  val RUN = env.getOrElse("RUN", s"${SPLIT}__${SIGNAL}_k$KIND")
  val OUT = s"$HDFS/output/$RUN"
  val LOCAL = s"/workspace/results/mahout/runs/$RUN"
  require(Set("all", "positive").contains(SIGNAL), s"SIGNAL không hợp lệ: $SIGNAL")
  val MINR = if (SIGNAL == "positive") 4.0 else 0.0

  val fs = org.apache.hadoop.fs.FileSystem.get(new java.net.URI(OUT), sc.hadoopConfiguration)
  fs.delete(new org.apache.hadoop.fs.Path(OUT), true)

  val stats = mutable.LinkedHashMap[String, Any]()
  def sec(t: Long) = math.round((System.nanoTime - t) / 1e8) / 10.0
  val tAll = System.nanoTime
  stats ++= Seq("run" -> RUN, "split" -> SPLIT, "signal" -> SIGNAL, "k_indicator" -> KIND,
    "max_interactions" -> MAX_INTER, "topn" -> TOPN, "seed" -> SEED, "partitions" -> PARTS,
    "mahout_version" -> "14.1", "spark_version" -> sc.version,
    "master" -> sc.master, "app_id" -> sc.applicationId)
  println(s"\n=== RUN $RUN  (split=$SPLIT, signal=$SIGNAL, k=$KIND) ===")

  var t = System.nanoTime
  val train = sc.textFile(s"$HDFS/input/$SPLIT/train.csv", PARTS)
    .map(_.split(",")).map(a => (a(0), a(1), a(2).toDouble)).cache()
  val userIds: Array[String] = train.map(_._1).distinct.collect.sorted
  val itemIds: Array[String] = train.map(_._2).distinct.collect.sorted
  val nU = userIds.length
  val nI = itemIds.length
  val bU = sc.broadcast(userIds.zipWithIndex.toMap)
  val bI = sc.broadcast(itemIds.zipWithIndex.toMap)
  val nTrain = train.count
  stats ++= Seq("train_rows" -> nTrain, "users" -> nU, "items" -> nI, "load_seconds" -> sec(t))
  println(s"train: $nTrain dòng, $nU user, $nI item")

  val rowsR = train.map { case (u, i, r) => (bU.value(u), (bI.value(i), r)) }
    .groupByKey(PARTS)
    .map { case (u, xs) =>
      val v = new RandomAccessSparseVector(nI)
      xs.foreach { case (i, r) => v.setQuick(i, r) }
      (u, new SequentialAccessSparseVector(v): Vector)
    }.cache()
  val drmR = drmWrap(rowsR, nrow = nU, ncol = nI).checkpoint()

  val signalRows = rowsR.map { case (u, v) =>
    val a = new RandomAccessSparseVector(nI)
    v.nonZeroes.asScala.foreach(e => if (e.get >= MINR) a.setQuick(e.index, 1.0))
    (u, new SequentialAccessSparseVector(a): Vector)
  }.filter(_._2.getNumNondefaultElements > 0)
  val bDense = sc.broadcast(signalRows.keys.collect.sorted.zipWithIndex.toMap)
  val rowsA = signalRows.map { case (u, v) => (bDense.value(u), v) }
    .repartitionAndSortWithinPartitions(new org.apache.spark.HashPartitioner(PARTS)).cache()
  val nA = rowsA.count.toInt
  val drmA = drmWrap(rowsA, nrow = nA, ncol = nI).checkpoint()
  val nnzA = rowsA.map(_._2.getNumNondefaultElements.toLong).sum.toLong
  stats ++= Seq("signal_interactions" -> nnzA, "signal_users" -> nA,
    "drm_partitions" -> drmA.rdd.partitions.length)
  println(s"A = $nA × $nI (user có tín hiệu), $nnzA tương tác tín hiệu, ${drmA.rdd.partitions.length} partition")

  t = System.nanoTime
  val indicators = SimilarityAnalysis.cooccurrences(drmA, randomSeed = SEED,
    maxInterestingItemsPerThing = KIND, maxNumInteractions = MAX_INTER)
  val drmInd = indicators.head.checkpoint()
  val indLlr: Matrix = drmInd.collect
  val llrSec = sec(t)
  val llrRowsNonEmpty = (0 until nI).count(i => indLlr.viewRow(i).getNumNondefaultElements > 0)
  val llrNnz = (0 until nI).map(i => indLlr.viewRow(i).getNumNondefaultElements.toLong).sum
  stats ++= Seq("cco_seconds" -> llrSec, "llr_indicator_nnz" -> llrNnz,
    "llr_items_with_neighbors" -> llrRowsNonEmpty)
  println(s"CCO-LLR: ${llrSec}s, nnz=$llrNnz, item có láng giềng=$llrRowsNonEmpty/$nI")

  def recommend(ind: Matrix): DrmLike[Int] = {
    val bc = drmBroadcast(ind)
    val nItems = nI
    val topN = TOPN
    val minR = MINR
    drmR.mapBlock(ncol = nItems) { case (keys, block) =>
      val I = bc.value
      val out = new SparseRowMatrix(block.nrow, nItems)
      for (r <- 0 until block.nrow) {
        val row = block.viewRow(r)
        val acc = mutable.HashMap[Int, Double]()
        row.nonZeroes.asScala.foreach { e =>
          if (e.get >= minR) I.viewRow(e.index).nonZeroes.asScala.foreach { n =>
            acc(n.index) = acc.getOrElse(n.index, 0.0) + n.get
          }
        }
        row.nonZeroes.asScala.foreach(e => acc.remove(e.index))
        acc.toSeq.sortBy { case (i, s) => (-s, i) }.take(topN).foreach { case (i, s) => out(r, i) = s }
      }
      keys -> out
    }
  }

  val bUserIds = sc.broadcast(userIds)
  val bItemIds = sc.broadcast(itemIds)
  def save(drm: DrmLike[Int], name: String): Long = {
    val tt = System.nanoTime
    val lines = drm.checkpoint().rdd.map { case (u, v) =>
      val xs = v.nonZeroes.asScala.map(e => (e.index, e.get)).toSeq.sortBy { case (i, s) => (-s, i) }
      bUserIds.value(u) + "\t" + xs.map { case (i, s) => bItemIds.value(i) + ":" + f"$s%.6f" }.mkString(",")
    }
    lines.saveAsTextFile(s"$OUT/recs_$name")
    val withRecs = sc.textFile(s"$OUT/recs_$name").filter(!_.endsWith("\t")).count
    stats(s"${name}_users_with_recs") = withRecs
    stats(s"${name}_score_seconds") = sec(tt)
    println(s"  $name: ghi xong, $withRecs user có gợi ý (${sec(tt)}s)")
    withRecs
  }
  def toText(ind: Matrix, path: String): Unit = {
    val rows = (0 until nI).filter(i => ind.viewRow(i).getNumNondefaultElements > 0).map { i =>
      val xs = ind.viewRow(i).nonZeroes.asScala.map(e => (e.index, e.get)).toSeq.sortBy { case (j, s) => (-s, j) }
      itemIds(i) + "\t" + xs.map { case (j, s) => itemIds(j) + ":" + f"$s%.6f" }.mkString(",")
    }
    sc.parallelize(rows, 4).saveAsTextFile(path)
  }

  println("\n=== Chấm điểm + ghi Top-N ===")
  save(recommend(indLlr), "cco_llr")
  toText(indLlr, s"$OUT/indicator_llr")

  var indCount: Matrix = null
  if (BASELINES) {
    t = System.nanoTime
    val kk = KIND
    val pairs = rowsA.map(_._2.nonZeroes.asScala.map(_.index).toArray).filter(_.length > 1)
      .flatMap(h => for (i <- h; j <- h if i != j) yield ((i, j), 1L))
      .reduceByKey(_ + _, PARTS)
    val top = pairs.map { case ((i, j), c) => (i, (j, c)) }.groupByKey(PARTS)
      .mapValues(xs => xs.toSeq.sortBy { case (j, c) => (-c, j) }.take(kk)).collect
    indCount = new SparseMatrix(nI, nI)
    top.foreach { case (i, xs) => xs.foreach { case (j, c) => indCount(i, j) = c.toDouble } }
    stats ++= Seq("count_indicator_seconds" -> sec(t),
      "count_items_with_neighbors" -> top.length,
      "count_indicator_nnz" -> top.map(_._2.size.toLong).sum)
    save(recommend(indCount), "cooc_count")

    t = System.nanoTime
    val popular = train.map(x => (bI.value(x._2), 1L)).reduceByKey(_ + _).collect
      .sortBy { case (i, c) => (-c, i) }.take(TOPN + 400)
    val bPop = sc.broadcast(popular)
    val topN = TOPN
    val nItems = nI
    val drmPop = drmR.mapBlock(ncol = nItems) { case (keys, block) =>
      val out = new SparseRowMatrix(block.nrow, nItems)
      for (r <- 0 until block.nrow) {
        val row = block.viewRow(r)
        bPop.value.iterator.filter { case (i, _) => row.getQuick(i) == 0.0 }.take(topN)
          .foreach { case (i, c) => out(r, i) = c.toDouble }
      }
      keys -> out
    }
    stats("popularity_seconds") = sec(t)
    save(drmPop, "popularity")
  }

  val itemPop = train.map(x => (bI.value(x._2), 1L)).reduceByKey(_ + _).collect.sortBy(-_._2).take(8)
  val examples = itemPop.map { case (i, c) =>
    def topOf(m: Matrix) = if (m == null) Seq() else
      m.viewRow(i).nonZeroes.asScala.map(e => (e.index, e.get)).toSeq.sortBy { case (j, s) => (-s, j) }.take(5)
    val llr = topOf(indLlr).map { case (j, s) => s"""{"item":"${itemIds(j)}","llr":${f"$s%.3f"}}""" }
    val cnt = topOf(indCount).map { case (j, s) => s"""{"item":"${itemIds(j)}","count":${s.toLong}}""" }
    s"""{"item":"${itemIds(i)}","train_ratings":$c,"llr_neighbors":[${llr.mkString(",")}],"count_neighbors":[${cnt.mkString(",")}]}"""
  }

  stats("executors") = sc.getExecutorMemoryStatus.size - 1
  stats("total_seconds") = sec(tAll)
  stats("hdfs_output") = OUT
  new File(LOCAL).mkdirs()
  def js(v: Any): String = v match {
    case s: String => "\"" + s.replace("\"", "\\\"") + "\""
    case x => x.toString
  }
  val pw = new PrintWriter(s"$LOCAL/job_stats.json")
  pw.write("{\n" + stats.map { case (k, v) => s"""  "$k": ${js(v)}""" }.mkString(",\n") +
    ",\n  \"indicator_examples\": [\n    " + examples.mkString(",\n    ") + "\n  ]\n}\n")
  pw.close()
  println(s"\nĐã ghi $LOCAL/job_stats.json — tổng ${sec(tAll)}s")
  println("### MAHOUT JOB DONE ###")
}

try { runJob(); System.exit(0) }
catch { case e: Throwable => e.printStackTrace(); println("### MAHOUT JOB FAILED ###"); System.exit(1) }
