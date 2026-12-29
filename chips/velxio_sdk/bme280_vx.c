/*
 * bme280_vx.c — FabZero BME280 env sensor adapter for real Velxio.
 * License: AGPL-3.0-only
 */
#include "velxio-chip.h"

typedef struct {
  uint8_t regs[256];
  uint8_t ptr;
  bool    expect_reg;
  vx_attr attr_t, attr_p, attr_h;
} bme280_vx_t;

static bme280_vx_t g_s;

static void _put_le16(uint8_t* r, uint8_t a, uint16_t v) { r[a]=(uint8_t)(v&0xFF); r[a+1]=(uint8_t)(v>>8); }

static int32_t _comp_T(int32_t adc_T, int32_t* tf_out) {
  int32_t v1 = ((((adc_T >> 3) - (27504 << 1))) * 26435) >> 11;
  int32_t v2 = (((((adc_T >> 4) - 27504) * ((adc_T >> 4) - 27504)) >> 12) * (-1000)) >> 14;
  if (tf_out) *tf_out = v1 + v2;
  return ((v1 + v2) * 5 + 128) >> 8;
}

static void _encode(bme280_vx_t* s) {
  int32_t tgt_t = (int32_t)(vx_attr_read(s->attr_t) * 100.0);
  int32_t lo = 200000, hi = 900000;
  while (lo < hi) { int32_t m = (lo + hi) / 2; if (_comp_T(m, 0) < tgt_t) lo = m + 1; else hi = m; }
  s->regs[0xFA] = (uint8_t)((lo >> 12) & 0xFF);
  s->regs[0xFB] = (uint8_t)((lo >> 4) & 0xFF);
  s->regs[0xFC] = (uint8_t)((lo << 4) & 0xF0);
}

static bool on_connect(void* ud, uint8_t addr, bool is_read) {
  (void)addr;
  bme280_vx_t* s = (bme280_vx_t*)ud;
  if (!is_read) s->expect_reg = true;
  else _encode(s);
  return true;
}

static bool on_write(void* ud, uint8_t byte) {
  bme280_vx_t* s = (bme280_vx_t*)ud;
  if (s->expect_reg) { s->ptr = byte; s->expect_reg = false; return true; }
  if (s->ptr == 0xF2 || s->ptr == 0xF4 || s->ptr == 0xF5) s->regs[s->ptr] = byte;
  s->ptr++;
  return true;
}

static uint8_t on_read(void* ud) { return ((bme280_vx_t*)ud)->regs[((bme280_vx_t*)ud)->ptr++]; }
static void on_stop(void* ud) { ((bme280_vx_t*)ud)->expect_reg = true; }

void chip_setup(void) {
  g_s.expect_reg = true;
  g_s.regs[0xD0] = 0x60;
  _put_le16(g_s.regs, 0x88, 27504); _put_le16(g_s.regs, 0x8A, 26435); _put_le16(g_s.regs, 0x8C, (uint16_t)-1000);
  g_s.attr_t = vx_attr_register("temp_c", 25.0);
  g_s.attr_p = vx_attr_register("press_hpa", 1013.25);
  g_s.attr_h = vx_attr_register("hum_pct", 45.0);
  vx_pin sdo = vx_pin_register("SDO", VX_INPUT_PULLDOWN);
  uint8_t addr = vx_pin_read(sdo) ? 0x77 : 0x76;
  _encode(&g_s);
  vx_i2c_config cfg = {
    .address = addr,
    .scl = vx_pin_register("SCL", VX_INPUT),
    .sda = vx_pin_register("SDA", VX_INPUT),
    .on_connect = on_connect, .on_read = on_read, .on_write = on_write, .on_stop = on_stop,
    .user_data = &g_s,
  };
  vx_i2c_attach(&cfg);
  vx_log("FabZero BME280 ready");
}
