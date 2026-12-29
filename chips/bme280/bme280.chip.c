// FabZero Virtual Chip: Bosch BME280 Temperature / Humidity / Pressure Sensor
// License: AGPL-3.0-only | ABI: velxio-chips / Wokwi C99 -> WASM
// Includes real Bosch datasheet calibration NVM (0x88..0xA1, 0xE1..0xE7) and exact
// forward/inverse integer compensation so unmodified drivers read injected °C / hPa / %RH.

#include "../common/fabzero_chip_abi.h"

#define BME280_REG_ID        0xD0
#define BME280_REG_RESET     0xE0
#define BME280_REG_CTRL_HUM  0xF2
#define BME280_REG_STATUS    0xF3
#define BME280_REG_CTRL_MEAS 0xF4
#define BME280_REG_CONFIG    0xF5
#define BME280_REG_PRESS_MSB 0xF7

typedef struct {
  uint8_t address;
  uint8_t regs[256];
  uint8_t reg_ptr;
  bool    expecting_reg;
  float   temp_c;
  float   press_hpa;
  float   hum_pct;
  int32_t t_fine;
  // Bosch datasheet reference calibration coefficients
  uint16_t dig_T1; int16_t dig_T2, dig_T3;
  uint16_t dig_P1; int16_t dig_P2, dig_P3, dig_P4, dig_P5, dig_P6, dig_P7, dig_P8, dig_P9;
  uint8_t  dig_H1, dig_H3; int16_t dig_H2, dig_H4, dig_H5; int8_t dig_H6;
} bme280_state_t;

static int32_t _bme280_comp_T(const bme280_state_t *s, int32_t adc_T, int32_t *out_tfine) {
  int32_t var1 = ((((adc_T >> 3) - ((int32_t)s->dig_T1 << 1))) * ((int32_t)s->dig_T2)) >> 11;
  int32_t var2 = (((((adc_T >> 4) - ((int32_t)s->dig_T1)) * ((adc_T >> 4) - ((int32_t)s->dig_T1))) >> 12) * ((int32_t)s->dig_T3)) >> 14;
  int32_t tf = var1 + var2;
  if (out_tfine) *out_tfine = tf;
  return (tf * 5 + 128) >> 8;  // 0.01 degC
}

static uint32_t _bme280_comp_P(const bme280_state_t *s, int32_t adc_P, int32_t tf) {
  int64_t var1 = ((int64_t)tf) - 128000;
  int64_t var2 = var1 * var1 * (int64_t)s->dig_P6;
  var2 += (var1 * (int64_t)s->dig_P5) << 17;
  var2 += ((int64_t)s->dig_P4) << 35;
  var1 = ((var1 * var1 * (int64_t)s->dig_P3) >> 8) + ((var1 * (int64_t)s->dig_P2) << 12);
  var1 = (((((int64_t)1) << 47) + var1) * ((int64_t)s->dig_P1)) >> 33;
  if (var1 == 0) return 0;
  int64_t p = 1048576 - adc_P;
  p = (((p << 31) - var2) * 3125) / var1;
  var1 = (((int64_t)s->dig_P9) * (p >> 13) * (p >> 13)) >> 25;
  var2 = (((int64_t)s->dig_P8) * p) >> 19;
  p = ((p + var1 + var2) >> 8) + (((int64_t)s->dig_P7) << 4);
  return (uint32_t)p;  // Q24.8 Pa
}

static uint32_t _bme280_comp_H(const bme280_state_t *s, int32_t adc_H, int32_t tf) {
  int32_t vx = tf - 76800;
  vx = (((((adc_H << 14) - (((int32_t)s->dig_H4) << 20) - (((int32_t)s->dig_H5) * vx)) + 16384) >> 15) *
        (((((((vx * ((int32_t)s->dig_H6)) >> 10) * (((vx * ((int32_t)s->dig_H3)) >> 11) + 32768)) >> 10) + 2097152) *
          ((int32_t)s->dig_H2) + 8192) >> 14));
  vx = vx - (((((vx >> 15) * (vx >> 15)) >> 7) * ((int32_t)s->dig_H1)) >> 4);
  vx = vx < 0 ? 0 : vx;
  vx = vx > 419430400 ? 419430400 : vx;
  return (uint32_t)(vx >> 12);  // Q22.10 %RH
}

static void _bme280_put_le16(uint8_t *r, uint8_t addr, uint16_t v) {
  r[addr] = (uint8_t)(v & 0xFFu);
  r[addr + 1] = (uint8_t)((v >> 8) & 0xFFu);
}

static void _bme280_encode_env(bme280_state_t *s) {
  // Binary-search exact 20-bit/16-bit raw ADC values matching official Bosch math.
  int32_t target_t = (int32_t)(s->temp_c * 100.0f);
  int32_t lo = 200000, hi = 900000;
  while (lo < hi) {
    int32_t mid = (lo + hi) / 2;
    if (_bme280_comp_T(s, mid, NULL) < target_t) lo = mid + 1;
    else hi = mid;
  }
  int32_t adc_T = lo;
  _bme280_comp_T(s, adc_T, &s->t_fine);

  uint32_t target_p = (uint32_t)(s->press_hpa * 100.0f * 256.0f);
  int32_t plo = 100000, phi = 900000;
  // Raw pressure is inversely proportional to Pa in Bosch ADC.
  while (plo < phi) {
    int32_t mid = (plo + phi) / 2;
    if (_bme280_comp_P(s, mid, s->t_fine) > target_p) plo = mid + 1;
    else phi = mid;
  }
  int32_t adc_P = plo;

  uint32_t target_h = (uint32_t)(s->hum_pct * 1024.0f);
  int32_t hlo = 0, hhi = 65535;
  while (hlo < hhi) {
    int32_t mid = (hlo + hhi) / 2;
    if (_bme280_comp_H(s, mid, s->t_fine) < target_h) hlo = mid + 1;
    else hhi = mid;
  }
  int32_t adc_H = hlo;

  s->regs[0xF7] = (uint8_t)((adc_P >> 12) & 0xFFu);
  s->regs[0xF8] = (uint8_t)((adc_P >> 4) & 0xFFu);
  s->regs[0xF9] = (uint8_t)((adc_P << 4) & 0xF0u);
  s->regs[0xFA] = (uint8_t)((adc_T >> 12) & 0xFFu);
  s->regs[0xFB] = (uint8_t)((adc_T >> 4) & 0xFFu);
  s->regs[0xFC] = (uint8_t)((adc_T << 4) & 0xF0u);
  s->regs[0xFD] = (uint8_t)((adc_H >> 8) & 0xFFu);
  s->regs[0xFE] = (uint8_t)(adc_H & 0xFFu);
}

FZ_EXPORT(bme280_set_env) void bme280_set_env(bme280_state_t *s, float temp_c, float press_hpa, float hum_pct) {
  s->temp_c = temp_c < -40.0f ? -40.0f : (temp_c > 85.0f ? 85.0f : temp_c);
  s->press_hpa = press_hpa < 300.0f ? 300.0f : (press_hpa > 1100.0f ? 1100.0f : press_hpa);
  s->hum_pct = hum_pct < 0.0f ? 0.0f : (hum_pct > 100.0f ? 100.0f : hum_pct);
  _bme280_encode_env(s);
}

FZ_EXPORT(bme280_init) void bme280_init(bme280_state_t *s, uint8_t i2c_addr) {
  fz_zero(s, sizeof(*s));
  s->address = (uint8_t)(i2c_addr & 0x7Fu);
  s->expecting_reg = true;
  // Standard Bosch BME280 trimming parameters (datasheet Table 16 example)
  s->dig_T1 = 27504; s->dig_T2 = 26435; s->dig_T3 = -1000;
  s->dig_P1 = 36477; s->dig_P2 = -10685; s->dig_P3 = 3024;
  s->dig_P4 = 2855;  s->dig_P5 = 140;    s->dig_P6 = -7;
  s->dig_P7 = 15500; s->dig_P8 = -14600; s->dig_P9 = 6000;
  s->dig_H1 = 75;    s->dig_H2 = 370;    s->dig_H3 = 0;
  s->dig_H4 = 300;   s->dig_H5 = 50;     s->dig_H6 = 30;

  uint8_t *r = s->regs;
  r[BME280_REG_ID] = 0x60u;
  _bme280_put_le16(r, 0x88, s->dig_T1);
  _bme280_put_le16(r, 0x8A, (uint16_t)s->dig_T2);
  _bme280_put_le16(r, 0x8C, (uint16_t)s->dig_T3);
  _bme280_put_le16(r, 0x8E, s->dig_P1);
  _bme280_put_le16(r, 0x90, (uint16_t)s->dig_P2);
  _bme280_put_le16(r, 0x92, (uint16_t)s->dig_P3);
  _bme280_put_le16(r, 0x94, (uint16_t)s->dig_P4);
  _bme280_put_le16(r, 0x96, (uint16_t)s->dig_P5);
  _bme280_put_le16(r, 0x98, (uint16_t)s->dig_P6);
  _bme280_put_le16(r, 0x9A, (uint16_t)s->dig_P7);
  _bme280_put_le16(r, 0x9C, (uint16_t)s->dig_P8);
  _bme280_put_le16(r, 0x9E, (uint16_t)s->dig_P9);
  r[0xA1] = s->dig_H1;
  _bme280_put_le16(r, 0xE1, (uint16_t)s->dig_H2);
  r[0xE3] = s->dig_H3;
  r[0xE4] = (uint8_t)((s->dig_H4 >> 4) & 0xFFu);
  r[0xE5] = (uint8_t)((s->dig_H4 & 0x0Fu) | ((s->dig_H5 & 0x0Fu) << 4));
  r[0xE6] = (uint8_t)((s->dig_H5 >> 4) & 0xFFu);
  r[0xE7] = (uint8_t)s->dig_H6;

  bme280_set_env(s, 25.0f, 1013.25f, 45.0f);
}

FZ_EXPORT(bme280_i2c_start) void bme280_i2c_start(bme280_state_t *s) {
  s->expecting_reg = true;
}

FZ_EXPORT(bme280_i2c_write) bool bme280_i2c_write(bme280_state_t *s, uint8_t byte) {
  if (s->expecting_reg) {
    s->reg_ptr = byte;
    s->expecting_reg = false;
    return true;
  }
  if (s->reg_ptr == BME280_REG_RESET && byte == 0xB6u) {
    float t = s->temp_c, p = s->press_hpa, h = s->hum_pct;
    bme280_init(s, s->address);
    bme280_set_env(s, t, p, h);
    return true;
  }
  if (s->reg_ptr == BME280_REG_CTRL_HUM || s->reg_ptr == BME280_REG_CTRL_MEAS || s->reg_ptr == BME280_REG_CONFIG) {
    s->regs[s->reg_ptr] = byte;
    if (s->reg_ptr == BME280_REG_CTRL_MEAS && (byte & 0x03u) != 0) {
      _bme280_encode_env(s);  // forced or normal mode refreshes measurement regs
    }
  }
  s->reg_ptr++;
  return true;
}

FZ_EXPORT(bme280_i2c_read) uint8_t bme280_i2c_read(bme280_state_t *s) {
  return s->regs[s->reg_ptr++];  // BME280 auto-increments on burst read
}

fz_i2c_chip_t bme280_as_chip(bme280_state_t *s) {
  fz_i2c_chip_t c = {
    "BME280", s->address, s,
    (void (*)(void *))bme280_i2c_start,
    (bool (*)(void *, uint8_t))bme280_i2c_write,
    (uint8_t (*)(void *))bme280_i2c_read,
    NULL
  };
  return c;
}
