FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /toolbox

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash \
        curl \
        dnsutils \
        iproute2 \
        iputils-ping \
        jq \
        net-tools \
        procps \
        tcpdump \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /artifacts/captures

CMD ["sleep", "infinity"]

