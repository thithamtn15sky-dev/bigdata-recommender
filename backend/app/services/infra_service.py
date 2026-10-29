from __future__ import annotations

import re

import yaml

from app import config


def _read_env() -> dict:
    env = {}
    if config.ENV_FILE.exists():
        for line in config.ENV_FILE.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def _read_spark_defaults() -> dict:
    conf = {}
    if config.SPARK_DEFAULTS_CONF.exists():
        for line in config.SPARK_DEFAULTS_CONF.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                parts = line.split(None, 1)
                if len(parts) == 2:
                    conf[parts[0]] = parts[1]
    return conf


def _read_dockerfile() -> dict:
    if not config.DOCKERFILE.exists():
        return {}
    text = config.DOCKERFILE.read_text()
    base = re.search(r"^FROM\s+(\S+)", text, re.M)
    args = dict(re.findall(r"^ARG\s+(\w+)=(\S+)", text, re.M))
    java = re.search(r"temurin:(\d+)", base.group(1)) if base else None
    return {
        "base_image": base.group(1) if base else None,
        "java_version": java.group(1) if java else None,
        "hadoop_version": args.get("HADOOP_VERSION"),
        "spark_version": args.get("SPARK_VERSION"),
    }


def _read_compose() -> list[dict]:
    if not config.DOCKER_COMPOSE_YML.exists():
        return []
    doc = yaml.safe_load(config.DOCKER_COMPOSE_YML.read_text())
    roles = {
        "namenode": "HDFS NameNode", "datanode": "HDFS DataNode",
        "spark-master": "Spark Master", "spark-worker": "Spark Worker",
        "client": "Spark driver / client",
    }
    services = []
    for name, svc in (doc.get("services") or {}).items():
        env = svc.get("environment") or {}
        services.append({
            "service": name,
            "role": roles.get(name, name),
            "container": svc.get("container_name"),
            "mem_limit": svc.get("mem_limit"),
            "ports": svc.get("ports", []),
            "worker_cores": env.get("SPARK_WORKER_CORES") if isinstance(env, dict) else None,
            "worker_memory": env.get("SPARK_WORKER_MEMORY") if isinstance(env, dict) else None,
        })
    return services


def infrastructure() -> dict:
    df = _read_dockerfile()
    env = _read_env()
    spark = _read_spark_defaults()
    keep = ["spark.master", "spark.driver.memory", "spark.executor.memory",
            "spark.executor.cores", "spark.sql.shuffle.partitions",
            "spark.default.parallelism", "spark.serializer", "spark.sql.adaptive.enabled"]
    return {
        "versions": {
            "spark": df.get("spark_version") or env.get("SPARK_VERSION"),
            "hadoop": df.get("hadoop_version") or env.get("HADOOP_VERSION"),
            "java": df.get("java_version"),
            "base_image": df.get("base_image"),
            "platform": "linux/arm64 (Apple Silicon)",
        },
        "services": _read_compose(),
        "spark_defaults": {k: spark[k] for k in keep if k in spark},
        "hdfs": {"default_fs": spark.get("spark.hadoop.fs.defaultFS"),
                 "data_dir": env.get("HDFS_DATA_DIR"),
                 "parquet_path": config.HDFS_PARQUET_PATH},
        "sources": ["docker/Dockerfile", "docker-compose.yml",
                    "docker/conf/spark-defaults.conf", ".env"],
    }
