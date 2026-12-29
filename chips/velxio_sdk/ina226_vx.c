/*
 * ina226_vx.c — FabZero INA226 I2C power monitor adapter for real Velxio.
 * License: AGPL-3.0-only
 */
#include "velxio-chip.h"

typedef struct {
  uint16_t regs[8];
  uint8_t  ptr, idx, tx[2];
  bool     expect_reg;
  vx_attr  attr_vbus, attr_cur, attr_shunt;
  vx_pin   alert_n;
} ina226_vx_t;

static ina226_vx_t g_s;

static void _refresh(ina226_vx_t* s) {
  double vbus = vx_attr_read(s->attr_vbus);
  double cur  = vx_attr_read(s->attr_cur);
  double rsh  = vx_attr_read(s->attr_shunt);
  if (rsh <= 0.0) rsh = 0.02;
  int32_t shunt_raw = (int32_t)((cur * rsh) / 2.5e-6);
  int32_t bus_raw   = (int32_t)(vbus / 1.25e-3);
  int32_t cur_raw   = (int32_t)((shunt_raw * (int32_t)s->regs[5]) / 2048);
  int32_t pwr_raw   = (int32_t)(((cur_raw < 0 ? -cur_raw : cur_raw) * bus_raw) / 20000);
  s->regs[1] = (uint16_t)(int16_t)shunt_raw;
  s->regs[2] = (uint16_t)bus_raw;
  s->regs[4] = (uint16_t)(int16_t)cur_raw;
  s->regs[3] = (uint16_t)pwr_raw;
}

static bool on_connect(void* ud, uint8_t addr, bool is_read) {
  (void)addr;
  ina226_vx_t* s = (ina226_vx_t*)ud;
  s->idx = 0;
  if (!is_read) s->expect_reg = true;
  else _refresh(s);
  return true;
}

static bool on_write(void* ud, uint8_t byte) {
  ina226_vx_t* s = (ina226_vx_t*)ud;
  if (s->expect_reg) { s->ptr = byte; s->idx = 0; s->expect_reg = false; return true; }
  if (s->idx < 2) s->tx[s->idx++] = byte;
  if (s->idx == 2) {
    uint16_t val = (uint16_t)(((uint16_t)s->tx[0] << 8) | s->tx[1]);
    if (s->ptr == 0 || s->ptr == 5 || s->ptr == 6 || s->ptr == 7) s->regs[s->ptr] = val;
    s->idx = 0;
  }
  return true;
}

static uint8_t on_read(void* ud) {
  ina226_vx_t* s = (ina226_vx_t*)ud;
  uint16_t val = (s->ptr <= 7) ? s->regs[s->ptr] : (s->ptr == 0xFE ? 0x5449u : (s->ptr == 0xFF ? 0x2260u : 0));
  uint8_t out = (s->idx == 0) ? (uint8_t)(val >> 8) : (uint8_t)(val & 0xFFu);
  s->idx ^= 1u;
  return out;
}

static void on_stop(void* ud) { ((ina226_vx_t*)ud)->expect_reg = true; }

void chip_setup(void) {
  g_s.regs[0] = 0x4127u;
  g_s.expect_reg = true;
  g_s.attr_vbus  = vx_attr_register("bus_v", 7.4);
  g_s.attr_cur   = vx_attr_register("current_a", 1.2);
  g_s.attr_shunt = vx_attr_register("shunt_ohm", 0.02);
  g_s.alert_n    = vx_pin_register("ALERT", VX_OUTPUT_HIGH);
  vx_pin a0 = vx_pin_register("A0", VX_INPUT_PULLDOWN);
  vx_pin a1 = vx_pin_register("A1", VX_INPUT_PULLDOWN);
  uint8_t addr = (uint8_t)(0x40 | (vx_pin_read(a0)?1:0) | (vx_pin_read(a1)?4:0));
  vx_i2c_config cfg = {
    .address = addr,
    .scl = vx_pin_register("SCL", VX_INPUT),
    .sda = vx_pin_register("SDA", VX_INPUT),
    .on_connect = on_connect, .on_read = on_read, .on_write = on_write, .on_stop = on_stop,
    .user_data = &g_s,
  };
  vx_i2c_attach(&cfg);
  vx_log("FabZero INA226 ready");
}
