/*
 * FabZero Phase 2 — Wave-1 Virtual Chip Host Unit Test Suite (C99)
 * Tests PCA9685, PCA9555, INA226, BME280, VL53L0X, PCF8563T, and DRV8833.
 * License: AGPL-3.0-only
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#define CHECK(cond) do { \
  if (!(cond)) { \
    fprintf(stderr, "FAIL at %s:%d: %s\n", __FILE__, __LINE__, #cond); \
    exit(1); \
  } \
} while (0)
#undef assert
#define assert(cond) CHECK(cond)

#include "../pca9685/pca9685.chip.c"
#include "../pca9555/pca9555.chip.c"
#include "../ina226/ina226.chip.c"
#include "../bme280/bme280.chip.c"
#include "../vl53l0x/vl53l0x.chip.c"
#include "../pcf8563/pcf8563.chip.c"
#include "../drv8833/drv8833.chip.c"

static void test_pca9685(void) {
  pca9685_state_t s;
  pca9685_init(&s, 0x40);
  assert(pca9685_matches_addr(&s, 0x40));
  assert(pca9685_matches_addr(&s, 0x70)); // ALLCALL enabled at POR
  assert(!pca9685_matches_addr(&s, 0x42));

  // Set PRE_SCALE while SLEEP=1 -> ~50 Hz (prescale = 121)
  pca9685_i2c_start(&s);
  pca9685_i2c_write(&s, PCA9685_REG_PRESCALE);
  pca9685_i2c_write(&s, 121);
  float f = pca9685_get_freq_hz(&s);
  assert(f > 49.5f && f < 50.5f);

  // Wake up (SLEEP=0, AI=1), confirm PRE_SCALE write is now blocked!
  pca9685_i2c_start(&s);
  pca9685_i2c_write(&s, PCA9685_REG_MODE1);
  pca9685_i2c_write(&s, 0x21);
  pca9685_i2c_start(&s);
  pca9685_i2c_write(&s, PCA9685_REG_PRESCALE);
  pca9685_i2c_write(&s, 10);
  assert(s.regs[PCA9685_REG_PRESCALE] == 121);

  // Write CH0 ON=0, OFF=2048 (50% duty) using AI
  pca9685_i2c_start(&s);
  pca9685_i2c_write(&s, PCA9685_REG_LED0_ON_L);
  pca9685_i2c_write(&s, 0x00);
  pca9685_i2c_write(&s, 0x00);
  pca9685_i2c_write(&s, 0x00);
  pca9685_i2c_write(&s, 0x08);
  assert(fabsf(pca9685_get_duty(&s, 0) - 0.5f) < 0.001f);
  s.oe_n = true;
  assert(pca9685_get_duty(&s, 0) == 0.0f);
  printf("PASS: PCA9685 (%.2f Hz, SLEEP-gate, AI, nOE)\n", f);
}

static void test_pca9555(void) {
  pca9555_state_t s;
  pca9555_init(&s, 0x20);
  // Configure Port 0 as outputs, Port 1 as inputs
  pca9555_i2c_start(&s);
  pca9555_i2c_write(&s, PCA9555_REG_CONFIG0);
  pca9555_i2c_write(&s, 0x00);
  pca9555_i2c_write(&s, 0xFF);
  // Drive Port 0 = 0xA5
  pca9555_i2c_start(&s);
  pca9555_i2c_write(&s, PCA9555_REG_OUTPUT0);
  pca9555_i2c_write(&s, 0xA5);
  assert((pca9555_get_outputs(&s) & 0xFFu) == 0xA5u);

  // Flip external Port 1 input -> nINT asserts LOW
  pca9555_set_inputs(&s, 0x5A00u);
  assert(!s.int_n);
  // Read INPUT1 -> returns 0x5A and clears nINT
  pca9555_i2c_start(&s);
  pca9555_i2c_write(&s, PCA9555_REG_INPUT1);
  assert(pca9555_i2c_read(&s) == 0x5Au);
  assert(s.int_n);
  printf("PASS: PCA9555 (outputs 0xA5, inputs 0x5A, nINT edge/clear)\n");
}

static void test_ina226(void) {
  ina226_state_t s;
  ina226_init(&s, 0x41, 0.020f);  // 20 mOhm shunt
  // Verify MfgID == 0x5449 ("TI") and DieID == 0x2260
  ina226_i2c_start(&s);
  ina226_i2c_write(&s, INA226_REG_MFG_ID);
  uint16_t mfg = ((uint16_t)ina226_i2c_read(&s) << 8) | ina226_i2c_read(&s);
  assert(mfg == 0x5449u);
  ina226_i2c_start(&s);
  ina226_i2c_write(&s, INA226_REG_DIE_ID);
  uint16_t die = ((uint16_t)ina226_i2c_read(&s) << 8) | ina226_i2c_read(&s);
  assert(die == 0x2260u);

  // Set calibration = 512 (Current_LSB = 0.5mA for 20mOhm), 7.5V @ 2.0A -> shunt=40mV
  ina226_i2c_start(&s);
  ina226_i2c_write(&s, INA226_REG_CALIB);
  ina226_i2c_write(&s, 0x02);
  ina226_i2c_write(&s, 0x00);
  ina226_set_telemetry(&s, 7.5f, 2.0f);
  assert(s.regs[INA226_REG_BUS_V] == 6000u);     // 7.5V / 1.25mV
  assert(s.regs[INA226_REG_SHUNT_V] == 16000u);  // 40mV / 2.5uV
  assert(s.regs[INA226_REG_CURRENT] == 4000u);   // 2.0A / 0.5mA
  assert(s.regs[INA226_REG_POWER] == 1200u);     // 15W / (25 * 0.5mA)

  // Under-voltage ALERT (< 6.5V = 5200 LSB)
  ina226_i2c_start(&s);
  ina226_i2c_write(&s, INA226_REG_ALERT);
  ina226_i2c_write(&s, (uint8_t)(5200 >> 8));
  ina226_i2c_write(&s, (uint8_t)(5200 & 0xFF));
  ina226_i2c_start(&s);
  ina226_i2c_write(&s, INA226_REG_MASK_EN);
  ina226_i2c_write(&s, (uint8_t)(1u << 4));  // BUL = bit 12 -> high byte 0x10
  ina226_i2c_write(&s, 0x00);
  assert(s.alert_n);
  ina226_set_telemetry(&s, 5.8f, 1.5f);
  assert(!s.alert_n);
  printf("PASS: INA226 (TI ID, 7.5V/2.0A/15W math, BUL ALERT)\n");
}

static void test_bme280(void) {
  bme280_state_t s;
  bme280_init(&s, 0x76);
  bme280_i2c_start(&s);
  bme280_i2c_write(&s, BME280_REG_ID);
  assert(bme280_i2c_read(&s) == 0x60u);

  bme280_set_env(&s, 31.5f, 1005.2f, 68.0f);
  bme280_i2c_start(&s);
  bme280_i2c_write(&s, BME280_REG_PRESS_MSB);
  uint8_t buf[8];
  for (int i = 0; i < 8; i++) buf[i] = bme280_i2c_read(&s);
  int32_t adc_P = ((int32_t)buf[0] << 12) | ((int32_t)buf[1] << 4) | (buf[2] >> 4);
  int32_t adc_T = ((int32_t)buf[3] << 12) | ((int32_t)buf[4] << 4) | (buf[5] >> 4);
  int32_t adc_H = ((int32_t)buf[6] << 8) | buf[7];

  int32_t tf = 0;
  float t_out = _bme280_comp_T(&s, adc_T, &tf) / 100.0f;
  float p_out = _bme280_comp_P(&s, adc_P, tf) / 25600.0f;
  float h_out = _bme280_comp_H(&s, adc_H, tf) / 1024.0f;
  assert(fabsf(t_out - 31.5f) < 0.05f);
  assert(fabsf(p_out - 1005.2f) < 0.2f);
  assert(fabsf(h_out - 68.0f) < 0.5f);
  printf("PASS: BME280 (ID 0x60, round-trip %.2fC %.2fhPa %.2f%%RH)\n", t_out, p_out, h_out);
}

static void test_vl53l0x(void) {
  vl53l0x_state_t s;
  vl53l0x_init(&s, 0x29);
  vl53l0x_i2c_start(&s);
  vl53l0x_i2c_write(&s, VL53L0X_REG_IDENT_MODEL_ID);
  assert(vl53l0x_i2c_read(&s) == 0xEEu);
  assert(vl53l0x_i2c_read(&s) == 0xAAu);
  assert(vl53l0x_i2c_read(&s) == 0x10u);

  vl53l0x_set_distance_mm(&s, 845u);
  vl53l0x_i2c_start(&s);
  vl53l0x_i2c_write(&s, 0x1E);
  uint16_t mm = ((uint16_t)vl53l0x_i2c_read(&s) << 8) | vl53l0x_i2c_read(&s);
  assert(mm == 845u);

  // Clear interrupt, trigger single-shot measurement
  vl53l0x_i2c_start(&s);
  vl53l0x_i2c_write(&s, VL53L0X_REG_SYS_INT_CLEAR);
  vl53l0x_i2c_write(&s, 0x01);
  assert(!s.data_ready);
  vl53l0x_i2c_start(&s);
  vl53l0x_i2c_write(&s, VL53L0X_REG_SYSRANGE_START);
  vl53l0x_i2c_write(&s, 0x01);
  assert(s.data_ready);
  printf("PASS: VL53L0X (Model 0xEEAA10, 845mm ranging, INT clear/retrigger)\n");
}

static void test_pcf8563(void) {
  pcf8563_state_t s;
  pcf8563_init(&s, 0x51);
  // Test leap-year rollover: 2024-02-28 23:59:58 -> +3s -> 2024-02-29 00:00:01
  pcf8563_set_datetime(&s, 2024, 2, 28, 3, 23, 59, 58);
  pcf8563_tick_ms(&s, 3000u);
  assert(fz_from_bcd(s.regs[PCF8563_REG_MONTHS] & 0x1Fu) == 2u);
  assert(fz_from_bcd(s.regs[PCF8563_REG_DAYS] & 0x3Fu) == 29u);
  assert(fz_from_bcd(s.regs[PCF8563_REG_HOURS] & 0x3Fu) == 0u);
  assert(fz_from_bcd(s.regs[PCF8563_REG_SECONDS] & 0x7Fu) == 1u);

  // Test STOP bit freezes time
  pcf8563_i2c_start(&s);
  pcf8563_i2c_write(&s, PCF8563_REG_CTRL1);
  pcf8563_i2c_write(&s, 0x20);
  pcf8563_tick_ms(&s, 5000u);
  assert(fz_from_bcd(s.regs[PCF8563_REG_SECONDS] & 0x7Fu) == 1u);
  printf("PASS: PCF8563T (leap-year 2024-02-29 rollover, STOP gate)\n");
}

static void test_drv8833(void) {
  drv8833_state_t s;
  drv8833_init(&s, 7.4f, 0.1f);
  assert(fabsf(drv8833_get_chop_limit_a(&s) - 2.0f) < 0.01f);
  drv8833_set_inputs(&s, true, true, false, false, true);
  assert(s.mode[0] == DRV_FORWARD && fabsf(s.motor_v[0] - 7.4f) < 0.01f);
  assert(s.mode[1] == DRV_REVERSE && fabsf(s.motor_v[1] + 7.4f) < 0.01f);
  assert(s.n_fault);

  // Stall Motor A -> over-current trips nFAULT LOW & shuts outputs
  drv8833_set_load_current(&s, 0, 4.2f);
  assert(!s.n_fault && s.motor_v[0] == 0.0f && s.motor_v[1] == 0.0f);
  // Sleep toggle resets fault
  drv8833_set_load_current(&s, 0, 0.5f);
  drv8833_set_inputs(&s, false, false, false, false, false);
  drv8833_set_inputs(&s, true, false, false, false, false);
  assert(s.n_fault);
  printf("PASS: DRV8833 (H-bridge truth table, 2.0A chop, OCP nFAULT/reset)\n");
}

int main(void) {
  test_pca9685();
  test_pca9555();
  test_ina226();
  test_bme280();
  test_vl53l0x();
  test_pcf8563();
  test_drv8833();
  printf("ALL 7 WAVE-1 VIRTUAL CHIP TESTS PASSED!\n");
  return 0;
}
