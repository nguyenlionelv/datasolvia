#!/bin/sh
# Renderer 2D giúp Chromium chạy trong giới hạn 64 process/thread
exec /usr/bin/chromium \
    --single-process --no-zygote --num-raster-threads=1 \
    --js-flags=--single-threaded --disable-software-rasterizer "$@"
