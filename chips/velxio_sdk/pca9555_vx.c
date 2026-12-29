/*
 * pca9555_vx.c — FabZero PCA9555PW 16-bit I2C GPIO expander for real Velxio.
 * License: AGPL-3.0-only
 */
#include "velxio-chip.h"

typedef struct {
  vx_pin  p[2][8];
  vx_pin  int_n;
  uint8_t out[2], pol[2], cfg[2];
  uint8_t ptr;
  bool    expect_reg;
} pca9555_vx_t;

static pca9555_vx_t g_s;

static void _apply_dirs(pca9555_vx_t* s) {
  for (int port = 0; port < 2; port++) {
    for (int i = 0; i < 8; i++) {
      if ((s->cfg[port] >> i) & 1u) {
        vx_pin_set_mode(s->p[port][i], VX_INPUT_PULLUP);
      } else {
        vx_pin_set_mode(s->p[port][i], ((s->out[port] >> i) & 1u) ? VX_OUTPUT_HIGH : VX_OUTPUT_LOW);
      }
    }
  }
}

static uint8_t _read_port(pca9555_vx_t* s, uint8_t port) {
  uint8_t raw = 0;
  for (int i = 0; i < 8; i++) {
    if ((s->cfg[port] >> i) & 1u) {
      if (vx_pin_read(s->p[port][i])) raw |= (uint8_t)(1u << i);
    } else {
      raw |= (uint8_t)(s->out[port] & (1u << i));
    }
  }
  return (uint8_t)(raw ^ (s->pol[port] & s->cfg[port]));
}

static bool on_connect(void* ud, uint8_t addr, bool is_read) {
  (void)addr;
  if (!is_read) ((pca9555_vx_t*)ud)->expect_reg = true;
  return true;
}

static bool on_write(void* ud, uint8_t byte) {
  pca9555_vx_t* s = (pca9555_vx_t*)ud;
  if (s->expect_reg) { s->ptr = (uint8_t)(byte & 7u); s->expect_reg = false; return true; }
  uint8_t port = (uint8_t)(s->ptr & 1u);
  if (s->ptr == 2 || s->ptr == 3) { s->out[port] = byte; _apply_dirs(s); }
  else if (s->ptr == 4 || s->ptr == 5) { s->pol[port] = byte; }
  else if (s->ptr == 6 || s->ptr == 7) { s->cfg[port] = byte; _apply_dirs(s); }
  s->ptr ^= 1u;
  return true;
}

static uint8_t on_read(void* ud) {
  pca9555_vx_t* s = (pca9555_vx_t*)ud;
  uint8_t port = (uint8_t)(s->ptr & 1u);
  uint8_t v = 0;
  if (s->ptr <= 1) { v = _read_port(s, port); vx_pin_write(s->int_n, VX_HIGH); }
  else if (s->ptr <= 3) v = s->out[port];
  else if (s->ptr <= 5) v = s->pol[port];
  else v = s->cfg[port];
  s->ptr ^= 1u;
  return v;
}

static void on_stop(void* ud) { ((pca9555_vx_t*)ud)->expect_reg = true; }

void chip_setup(void) {
  static const char* P0[8] = {"P0_0","P0_1","P0_2","P0_3","P0_4","P0_5","P0_6","P0_7"};
  static const char* P1[8] = {"P1_0","P1_1","P1_2","P1_3","P1_4","P1_5","P1_6","P1_7"};
  g_s.out[0] = g_s.out[1] = 0xFF;
  g_s.cfg[0] = g_s.cfg[1] = 0xFF;
  g_s.expect_reg = true;
  vx_pin a0 = vx_pin_register("A0", VX_INPUT_PULLDOWN);
  vx_pin a1 = vx_pin_register("A1", VX_INPUT_PULLDOWN);
  vx_pin a2 = vx_pin_register("A2", VX_INPUT_PULLDOWN);
  g_s.int_n = vx_pin_register("INT", VX_OUTPUT_HIGH);
  for (int i = 0; i < 8; i++) {
    g_s.p[0][i] = vx_pin_register(P0[i], VX_INPUT_PULLUP);
    g_s.p[1][i] = vx_pin_register(P1[i], VX_INPUT_PULLUP);
  }
  uint8_t addr = (uint8_t)(0x20 | (vx_pin_read(a0)?1:0) | (vx_pin_read(a1)?2:0) | (vx_pin_read(a2)?4:0));
  vx_i2c_config cfg = {
    .address = addr,
    .scl = vx_pin_register("SCL", VX_INPUT),
    .sda = vx_pin_register("SDA", VX_INPUT),
    .on_connect = on_connect, .on_read = on_read, .on_write = on_write, .on_stop = on_stop,
    .user_data = &g_s,
  };
  vx_i2c_attach(&cfg);
  vx_log("FabZero PCA9555PW ready");
}
