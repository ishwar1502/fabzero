# FabZero Wave-1 Virtual Chip Build Container (GCC host tests + Emscripten WASM)
# Usage:
#   docker build -t fabzero-chips chips/
#   docker run --rm -v "$PWD/chips:/chips" fabzero-chips
FROM emscripten/emsdk:3.1.64

RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev make && rm -rf /var/lib/apt/lists/*
WORKDIR /chips
CMD ["bash", "build_all.sh", "all"]
