/*
 * FabZero Virtual Chip Portable C99 ABI (v0.3.0)
 * License: AGPL-3.0-only (compatible with upstream velxio-chips / Wokwi WASM ABI)
 *
 * All Wave-1 chips are 100% freestanding C99 (zero libc needed for wasm32 builds)
 * and compile cleanly with GCC, Clang, Zig CC, and Emscripten `emcc`.
 */
#ifndef FABZERO_CHIP_ABI_H
#define FABZERO_CHIP_ABI_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#ifdef __wasm__
#define FZ_EXPORT(name) __attribute__((export_name(#name)))
#else
#define FZ_EXPORT(name)
#endif

typedef struct fz_i2c_chip {
  const char *name;
  uint8_t address;
  void *state;
  void (*start)(void *state);
  bool (*write)(void *state, uint8_t byte);
  uint8_t (*read)(void *state);
  void (*tick_ms)(void *state, uint32_t dt_ms);
} fz_i2c_chip_t;

static inline void fz_zero(void *dst, size_t n) {
  unsigned char *p = (unsigned char *)dst;
  while (n--) *p++ = 0;
}

static inline uint8_t fz_to_bcd(uint8_t val) {
  return (uint8_t)(((val / 10u) << 4) | (val % 10u));
}

static inline uint8_t fz_from_bcd(uint8_t bcd) {
  return (uint8_t)(((bcd >> 4) & 0x0Fu) * 10u + (bcd & 0x0Fu));
}

static inline uint16_t fz_be16(const uint8_t *buf) {
  return (uint16_t)(((uint16_t)buf[0] << 8) | buf[1]);
}

static inline void fz_put_be16(uint8_t *buf, uint16_t val) {
  buf[0] = (uint8_t)((val >> 8) & 0xFFu);
  buf[1] = (uint8_t)(val & 0xFFu);
}

#ifdef __cplusplus
}
#endif

#endif /* FABZERO_CHIP_ABI_H */
