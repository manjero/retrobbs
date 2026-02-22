FROM python:3.12-slim

WORKDIR /usr/src/app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libsndfile1 \
        libarchive13 \
        ffmpeg \
        git \
        gcc \
        python3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY ./bin/archlinux/* /usr/local/bin/
COPY pyproject.toml uv.lock* ./

RUN uv sync --frozen --no-dev

COPY . .

EXPOSE 6400/tcp
VOLUME /data

CMD ["/bin/bash", "start.sh"]