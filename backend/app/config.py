from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RATINGS_CSV = DATA_DIR / "processed" / "Cell_Phones_5core.csv"
RAW_RATINGS_CSV = DATA_DIR / "raw" / "Cell_Phones_and_Accessories.csv"
PRODUCT_METADATA_CSV = DATA_DIR / "processed" / "product_metadata.csv"
IMPLICIT_ALS_DIR = DATA_DIR / "artifacts" / "implicit_als"

RESULTS_DIR = PROJECT_ROOT / "results"
DATASET_STATS_JSON = RESULTS_DIR / "dataset_stats.json"
MODEL_COMPARISON_JSON = RESULTS_DIR / "model_comparison.json"
IMPLICIT_EXPERIMENT_JSON = RESULTS_DIR / "implicit_experiment.json"
METADATA_STATS_JSON = RESULTS_DIR / "metadata_stats.json"

DOCKER_COMPOSE_YML = PROJECT_ROOT / "docker-compose.yml"
DOCKERFILE = PROJECT_ROOT / "docker" / "Dockerfile"
SPARK_DEFAULTS_CONF = PROJECT_ROOT / "docker" / "conf" / "spark-defaults.conf"
HDFS_SITE_XML = PROJECT_ROOT / "docker" / "conf" / "hdfs-site.xml"
ENV_FILE = PROJECT_ROOT / ".env"

HDFS_PARQUET_PATH = "hdfs://namenode:9000/data/recommender/Cell_Phones_5core.parquet"

CORS_ORIGIN_REGEX = r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"

HISTORY_LIMIT_MAX = 200
K_MAX = 50

MAHOUT_RUN = "per_user__all_k100"
MAHOUT_ARTIFACT_DIR = DATA_DIR / "artifacts" / "mahout" / MAHOUT_RUN
MAHOUT_INDICATOR = MAHOUT_ARTIFACT_DIR / "indicator_llr.txt"
MAHOUT_REFERENCE_RECS = MAHOUT_ARTIFACT_DIR / "recs_cco_llr.txt"
MAHOUT_SPLIT_DIR = DATA_DIR / "processed" / "mahout" / "per_user"
MAHOUT_RESULTS_DIR = RESULTS_DIR / "mahout"
MAHOUT_SUMMARY_JSON = MAHOUT_RESULTS_DIR / "summary.json"
MAHOUT_SPLITS_JSON = MAHOUT_RESULTS_DIR / "splits.json"
MAHOUT_DOCKER_STATS = MAHOUT_RESULTS_DIR / "docker_stats.csv"
DOCKER_COMPOSE_MAHOUT_YML = PROJECT_ROOT / "docker-compose.mahout.yml"
NAMENODE_JMX = "http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState"
SELF_CHECK_USERS = 200
PRODUCTS_LIMIT_MAX = 60
