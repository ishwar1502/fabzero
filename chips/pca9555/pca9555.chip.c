// FabZero Virtual Chip: NXP PCA9555PW 16-Bit I2C GPIO Expander
// License: AGPL-3.0-only | ABI: velxio-chips / Wokwi C99 -> WASM
// Registers 0x00..0x07 (INPUT/OUTPUT/POLINV/CONFIG ports 0 & 1), open-drain nINT.

#include "../common/fabzero_chip_abi.h"

#define PCA9555_REG_INPUT0   0x00
#define PCA9555_REG_INPUT1   0x01
#define PCA9555_REG_OUTPUT0  0x02
#define PCA9555_REG_OUTPUT1  0x03
#define PCA9555_REG_POLINV0  0x04
#define PCA9555_REG_POLINV1  0x05
#define PCA9555_REG_CONFIG0  0x06
#define PCA9555_REG_CONFIG1  0x07

typedef struct {
  uint8_t address;
  uint8_t reg_ptr;
  bool    expecting_reg;
  uint8_t ext_in[2];      // external logic levels presented to pins
  uint8_t latched_in[2];  // last sampled value for nINT edge detect
  uint8_t out[2];         // output latch (POR = 0xFF)
  uint8_t polinv[2];      // polarity inversion (POR = 0x00)
  uint8_t config[2];      // 1=input, 0=output (POR = 0xFF)
  bool    int_n;          // open-drain active-low interrupt
} pca9555_state_t;

static uint8_t _pca9555_effective_in(const pca9555_state_t *s, uint8_t port) {
  uint8_t cfg = s->config[port];
  uint8_t raw = (uint8_t)((s->ext_in[port] & cfg) | (s->out[port] & (uint8_t)~cfg));
  // Polarity inversion applies only to input-configured bits per datasheet 6.2.
  return (uint8_t)((raw ^ (s->polinv[port] & cfg)));
}

FZ_EXPORT(pca9555_init) void pca9555_init(pca9555_state_t *s, uint8_t i2c_addr) {
  fz_zero(s, sizeof(*s));
  s->address = (uint8_t)(i2c_addr & 0x7Fu);
  s->out[0] = 0xFFu; s->out[1] = 0xFFu;
  s->config[0] = 0xFFu; s->config[1] = 0xFFu;
  s->ext_in[0] = 0xFFu; s->ext_in[1] = 0xFFu;
  s->latched_in[0] = 0xFFu; s->latched_in[1] = 0xFFu;
  s->expecting_reg = true;
  s->int_n = true;
}

FZ_EXPORT(pca9555_set_inputs) void pca9555_set_inputs(pca9555_state_t *s, uint16_t mask16) {
  uint8_t new0 = (uint8_t)(mask16 & 0xFFu);
  uint8_t new1 = (uint8_t)((mask16 >> 8) & 0xFFu);
  if (((new0 ^ s->ext_in[0]) & s->config[0]) || ((new1 ^ s->ext_in[1]) & s->config[1])) {
    s->int_n = false;  // assert open-drain nINT on input transition
  }
  s->ext_in[0] = new0;
  s->ext_in[1] = new1;
}

FZ_EXPORT(pca9555_get_outputs) uint16_t pca9555_get_outputs(const pca9555_state_t *s) {
  uint8_t o0 = (uint8_t)(s->out[0] & ~s->config[0]);
  uint8_t o1 = (uint8_t)(s->out[1] & ~s->config[1]);
  return (uint16_t)(((uint16_t)o1 << 8) | o0);
}

FZ_EXPORT(pca9555_i2c_start) void pca9555_i2c_start(pca9555_state_t *s) {
  s->expecting_reg = true;
}

FZ_EXPORT(pca9555_i2c_write) bool pca9555_i2c_write(pca9555_state_t *s, uint8_t byte) {
  if (s->expecting_reg) {
    s->reg_ptr = (uint8_t)(byte & 0x07u);
    s->expecting_reg = false;
    return true;
  }
  uint8_t port = (uint8_t)(s->reg_ptr & 0x01u);
  switch (s->reg_ptr) {
    case PCA9555_REG_OUTPUT0:
    case PCA9555_REG_OUTPUT1: s->out[port] = byte; break;
    case PCA9555_REG_POLINV0:
    case PCA9555_REG_POLINV1: s->polinv[port] = byte; break;
    case PCA9555_REG_CONFIG0:
    case PCA9555_REG_CONFIG1: s->config[port] = byte; break;
    default: break;  // INPUT registers are read-only
  }
  // PCA9555 pairs flip bit 0 on sequential writes (e.g. 0x02 <-> 0x03).
  s->reg_ptr ^= 0x01u;
  return true;
}

FZ_EXPORT(pca9555_i2c_read) uint8_t pca9555_i2c_read(pca9555_state_t *s) {
  uint8_t port = (uint8_t)(s->reg_ptr & 0x01u);
  uint8_t val = 0;
  switch (s->reg_ptr) {
    case PCA9555_REG_INPUT0:
    case PCA9555_REG_INPUT1:
      val = _pca9555_effective_in(s, port);
      s->latched_in[port] = s->ext_in[port];
      if (((s->latched_in[0] ^ s->ext_in[0]) & s->config[0]) == 0u &&
          ((s->latched_in[1] ^ s->ext_in[1]) & s->config[1]) == 0u) {
        s->int_n = true;  // clear nINT once changed input-configured bits are read
      }
      break;
    case PCA9555_REG_OUTPUT0:
    case PCA9555_REG_OUTPUT1: val = s->out[port]; break;
    case PCA9555_REG_POLINV0:
    case PCA9555_REG_POLINV1: val = s->polinv[port]; break;
    case PCA9555_REG_CONFIG0:
    case PCA9555_REG_CONFIG1: val = s->config[port]; break;
  }
  s->reg_ptr ^= 0x01u;
  return val;
}

fz_i2c_chip_t pca9555_as_chip(pca9555_state_t *s) {
  fz_i2c_chip_t c = {
    "PCA9555PW", s->address, s,
    (void (*)(void *))pca9555_i2c_start,
    (bool (*)(void *, uint8_t))pca9555_i2c_write,
    (uint8_t (*)(void *))pca9555_i2c_read,
    NULL
  };
  return c;
}
