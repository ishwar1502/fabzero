// FabZero Virtual Chip: TI INA226AIDGSR High-Side/Low-Side I2C Power Monitor
// License: AGPL-3.0-only | ABI: velxio-chips / Wokwi C99 -> WASM
// Big-endian 16-bit registers: Config(0x00), ShuntV(0x01, 2.5uV/LSB), BusV(0x02, 1.25mV/LSB),
// Power(0x03), Current(0x04), Cal(0x05), MaskEn(0x06), AlertLimit(0x07), MfgID(0xFE), DieID(0xFF).

#include "../common/fabzero_chip_abi.h"

static inline int32_t _fz_round_i32(float x) {
  return (int32_t)(x >= 0.0f ? x + 0.5f : x - 0.5f);
}

#define INA226_REG_CONFIG   0x00
#define INA226_REG_SHUNT_V  0x01
#define INA226_REG_BUS_V    0x02
#define INA226_REG_POWER    0x03
#define INA226_REG_CURRENT  0x04
#define INA226_REG_CALIB    0x05
#define INA226_REG_MASK_EN  0x06
#define INA226_REG_ALERT    0x07
#define INA226_REG_MFG_ID   0xFE
#define INA226_REG_DIE_ID   0xFF

typedef struct {
  uint8_t  address;
  uint8_t  reg_ptr;
  uint8_t  byte_idx;
  bool     expecting_reg;
  uint8_t  tx_buf[2];
  uint16_t regs[8];
  float    shunt_ohm;
  float    bus_v;
  float    current_a;
  bool     alert_n;  // active-low ALERT pin
} ina226_state_t;

static void _ina226_recompute(ina226_state_t *s) {
  float shunt_v = s->current_a * s->shunt_ohm;
  int32_t shunt_raw = _fz_round_i32(shunt_v / 2.5e-6f);
  if (shunt_raw > 32767) shunt_raw = 32767;
  if (shunt_raw < -32768) shunt_raw = -32768;

  int32_t bus_raw = _fz_round_i32(s->bus_v / 1.25e-3f);
  if (bus_raw < 0) bus_raw = 0;
  if (bus_raw > 32767) bus_raw = 32767;

  uint16_t cal = s->regs[INA226_REG_CALIB];
  int32_t cur_raw = (int32_t)((shunt_raw * (int32_t)cal) / 2048);
  if (cur_raw > 32767) cur_raw = 32767;
  if (cur_raw < -32768) cur_raw = -32768;

  int32_t pwr_raw = (int32_t)((((cur_raw < 0 ? -cur_raw : cur_raw) * bus_raw)) / 20000);
  if (pwr_raw > 65535) pwr_raw = 65535;

  s->regs[INA226_REG_SHUNT_V] = (uint16_t)(int16_t)shunt_raw;
  s->regs[INA226_REG_BUS_V] = (uint16_t)bus_raw;
  s->regs[INA226_REG_CURRENT] = (uint16_t)(int16_t)cur_raw;
  s->regs[INA226_REG_POWER] = (uint16_t)pwr_raw;

  // Evaluate Mask/Enable ALERT comparator bits (SOL=15, SUL=14, BOL=13, BUL=12, POL=11)
  uint16_t mask = s->regs[INA226_REG_MASK_EN];
  uint16_t lim = s->regs[INA226_REG_ALERT];
  bool trip = false;
  if ((mask & (1u << 15)) && (int16_t)s->regs[INA226_REG_SHUNT_V] > (int16_t)lim) trip = true;
  if ((mask & (1u << 14)) && (int16_t)s->regs[INA226_REG_SHUNT_V] < (int16_t)lim) trip = true;
  if ((mask & (1u << 13)) && s->regs[INA226_REG_BUS_V] > lim) trip = true;
  if ((mask & (1u << 12)) && s->regs[INA226_REG_BUS_V] < lim) trip = true;
  if ((mask & (1u << 11)) && s->regs[INA226_REG_POWER] > lim) trip = true;

  if (trip) {
    s->regs[INA226_REG_MASK_EN] |= (1u << 4);  // AFF (Alert Function Flag)
    s->alert_n = false;
  } else if (!(mask & 0x0001u)) {  // not latched
    s->regs[INA226_REG_MASK_EN] &= (uint16_t)~(1u << 4);
    s->alert_n = true;
  }
}

FZ_EXPORT(ina226_init) void ina226_init(ina226_state_t *s, uint8_t i2c_addr, float shunt_ohm) {
  fz_zero(s, sizeof(*s));
  s->address = (uint8_t)(i2c_addr & 0x7Fu);
  s->shunt_ohm = shunt_ohm > 0.0f ? shunt_ohm : 0.020f;  // 20 mOhm default (RoboESP-S3 v5)
  s->regs[INA226_REG_CONFIG] = 0x4127u;  // datasheet POR
  s->bus_v = 7.4f;
  s->current_a = 0.0f;
  s->expecting_reg = true;
  s->alert_n = true;
  _ina226_recompute(s);
}

FZ_EXPORT(ina226_set_telemetry) void ina226_set_telemetry(ina226_state_t *s, float bus_v, float current_a) {
  s->bus_v = bus_v;
  s->current_a = current_a;
  _ina226_recompute(s);
}

static uint16_t _ina226_read_reg(const ina226_state_t *s, uint8_t reg) {
  if (reg <= 0x07u) return s->regs[reg];
  if (reg == INA226_REG_MFG_ID) return 0x5449u;  // "TI"
  if (reg == INA226_REG_DIE_ID) return 0x2260u;
  return 0x0000u;
}

FZ_EXPORT(ina226_i2c_start) void ina226_i2c_start(ina226_state_t *s) {
  s->expecting_reg = true;
  s->byte_idx = 0;
}

FZ_EXPORT(ina226_i2c_write) bool ina226_i2c_write(ina226_state_t *s, uint8_t byte) {
  if (s->expecting_reg) {
    s->reg_ptr = byte;
    s->byte_idx = 0;
    s->expecting_reg = false;
    return true;
  }
  if (s->byte_idx < 2) {
    s->tx_buf[s->byte_idx++] = byte;
  }
  if (s->byte_idx == 2) {
    uint16_t val = fz_be16(s->tx_buf);
    if (s->reg_ptr == INA226_REG_CONFIG && (val & 0x8000u)) {
      ina226_init(s, s->address, s->shunt_ohm);  // RST bit
    } else if (s->reg_ptr == INA226_REG_CONFIG || s->reg_ptr == INA226_REG_CALIB ||
               s->reg_ptr == INA226_REG_MASK_EN || s->reg_ptr == INA226_REG_ALERT) {
      s->regs[s->reg_ptr] = val;
      _ina226_recompute(s);
    }
    s->byte_idx = 0;
  }
  return true;
}

FZ_EXPORT(ina226_i2c_read) uint8_t ina226_i2c_read(ina226_state_t *s) {
  uint16_t val = _ina226_read_reg(s, s->reg_ptr);
  uint8_t out = (s->byte_idx == 0) ? (uint8_t)((val >> 8) & 0xFFu) : (uint8_t)(val & 0xFFu);
  s->byte_idx = (uint8_t)(s->byte_idx ^ 1u);
  if (s->byte_idx == 0 && s->reg_ptr == INA226_REG_MASK_EN) {
    // Reading Mask/Enable clears latch flag per datasheet 7.6.7.
    s->regs[INA226_REG_MASK_EN] &= (uint16_t)~(1u << 4);
    s->alert_n = true;
  }
  return out;
}

fz_i2c_chip_t ina226_as_chip(ina226_state_t *s) {
  fz_i2c_chip_t c = {
    "INA226", s->address, s,
    (void (*)(void *))ina226_i2c_start,
    (bool (*)(void *, uint8_t))ina226_i2c_write,
    (uint8_t (*)(void *))ina226_i2c_read,
    NULL
  };
  return c;
}
