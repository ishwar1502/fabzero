// FabZero Virtual Chip: NXP PCA9685PW 16-Channel 12-Bit I2C PWM Controller
// License: AGPL-3.0-only | ABI: velxio-chips / Wokwi C99 -> WASM
// Features: dynamic I2C addr (0x40..0x7F via A0..A5), ALLCALL (0x70), MODE1 AI,
// PRE_SCALE SLEEP-gate (real silicon rule), nOE active-low output enable, 16x 12-bit PWM.

#include "../common/fabzero_chip_abi.h"

#define PCA9685_REG_MODE1      0x00
#define PCA9685_REG_MODE2      0x01
#define PCA9685_REG_SUBADR1    0x02
#define PCA9685_REG_SUBADR2    0x03
#define PCA9685_REG_SUBADR3    0x04
#define PCA9685_REG_ALLCALLADR 0x05
#define PCA9685_REG_LED0_ON_L  0x06
#define PCA9685_REG_ALL_ON_L   0xFA
#define PCA9685_REG_ALL_OFF_H  0xFD
#define PCA9685_REG_PRESCALE   0xFE

typedef struct {
  uint8_t address;
  uint8_t regs[256];
  uint8_t reg_ptr;
  bool    expecting_reg;
  bool    oe_n;  // active-low output enable pin (false = outputs enabled)
} pca9685_state_t;

FZ_EXPORT(pca9685_init) void pca9685_init(pca9685_state_t *s, uint8_t i2c_addr) {
  fz_zero(s, sizeof(*s));
  s->address = (uint8_t)(i2c_addr & 0x7Fu);
  s->regs[PCA9685_REG_MODE1] = 0x11;      // SLEEP=1, ALLCALL=1 (datasheet POR)
  s->regs[PCA9685_REG_MODE2] = 0x04;      // OUTDRV=1 (totem-pole)
  s->regs[PCA9685_REG_SUBADR1] = 0xE2;
  s->regs[PCA9685_REG_SUBADR2] = 0xE4;
  s->regs[PCA9685_REG_SUBADR3] = 0xE8;
  s->regs[PCA9685_REG_ALLCALLADR] = 0xE0; // 7-bit 0x70
  s->regs[PCA9685_REG_PRESCALE] = 0x1E;   // ~200 Hz default
  s->expecting_reg = true;
  s->oe_n = false;
}

FZ_EXPORT(pca9685_matches_addr) bool pca9685_matches_addr(const pca9685_state_t *s, uint8_t addr7) {
  if ((addr7 & 0x7Fu) == s->address) return true;
  if ((s->regs[PCA9685_REG_MODE1] & 0x01u) && (addr7 & 0x7Fu) == (s->regs[PCA9685_REG_ALLCALLADR] >> 1)) {
    return true;
  }
  return false;
}

FZ_EXPORT(pca9685_i2c_start) void pca9685_i2c_start(pca9685_state_t *s) {
  s->expecting_reg = true;
}

FZ_EXPORT(pca9685_i2c_write) bool pca9685_i2c_write(pca9685_state_t *s, uint8_t byte) {
  if (s->expecting_reg) {
    s->reg_ptr = byte;
    s->expecting_reg = false;
    return true;
  }
  uint8_t reg = s->reg_ptr;
  if (reg == PCA9685_REG_PRESCALE) {
    // PRE_SCALE is writable only while SLEEP bit (MODE1.4) is set (datasheet 7.3.5).
    if (s->regs[PCA9685_REG_MODE1] & 0x10u) {
      s->regs[reg] = byte < 0x03u ? 0x03u : byte;
    }
  } else if (reg >= PCA9685_REG_ALL_ON_L && reg <= PCA9685_REG_ALL_OFF_H) {
    uint8_t offset = (uint8_t)(reg - PCA9685_REG_ALL_ON_L);
    s->regs[reg] = byte;
    for (uint8_t ch = 0; ch < 16; ch++) {
      s->regs[PCA9685_REG_LED0_ON_L + ch * 4 + offset] = byte;
    }
  } else {
    s->regs[reg] = byte;
    if (reg == PCA9685_REG_MODE1 && (byte & 0x80u)) {
      s->regs[reg] &= (uint8_t)~0x80u;  // RESTART self-clears
    }
  }
  if (s->regs[PCA9685_REG_MODE1] & 0x20u) {
    s->reg_ptr++;
  }
  return true;
}

FZ_EXPORT(pca9685_i2c_read) uint8_t pca9685_i2c_read(pca9685_state_t *s) {
  uint8_t val = s->regs[s->reg_ptr];
  if (s->regs[PCA9685_REG_MODE1] & 0x20u) {
    s->reg_ptr++;
  }
  return val;
}

FZ_EXPORT(pca9685_get_freq_hz) float pca9685_get_freq_hz(const pca9685_state_t *s) {
  return 25000000.0f / (4096.0f * (float)(s->regs[PCA9685_REG_PRESCALE] + 1));
}

FZ_EXPORT(pca9685_get_duty) float pca9685_get_duty(const pca9685_state_t *s, uint8_t ch) {
  if (ch >= 16 || s->oe_n || (s->regs[PCA9685_REG_MODE1] & 0x10u)) return 0.0f;
  uint8_t base = (uint8_t)(PCA9685_REG_LED0_ON_L + ch * 4);
  uint16_t on_t  = (uint16_t)s->regs[base] | (uint16_t)((s->regs[base + 1] & 0x1Fu) << 8);
  uint16_t off_t = (uint16_t)s->regs[base + 2] | (uint16_t)((s->regs[base + 3] & 0x1Fu) << 8);
  if (off_t & 0x1000u) return 0.0f;  // FULL OFF wins over FULL ON per datasheet
  if (on_t & 0x1000u)  return 1.0f;  // FULL ON
  int16_t span = (int16_t)(off_t & 0x0FFFu) - (int16_t)(on_t & 0x0FFFu);
  if (span < 0) span += 4096;
  return (float)span / 4096.0f;
}

fz_i2c_chip_t pca9685_as_chip(pca9685_state_t *s) {
  fz_i2c_chip_t c = {
    "PCA9685PW", s->address, s,
    (void (*)(void *))pca9685_i2c_start,
    (bool (*)(void *, uint8_t))pca9685_i2c_write,
    (uint8_t (*)(void *))pca9685_i2c_read,
    NULL
  };
  return c;
}
