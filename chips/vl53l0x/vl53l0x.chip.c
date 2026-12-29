// FabZero Virtual Chip: ST VL53L0X Time-of-Flight Laser Distance Sensor
// License: AGPL-3.0-only | ABI: velxio-chips / Wokwi C99 -> WASM
// Model ID (0xC0=0xEE, 0xC1=0xAA, 0xC2=0x10), SYSRANGE_START (0x00),
// RESULT_INTERRUPT_STATUS (0x13), INTERRUPT_CLEAR (0x0B), range_mm at 0x1E/0x1F.

#include "../common/fabzero_chip_abi.h"

#define VL53L0X_REG_SYSRANGE_START       0x00
#define VL53L0X_REG_SYS_INT_CLEAR        0x0B
#define VL53L0X_REG_RESULT_INT_STATUS    0x13
#define VL53L0X_REG_RESULT_RANGE_STATUS  0x14
#define VL53L0X_REG_IDENT_MODEL_ID       0xC0
#define VL53L0X_REG_IDENT_REV_ID         0xC2

typedef struct {
  uint8_t  address;
  uint8_t  regs[256];
  uint8_t  reg_ptr;
  bool     expecting_reg;
  uint16_t distance_mm;
  bool     data_ready;
  bool     xshut_n;  // active-low shutdown (false = held in reset)
} vl53l0x_state_t;

static void _vl53l0x_write_range(vl53l0x_state_t *s) {
  uint16_t d = s->distance_mm;
  uint8_t status;
  if (d < 30u) {
    d = 30u;
    status = 0x58u;  // range valid w/ min clip
  } else if (d > 2000u) {
    d = 8190u;       // out-of-range sentinel used by VL53L0X drivers
    status = 0x20u;  // phase fail / no target
  } else {
    status = 0x58u;  // range valid (bits [6:3] == 11)
  }
  s->regs[VL53L0X_REG_RESULT_RANGE_STATUS] = status;
  fz_put_be16(&s->regs[0x1E], d);
  // Populate plausible signal/ambient rate words
  fz_put_be16(&s->regs[0x1A], d > 2000u ? 0u : 1200u);
  fz_put_be16(&s->regs[0x1C], 64u);
}

FZ_EXPORT(vl53l0x_init) void vl53l0x_init(vl53l0x_state_t *s, uint8_t i2c_addr) {
  fz_zero(s, sizeof(*s));
  s->address = (uint8_t)(i2c_addr & 0x7Fu);
  s->expecting_reg = true;
  s->xshut_n = true;
  s->regs[0xC0] = 0xEEu;
  s->regs[0xC1] = 0xAAu;
  s->regs[0xC2] = 0x10u;
  s->regs[0x51] = 0x00u;
  s->regs[0x61] = 0x00u;
  s->distance_mm = 420u;
  s->data_ready = true;
  s->regs[VL53L0X_REG_RESULT_INT_STATUS] = 0x04u;
  _vl53l0x_write_range(s);
}

FZ_EXPORT(vl53l0x_set_distance_mm) void vl53l0x_set_distance_mm(vl53l0x_state_t *s, uint16_t mm) {
  s->distance_mm = mm;
  _vl53l0x_write_range(s);
  s->data_ready = true;
  s->regs[VL53L0X_REG_RESULT_INT_STATUS] = 0x04u;
}

FZ_EXPORT(vl53l0x_i2c_start) void vl53l0x_i2c_start(vl53l0x_state_t *s) {
  s->expecting_reg = true;
}

FZ_EXPORT(vl53l0x_i2c_write) bool vl53l0x_i2c_write(vl53l0x_state_t *s, uint8_t byte) {
  if (!s->xshut_n) return false;
  if (s->expecting_reg) {
    s->reg_ptr = byte;
    s->expecting_reg = false;
    return true;
  }
  uint8_t reg = s->reg_ptr;
  if (reg == VL53L0X_REG_SYSRANGE_START) {
    s->regs[reg] = (uint8_t)(byte & 0xFEu);  // bit 0 clears once measurement triggers
    if (byte & 0x01u) {
      _vl53l0x_write_range(s);
      s->data_ready = true;
      s->regs[VL53L0X_REG_RESULT_INT_STATUS] = 0x04u;
    }
  } else if (reg == VL53L0X_REG_SYS_INT_CLEAR) {
    s->data_ready = false;
    s->regs[VL53L0X_REG_RESULT_INT_STATUS] = 0x00u;
  } else if (reg != 0xC0 && reg != 0xC1 && reg != 0xC2) {
    s->regs[reg] = byte;
  }
  s->reg_ptr++;
  return true;
}

FZ_EXPORT(vl53l0x_i2c_read) uint8_t vl53l0x_i2c_read(vl53l0x_state_t *s) {
  if (!s->xshut_n) return 0xFFu;
  return s->regs[s->reg_ptr++];
}

fz_i2c_chip_t vl53l0x_as_chip(vl53l0x_state_t *s) {
  fz_i2c_chip_t c = {
    "VL53L0X", s->address, s,
    (void (*)(void *))vl53l0x_i2c_start,
    (bool (*)(void *, uint8_t))vl53l0x_i2c_write,
    (uint8_t (*)(void *))vl53l0x_i2c_read,
    NULL
  };
  return c;
}
