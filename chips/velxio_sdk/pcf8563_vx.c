/*
 * pcf8563_vx.c — FabZero PCF8563T I2C RTC adapter for real Velxio (uses vx_timer).
 * License: AGPL-3.0-only
 */
#include "velxio-chip.h"

typedef struct {
  uint8_t regs[16];
  uint8_t ptr;
  bool    expect_reg;
} pcf8563_vx_t;

static pcf8563_vx_t g_s;

static uint8_t to_bcd(uint8_t v) { return (uint8_t)(((v / 10u) << 4) | (v % 10u)); }
static uint8_t from_bcd(uint8_t b) { return (uint8_t)(((b >> 4) & 0x0Fu) * 10u + (b & 0x0Fu)); }

static void on_1hz_tick(void* ud) {
  pcf8563_vx_t* s = (pcf8563_vx_t*)ud;
  if (s->regs[0] & 0x20u) return;
  uint8_t sec = from_bcd((uint8_t)(s->regs[2] & 0x7Fu));
  uint8_t min = from_bcd((uint8_t)(s->regs[3] & 0x7Fu));
  uint8_t hr  = from_bcd((uint8_t)(s->regs[4] & 0x3Fu));
  if (++sec >= 60) { sec = 0; if (++min >= 60) { min = 0; if (++hr >= 24) hr = 0; } }
  s->regs[2] = to_bcd(sec);
  s->regs[3] = to_bcd(min);
  s->regs[4] = to_bcd(hr);
}

static bool on_connect(void* ud, uint8_t addr, bool is_read) {
  (void)addr;
  if (!is_read) ((pcf8563_vx_t*)ud)->expect_reg = true;
  return true;
}

static bool on_write(void* ud, uint8_t byte) {
  pcf8563_vx_t* s = (pcf8563_vx_t*)ud;
  if (s->expect_reg) { s->ptr = (uint8_t)(byte & 0x0Fu); s->expect_reg = false; return true; }
  s->regs[s->ptr] = byte;
  s->ptr = (uint8_t)((s->ptr + 1u) & 0x0Fu);
  return true;
}

static uint8_t on_read(void* ud) {
  pcf8563_vx_t* s = (pcf8563_vx_t*)ud;
  uint8_t v = s->regs[s->ptr];
  s->ptr = (uint8_t)((s->ptr + 1u) & 0x0Fu);
  return v;
}

static void on_stop(void* ud) { ((pcf8563_vx_t*)ud)->expect_reg = true; }

void chip_setup(void) {
  g_s.expect_reg = true;
  g_s.regs[2] = to_bcd(0);  g_s.regs[3] = to_bcd(0);  g_s.regs[4] = to_bcd(0);
  g_s.regs[5] = to_bcd(30); g_s.regs[6] = 3;          g_s.regs[7] = to_bcd(12); g_s.regs[8] = to_bcd(26);
  g_s.regs[9] = g_s.regs[10] = g_s.regs[11] = g_s.regs[12] = 0x80;

  vx_i2c_config cfg = {
    .address = 0x51,
    .scl = vx_pin_register("SCL", VX_INPUT),
    .sda = vx_pin_register("SDA", VX_INPUT),
    .on_connect = on_connect, .on_read = on_read, .on_write = on_write, .on_stop = on_stop,
    .user_data = &g_s,
  };
  vx_i2c_attach(&cfg);
  vx_timer t = vx_timer_create(on_1hz_tick, &g_s);
  vx_timer_start(t, 1000000000ULL, true);
  vx_log("FabZero PCF8563T ready (1 Hz simulated timer)");
}
