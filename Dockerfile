FROM eclipse-temurin:21-jre-jammy

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    TILE_LAB_LOGISIM_JAVA=/opt/java/openjdk/bin/java \
    TILE_LAB_LOGISIM_JAR=/opt/logisim-evolution-5.1.0-all.jar

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl python3 \
    && curl --fail --location --silent --show-error \
       https://github.com/logisim-evolution/logisim-evolution/releases/download/v5.1.0/logisim-evolution-5.1.0-all.jar \
       --output /opt/logisim-evolution-5.1.0-all.jar \
    && echo "1f5916bebb792600236127d8de3470ef5fbb1a58b669843e63f4b52a16df48f5  /opt/logisim-evolution-5.1.0-all.jar" | sha256sum --check --status \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . /app

CMD ["python3", "web/server.py"]
