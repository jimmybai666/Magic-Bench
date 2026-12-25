FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN echo 'Acquire::Retries "5";' > /etc/apt/apt.conf.d/80retries && apt-get update && apt-get install -y --no-install-recommends bash curl ca-certificates ffmpeg python3 python3-pil python3-numpy python3-opencv && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN mkdir -p /app/data /app/output && curl -fL --retry 3 -o /app/data/video.mp4 https://huggingface.co/datasets/baibaidelaobai/MagicBench-toy16/resolve/main/videos/L3-06.mp4
ENV PYTHONPYCACHEPREFIX=/var/cache/magicbench-pycache
RUN python3 -c "import cv2, numpy, PIL; cap = cv2.VideoCapture('/app/data/video.mp4'); ok, frame = cap.read(); cap.release(); assert ok and frame.size, 'Cannot decode video'; print('OpenCV OK', cv2.__version__, frame.shape)"
