FROM --platform=linux/amd64 bde2020/spark-base:2.4.5-hadoop2.7 AS sparksrc

FROM eclipse-temurin:8-jdk

ENV SPARK_HOME=/opt/spark \
    MAHOUT_HOME=/opt/mahout \
    PATH=/opt/spark/bin:/opt/spark/sbin:/opt/mahout/bin:$PATH \
    PYTHONUNBUFFERED=1

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends procps python3 tini curl; \
    rm -rf /var/lib/apt/lists/*

COPY --from=sparksrc /spark /opt/spark

COPY apache-mahout-distribution-14.1.tar.gz /tmp/mahout.tgz
RUN set -eux; \
    mkdir -p /opt/mahout; \
    tar -xzf /tmp/mahout.tgz -C /opt/mahout; \
    rm /tmp/mahout.tgz; \
    chmod +x /opt/mahout/bin/*

RUN printf '%s\n' \
    'log4j.rootCategory=WARN, console' \
    'log4j.appender.console=org.apache.log4j.ConsoleAppender' \
    'log4j.appender.console.target=System.err' \
    'log4j.appender.console.layout=org.apache.log4j.PatternLayout' \
    'log4j.appender.console.layout.ConversionPattern=%p %c{1}: %m%n' \
    'log4j.logger.org.apache.spark.repl.Main=WARN' \
    'log4j.logger.org.spark_project.jetty=ERROR' \
    'log4j.logger.org.apache.hadoop=ERROR' \
    > /opt/spark/conf/log4j.properties

WORKDIR /workspace
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["bash"]
