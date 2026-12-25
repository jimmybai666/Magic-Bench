FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN echo 'Acquire::Retries "5";' > /etc/apt/apt.conf.d/80retries && apt-get update && apt-get install -y --no-install-recommends bash curl ca-certificates ffmpeg python3 python3-pil python3-numpy python3-opencv && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN mkdir -p /app/data /app/output
RUN apt-get update && apt-get install -y --no-install-recommends xz-utils && rm -rf /var/lib/apt/lists/* \
 && curl -fsSL https://nodejs.org/dist/v24.24.0/node-v24.24.0-linux-x64.tar.xz -o /tmp/node.tar.xz \
 && echo 'e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17  /tmp/node.tar.xz' | sha256sum -c - \
 && tar -xJf /tmp/node.tar.xz -C /opt && rm /tmp/node.tar.xz
ENV PATH=/opt/node-v24.24.0-linux-x64/bin:$PATH PYTHONPYCACHEPREFIX=/var/cache/magicbench-pycache
RUN npm install -g --ignore-scripts --no-audit --no-fund --fetch-retries=2 @deepseek-ai/dsh@0.3.0-rc.4 && npm cache clean --force && test "$(dsh --version)" = "0.3.0-rc.4" && python3 -c "import cv2, PIL, numpy"
LABEL org.magicbench.project="pilot"
ENV PYTHONPYCACHEPREFIX=/var/cache/mb-runtime-pyc PYTHONDONTWRITEBYTECODE=1
RUN python3 -c "import cv2, PIL.Image, numpy, json, http.server, urllib.request, tomllib"
RUN useradd --create-home --shell /bin/bash agent && mkdir -p /logs/agent \
 && chown agent:agent /app /app/output /logs/agent && chmod 755 /app/data
