/*
 * pca9685_vx.c — FabZero PCA9685PW adapter for real Velxio (`velxio-chip.h`).
 * License: AGPL-3.0-only (compatible with upstream davidmonterocrespo24/velxio)
 */
#include "velxio-chip.h"

#define REG_MODE1     0x00
#define REG_MODE2     0x01
#define REG_ALLCALL   0x05
#define REG_LED0_ON_L 0x06
#define REG_ALL_ON_L  0xFA
#define REG_ALL_OFF_H 0xFD
#define REG_PRESCALE  0xFE

typedef struct {
  uint8_t regs[256];
  uint8_t ptr;
  bool    expect_reg;
  vx_pin  addr_pins[6];
  vx_pin  oe_n;
  vx_pin  led[16];
} pca9685_vx_t;

static pca9685_vx_t g_s;

static void _update_pwm(pca9685_vx_t* s) {
  bool en = !(vx_pin_read(s->oe_n)) && !(s->regs[REG_MODE1] & 0x10u);
  for (uint8_t ch = 0; ch < 16; ch++) {
    uint8_t base = (uint8_t)(REG_LED0_ON_L + ch * 4);
    uint16_t on_t  = (uint16_t)s->regs[base] | (uint16_t)((s->regs[base + 1] & 0x1Fu) << 8);
    uint16_t off_t = (uint16_t)s->regs[base + 2] | (uint16_t)((s->regs[base + 3] & 0x1Fu) << 8);
    double duty = 0.0;
    if (en && !(off_t & 0x1000u)) {
      if (on_t & 0x1000u) duty = 1.0;
      else {
        int32_t span = (int32_t)(off_t & 0x0FFFu) - (int32_t)(on_t & 0x0FFFu);
        if (span < 0) span += 4096;
        duty = (double)span / 4096.0;
      }
    }
    vx_pin_pwm_write(s->led[ch], duty);
    vx_pin_write(s->led[ch], duty > 0.5 ? VX_HIGH : VX_LOW);
  }
}

static bool on_connect(void* ud, uint8_t addr, bool is_read) {
  (void)addr;
  pca9685_vx_t* s = (pca9685_vx_t*)ud;
  if (!is_read) s->expect_reg = true;
  return true;
}

static bool on_write(void* ud, uint8_t byte) {
  pca9685_vx_t* s = (pca9685_vx_t*)ud;
  if (s->expect_reg) { s->ptr = byte; s->expect_reg = false; return true; }
  uint8_t r = s->ptr;
  if (r == REG_PRESCALE) {
    if (s->regs[REG_MODE1] & 0x10u) s->regs[r] = byte < 3 ? 3 : byte;
  } else if (r >= REG_ALL_ON_L && r <= REG_ALL_OFF_H) {
    uint8_t off = (uint8_t)(r - REG_ALL_ON_L);
    s->regs[r] = byte;
    for (uint8_t ch = 0; ch < 16; ch++) s->regs[REG_LED0_ON_L + ch * 4 + off] = byte;
    _update_pwm(s);
  } else {
    s->regs[r] = byte;
    if (r == REG_MODE1 && (byte & 0x80u)) s->regs[r] &= (uint8_t)~0x80u;
    if (r >= REG_LED0_ON_L && r < REG_LED0_ON_L + 64) _update_pwm(s);
  }
  if (s->regs[REG_MODE1] & 0x20u) s->ptr++;
  return true;
}

static uint8_t on_read(void* ud) {
  pca9685_vx_t* s = (pca9685_vx_t*)ud;
  uint8_t v = s->regs[s->ptr];
  if (s->regs[REG_MODE1] & 0x20u) s->ptr++;
  return v;
}

static void on_stop(void* ud) { ((pca9685_vx_t*)ud)->expect_reg = true; }

void chip_setup(void) {
  static const char* ANAMES[6] = {"A0","A1","A2","A3","A4","A5"};
  static const char* LNAMES[16] = {"LED0","LED1","LED2","LED3","LED4","LED5","LED6","LED7","LED8","LED9","LED10","LED11","LED12","LED13","LED14","LED15"};
  g_s.regs[REG_MODE1] = 0x11;
  g_s.regs[REG_MODE2] = 0x04;
  g_s.regs[REG_ALLCALL] = 0xE0;
  g_s.regs[REG_PRESCALE] = 0x1E;
  g_s.expect_reg = true;
  uint8_t addr = 0x40;
  for (int i = 0; i < 6; i++) {
    g_s.addr_pins[i] = vx_pin_register(ANAMES[i], VX_INPUT_PULLDOWN);
    if (vx_pin_read(g_s.addr_pins[i])) addr |= (uint8_t)(1u << i);
  }
  g_s.oe_n = vx_pin_register("OE", VX_INPUT_PULLDOWN);
  for (int i = 0; i < 16; i++) g_s.led[i] = vx_pin_register(LNAMES[i], VX_OUTPUT_LOW);

  vx_i2c_config cfg = {
    .address = addr,
    .scl = vx_pin_register("SCL", VX_INPUT),
    .sda = vx_pin_register("SDA", VX_INPUT),
    .on_connect = on_connect,
    .on_read = on_read,
    .on_write = on_write,
    .on_stop = on_stop,
    .user_data = &g_s,
  };
  vx_i2c_attach(&cfg);
  vx_log("FabZero PCA9685PW ready");
}
