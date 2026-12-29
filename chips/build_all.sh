#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

MODE="${1:-all}"
CHIPS=(pca9685 pca9555 ina226 bme280 vl53l0x pcf8563 drv8833)

if [[ "$MODE" == "test" || "$MODE" == "all" ]]; then
  CC="${CC:-gcc}"
  echo "[chips] Compiling & running C99 host unit tests with $CC..."
  "$CC" -std=c99 -O2 -UNDEBUG -Wall -Wextra -Werror tests/test_chips.c -lm -o tests/test_chips
  ./tests/test_chips
fi

if [[ "$MODE" == "wasm" || "$MODE" == "all" ]]; then
  if command -v emcc >/dev/null 2>&1; then
    for c in "${CHIPS[@]}"; do
      echo "[chips] Building $c/$c.chip.wasm..."
      emcc -std=c99 -O2 -s STANDALONE_WASM=1 --no-entry -I common "$c/$c.chip.c" -o "$c/$c.chip.wasm"
    done
    echo "[chips] Built all ${#CHIPS[@]} WASM modules."
  else
    echo "[chips] Skipping WASM build (emcc not found; use chips/Dockerfile)."
  fi
fi
