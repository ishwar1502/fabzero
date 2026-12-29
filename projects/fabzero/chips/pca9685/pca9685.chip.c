// FabZero Virtual Chip: NXP PCA9685PW 16-Channel 12-Bit I2C PWM Controller
// Written for the open-source velxio-chips / Wokwi custom-chip C -> WASM ABI.
// Supports dynamic I2C addressing (0x40..0x7F via A0..A5), MODE1 auto-increment,
// PRE_SCALE frequency register, and all 16 LEDn_ON/OFF 12-bit duty channels.

#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

// Minimal portable register model (compile cleanly w/ Emscripten or GCC host tests)
#define PCA9685_REG_MODE1      0x00
#define PCA9685_REG_MODE2      0x01
#define PCA9685_REG_LED0_ON_L  0x06
#define PCA9685_REG_ALL_OFF_H  0xFD
#define PCA9685_REG_PRESCALE   0xFE

typedef struct {
  uint8_t address;
  uint8_t regs[256];
  uint8_t reg_ptr;
  bool    expecting_reg;
} pca9685_state_t;

void pca9685_init(pca9685_state_t *s, uint8_t i2c_addr) {
  memset(s, 0, sizeof(*s));
  s->address = i2c_addr;
  s->regs[PCA9685_REG_MODE1] = 0x11;     // SLEEP=1, ALLCALL=1 (datasheet POR)
  s->regs[PCA9685_REG_MODE2] = 0x04;     // OUTDRV=1 (totem-pole)
  s->regs[PCA9685_REG_PRESCALE] = 0x1E;  // ~200 Hz default
  s->expecting_reg = true;
}

void pca9685_i2c_start(pca9685_state_t *s) {
  s->expecting_reg = true;
}

bool pca9685_i2c_write(pca9685_state_t *s, uint8_t byte) {
  if (s->expecting_reg) {
    s->reg_ptr = byte;
    s->expecting_reg = false;
    return true;
  }
  uint8_t reg = s->reg_ptr;
  // PRE_SCALE can only be changed while SLEEP bit (MODE1.4) is set (real silicon rule!)
  if (reg == PCA9685_REG_PRESCALE) {
    if (s->regs[PCA9685_REG_MODE1] & 0x10) {
      s->regs[reg] = byte;
    }
  } else {
    s->regs[reg] = byte;
    // Handle RESTART bit clear on write
    if (reg == PCA9685_REG_MODE1 && (byte & 0x80)) {
      s->regs[reg] &= (uint8_t)~0x80;
    }
  }
  // Auto-increment pointer if MODE1.AI (bit 5) is enabled
  if (s->regs[PCA9685_REG_MODE1] & 0x20) {
    s->reg_ptr++;
  }
  return true;
}

uint8_t pca9685_i2c_read(pca9685_state_t *s) {
  uint8_t val = s->regs[s->reg_ptr];
  if (s->regs[PCA9685_REG_MODE1] & 0x20) {
    s->reg_ptr++;
  }
  return val;
}

float pca9685_get_freq_hz(const pca9685_state_t *s) {
  return 25000000.0f / (4096.0f * (float)(s->regs[PCA9685_REG_PRESCALE] + 1));
}

float pca9685_get_duty(const pca9685_state_t *s, uint8_t ch) {
  if (ch >= 16) return 0.0f;
  uint8_t base = PCA9685_REG_LED0_ON_L + ch * 4;
  uint16_t on_t  = (uint16_t)s->regs[base] | ((uint16_t)(s->regs[base + 1] & 0x1F) << 8);
  uint16_t off_t = (uint16_t)s->regs[base + 2] | ((uint16_t)(s->regs[base + 3] & 0x1F) << 8);
  if (off_t & 0x1000) return 0.0f; // FULL OFF
  if (on_t & 0x1000)  return 1.0f; // FULL ON
  int16_t span = (int16_t)(off_t & 0x0FFF) - (int16_t)(on_t & 0x0FFF);
  if (span < 0) span += 4096;
  return (float)span / 4096.0f;
}
