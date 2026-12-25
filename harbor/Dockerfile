# MagicBench sandbox for Harbor: offline at run time, so every tool is pre-installed here.
# DeepSeek Harness is baked in; the same image also serves as the verifier (stdlib python3 only).
#
#   docker build -t magicbench/base:latest harbor
#   # slow mirrors: add --build-arg APT_MIRROR=mirrors.tuna.tsinghua.edu.cn
#   #               --build-arg PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
#   #               --build-arg NODE_MIRROR=https://npmmirror.com/mirrors/node
#   #               --build-arg NPM_REGISTRY=https://registry.npmmirror.com
FROM python:3.11-slim-bookworm

ARG APT_MIRROR=
ARG PIP_INDEX_URL=https://pypi.org/simple
ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_INDEX_URL=${PIP_INDEX_URL} \
    PYTHONDONTWRITEBYTECODE=1 \
    MPLBACKEND=Agg

# tmux/asciinema: driven by Harbor terminal agents (terminus-2). libgl1/libglib2.0-0: for opencv.
RUN if [ -n "$APT_MIRROR" ]; then sed -i "s|deb.debian.org|$APT_MIRROR|g" /etc/apt/sources.list.d/debian.sources; fi \
    && echo 'Acquire::Retries "5";' > /etc/apt/apt.conf.d/80retries \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg tesseract-ocr tesseract-ocr-eng tesseract-ocr-chi-sim \
        tmux asciinema jq bc file procps less vim-tiny \
        libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install \
        numpy scipy pandas pillow opencv-python-headless scikit-image \
        imageio av matplotlib pytesseract tqdm \
    && python3 -c "import cv2, numpy, scipy, pandas, PIL, skimage, imageio, av, matplotlib, pytesseract"

# DeepSeek Harness (dsh) baked in, so Harbor runs it with --ak skip_install=true.
# Same tarball on every mirror, so the checksum holds for NODE_MIRROR=https://npmmirror.com/mirrors/node too.
ARG NODE_MIRROR=https://nodejs.org/dist
ARG NPM_REGISTRY=https://registry.npmjs.org
ARG NODE_VERSION=24.24.0
ARG NODE_SHA256=e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17
ARG DSH_VERSION=0.3.0-rc.4
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates xz-utils \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL --retry 3 "$NODE_MIRROR/v$NODE_VERSION/node-v$NODE_VERSION-linux-x64.tar.xz" -o /tmp/node.tar.xz \
    && echo "$NODE_SHA256  /tmp/node.tar.xz" | sha256sum -c - \
    && tar -xJf /tmp/node.tar.xz -C /opt && rm /tmp/node.tar.xz \
    && ln -s /opt/node-v$NODE_VERSION-linux-x64 /opt/node
ENV PATH=/opt/node/bin:$PATH
RUN npm install -g --ignore-scripts --no-audit --no-fund --fetch-retries=3 --registry "$NPM_REGISTRY" \
        @deepseek-ai/dsh@$DSH_VERSION \
    && npm cache clean --force \
    && test "$(dsh --version)" = "$DSH_VERSION"

# Video is mounted read-only at /app/data/video.mp4; the agent overwrites the empty answer seed.
WORKDIR /app
RUN useradd -m -u 1000 -s /bin/bash agent \
    && mkdir -p /app/data /app/output \
    && printf '{}\n' > /app/output/answer.json \
    && chown -R agent:agent /app/output && chown agent:agent /app

CMD ["sleep", "infinity"]
