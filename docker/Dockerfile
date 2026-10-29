FROM eclipse-temurin:11-jdk-jammy

ARG HADOOP_VERSION=3.4.1
ARG SPARK_VERSION=3.5.8
ARG APACHE_MIRROR=https://dlcdn.apache.org

ENV HADOOP_HOME=/opt/hadoop \
    SPARK_HOME=/opt/spark \
    HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop \
    HDFS_NAMENODE_DIR=/hadoop/dfs/name \
    HDFS_DATANODE_DIR=/hadoop/dfs/data \
    PYSPARK_PYTHON=python3 \
    PYSPARK_DRIVER_PYTHON=python3 \
    LANG=C.UTF-8
ENV PATH=$HADOOP_HOME/bin:$HADOOP_HOME/sbin:$SPARK_HOME/bin:$SPARK_HOME/sbin:$PATH

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        python3 python3-pip python3-dev \
        curl ca-certificates procps net-tools tini less nano; \
    rm -rf /var/lib/apt/lists/*

RUN set -eux; \
    curl -fSL "${APACHE_MIRROR}/hadoop/common/hadoop-${HADOOP_VERSION}/hadoop-${HADOOP_VERSION}-lean.tar.gz" \
        -o /tmp/hadoop.tgz; \
    mkdir -p ${HADOOP_HOME}; \
    tar -xzf /tmp/hadoop.tgz -C ${HADOOP_HOME} --strip-components=1; \
    rm -f /tmp/hadoop.tgz; \
    rm -rf ${HADOOP_HOME}/share/doc; \
    mkdir -p ${HDFS_NAMENODE_DIR} ${HDFS_DATANODE_DIR}

RUN set -eux; \
    curl -fSL "${APACHE_MIRROR}/spark/spark-${SPARK_VERSION}/spark-${SPARK_VERSION}-bin-hadoop3.tgz" \
        -o /tmp/spark.tgz; \
    mkdir -p ${SPARK_HOME}; \
    tar -xzf /tmp/spark.tgz -C ${SPARK_HOME} --strip-components=1; \
    rm -f /tmp/spark.tgz; \
    rm -rf ${SPARK_HOME}/examples/src

RUN set -eux; \
    ln -s "$(ls ${SPARK_HOME}/python/lib/py4j-*-src.zip)" ${SPARK_HOME}/python/lib/py4j-src.zip
ENV PYTHONPATH=${SPARK_HOME}/python:${SPARK_HOME}/python/lib/py4j-src.zip

RUN pip3 install --no-cache-dir --break-system-packages \
        numpy pandas pyarrow matplotlib 2>/dev/null \
 || pip3 install --no-cache-dir numpy pandas pyarrow matplotlib

COPY conf/core-site.xml     ${HADOOP_CONF_DIR}/core-site.xml
COPY conf/hdfs-site.xml     ${HADOOP_CONF_DIR}/hdfs-site.xml
COPY conf/spark-defaults.conf ${SPARK_HOME}/conf/spark-defaults.conf
COPY conf/log4j.properties  ${SPARK_HOME}/conf/log4j.properties
COPY entrypoint.sh          /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

ENV SPARK_DIST_CLASSPATH=""
RUN echo "export HADOOP_CONF_DIR=${HADOOP_CONF_DIR}" >> ${SPARK_HOME}/conf/spark-env.sh && \
    echo "export JAVA_HOME=${JAVA_HOME}"             >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh && \
    echo "export HDFS_NAMENODE_USER=root"            >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh && \
    echo "export HDFS_DATANODE_USER=root"            >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh

WORKDIR /workspace
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
CMD ["client"]
