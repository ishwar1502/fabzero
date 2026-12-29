/*
 * vl53l0x_vx.c — FabZero VL53L0X ToF distance sensor adapter for real Velxio.
 * License: AGPL-3.0-only
 */
#include "velxio-chip.h"

typedef struct {
  uint8_t regs[256];
  uint8_t ptr;
  bool    expect_reg;
  vx_attr attr_mm;
} vl53_vx_t;

static vl53_vx_t g_s;

static void _write_dist(vl53_vx_t* s) {
  int32_t d = (int32_t)vx_attr_read(s->attr_mm);
  uint16_t mm = d < 30 ? 30u : (d > 2000 ? 8190u : (uint16_t)d);
  s->regs[0x14] = d > 2000 ? 0x20u : 0x58u;
  s->regs[0x1E] = (uint8_t)(mm >> 8);
  s->regs[0x1F] = (uint8_t)(mm & 0xFFu);
}

static bool on_connect(void* ud, uint8_t addr, bool is_read) {
  (void)addr;
  vl53_vx_t* s = (vl53_vx_t*)ud;
  if (!is_read) s->expect_reg = true;
  else _write_dist(s);
  return true;
}

static bool on_write(void* ud, uint8_t byte) {
  vl53_vx_t* s = (vl53_vx_t*)ud;
  if (s->expect_reg) { s->ptr = byte; s->expect_reg = false; return true; }
  if (s->ptr == 0x00 && (byte & 1u)) { _write_dist(s); s->regs[0x13] = 0x04; }
  else if (s->ptr == 0x0B) s->regs[0x13] = 0x00;
  s->ptr++;
  return true;
}

static uint8_t on_read(void* ud) { return ((vl53_vx_t*)ud)->regs[((vl53_vx_t*)ud)->ptr++]; }
static void on_stop(void* ud) { ((vl53_vx_t*)ud)->expect_reg = true; }

void chip_setup(void) {
  g_s.expect_reg = true;
  g_s.regs[0xC0] = 0xEE; g_s.regs[0xC1] = 0xAA; g_s.regs[0xC2] = 0x10; g_s.regs[0x13] = 0x04;
  g_s.attr_mm = vx_attr_register("distance_mm", 420.0);
  _write_dist(&g_s);
  vx_i2c_config cfg = {
    .address = 0x29,
    .scl = vx_pin_register("SCL", VX_INPUT),
    .sda = vx_pin_register("SDA", VX_INPUT),
    .on_connect = on_connect, .on_read = on_read, .on_write = on_write, .on_stop = on_stop,
    .user_data = &g_s,
  };
  vx_i2c_attach(&cfg);
  vx_log("FabZero VL53L0X ready");
}
