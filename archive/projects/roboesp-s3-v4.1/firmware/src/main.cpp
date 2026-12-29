/**
 * RoboESP-S3 Ultimate v4.1 (Zero-Jumper Edition) — Bring-Up Firmware
 *
 * ZERO 0-Ohm mode jumpers! EVERY peripheral operates simultaneously:
 *   - Dual PCA9685:
 *       U10 @ 0x40 (50 Hz)   -> 16 servos (S1-S4 J10-13 + PWM4-15 free on J17)
 *       U22 @ 0x42 (1.5 kHz) -> 4WD DC motors M1-M4 (ch0-7) + 4x MOSFET loads Q7-Q10 (ch8-11)
 *   - PCA9555 @ 0x20 -> P00-04 5-way nav, P05-07 LoRa ctrl, P10=DRV_nSLEEP, P11=DRV_nFAULT, P12-17 free
 *   - Native dedicated ESP32-S3-N16R8 pins:
 *       IO4-7   = FREE SPARE GPIOs (broken out on J19!)
 *       IO15/16 = I2S Audio DOUT/DIN (MAX98357A + INMP441), IO3/IO21 = LRC/BCLK
 *       IO17/18 = CAN TX/RX (SN65HVD230, 1 Mbps)
 *       IO2/14  = IR TX/RX (940nm + TSOP38238)
 *       IO48/47 = HC-SR04 Ultrasonic TRIG/ECHO (5V->3.0V divider)
 *       IO39-42 = SPI (microSD J20 + SX1262 LoRa DNP)
 *       IO8/9   = I2C Bus (9 unique devices, zero collisions!)
 *       IO38    = D3 + LD1..LD8 slim 8-LED RGB status strip (9 pixels total)
 */

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_NeoPixel.h>

// ---- Dedicated Native ESP32-S3-N16R8 Pins (ZERO conflicts!) ----
constexpr int PIN_SPARE_IO4 = 4;   // Free on J19!
constexpr int PIN_SPARE_IO5 = 5;   // Free on J19!
constexpr int PIN_SPARE_IO6 = 6;   // Free on J19!
constexpr int PIN_SPARE_IO7 = 7;   // Free on J19!

constexpr int PIN_I2S_LRC   = 3;
constexpr int PIN_I2S_BCLK  = 21;
constexpr int PIN_I2S_DOUT  = 15;  // MAX98357A speaker amp
constexpr int PIN_I2S_DIN   = 16;  // INMP441 MEMS mic

constexpr int PIN_CAN_TX    = 17;  // SN65HVD230DR
constexpr int PIN_CAN_RX    = 18;

constexpr int PIN_IR_TX     = 2;   // Q11 + D5 940nm IR LED
constexpr int PIN_IR_RX     = 14;  // U21 TSOP38238 38 kHz

constexpr int PIN_US_TRIG   = 48;  // J9 HC-SR04 trigger
constexpr int PIN_US_ECHO   = 47;  // J9 HC-SR04 echo (5V->3.0V divider)

constexpr int PIN_I2C_SDA   = 8;
constexpr int PIN_I2C_SCL   = 9;

constexpr int PIN_SD_CS     = 39;
constexpr int PIN_SD_MOSI   = 40;
constexpr int PIN_SD_SCK    = 41;
constexpr int PIN_SD_MISO   = 42;

constexpr int PIN_ENC1_A    = 10;
constexpr int PIN_ENC1_B    = 11;
constexpr int PIN_ENC2_A    = 12;
constexpr int PIN_ENC2_B    = 13;

constexpr int PIN_VBAT_ADC  = 1;   // Backup divider alongside INA226
constexpr int PIN_RGB_LED   = 38;  // D3 + LD1..LD8 (9 pixels total)
constexpr int PIN_BOOT_BTN  = 0;

// ---- 9 Unique I2C Device Addresses ----
constexpr uint8_t ADDR_PCA9555      = 0x20;
constexpr uint8_t ADDR_VL53L0X      = 0x29;
constexpr uint8_t ADDR_OLED         = 0x3C;
constexpr uint8_t ADDR_PCA_SERVOS   = 0x40; // 50 Hz servos (ch0-15)
constexpr uint8_t ADDR_INA226       = 0x41; // 20 mOhm shunt power meter
constexpr uint8_t ADDR_PCA_MOTORS   = 0x42; // 1.5 kHz M1-M4 (ch0-7) + 4x MOSFET (ch8-11)
constexpr uint8_t ADDR_PCF8563      = 0x51;
constexpr uint8_t ADDR_MPU6050      = 0x68;
constexpr uint8_t ADDR_BME280       = 0x76;

Adafruit_NeoPixel rgbStrip(9, PIN_RGB_LED, NEO_GRB + NEO_KHZ800);
volatile long encLeft = 0, encRight = 0;
bool pcaServosOk = false, pcaMotorsOk = false, pcaGpioOk = false, inaOk = false;

void IRAM_ATTR isrEnc1A() { encLeft += (digitalRead(PIN_ENC1_A) == digitalRead(PIN_ENC1_B)) ? 1 : -1; }
void IRAM_ATTR isrEnc2A() { encRight += (digitalRead(PIN_ENC2_A) == digitalRead(PIN_ENC2_B)) ? 1 : -1; }

bool i2cWriteReg(uint8_t addr, uint8_t reg, uint8_t val) {
  Wire.beginTransmission(addr); Wire.write(reg); Wire.write(val);
  return Wire.endTransmission() == 0;
}

bool i2cReadBytes(uint8_t addr, uint8_t reg, uint8_t *buf, uint8_t len) {
  Wire.beginTransmission(addr); Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(addr, len) != len) return false;
  for (uint8_t i = 0; i < len; i++) buf[i] = Wire.read();
  return true;
}

// Configure PCA9685 frequency: 50 Hz (prescale 121) or ~1526 Hz (prescale 3)
bool initPCA9685(uint8_t addr, uint8_t prescale) {
  if (!i2cWriteReg(addr, 0x00, 0x10)) return false;
  delay(5);
  if (!i2cWriteReg(addr, 0xFE, prescale)) return false;
  if (!i2cWriteReg(addr, 0x00, 0x20)) return false;
  delay(5);
  return i2cWriteReg(addr, 0x00, 0xA0);
}

void setPWMDuty(uint8_t addr, uint8_t ch, uint16_t offTicks) {
  if (ch > 15) return;
  offTicks = constrain(offTicks, 0, 4095);
  Wire.beginTransmission(addr);
  Wire.write(0x06 + 4 * ch);
  Wire.write(0x00); Wire.write(0x00);
  Wire.write(offTicks & 0xFF); Wire.write((offTicks >> 8) & 0x0F);
  Wire.endTransmission();
}

// Drive any of the 4 DC motors (0..3) at -100..+100% via U22 (0x42, 1.5 kHz)
void setMotor4WD(uint8_t idx0to3, int pct) {
  if (!pcaMotorsOk || idx0to3 > 3) return;
  pct = constrain(pct, -100, 100);
  uint16_t duty = map(abs(pct), 0, 100, 0, 4095);
  uint8_t chA = idx0to3 * 2, chB = idx0to3 * 2 + 1;
  setPWMDuty(ADDR_PCA_MOTORS, chA, pct > 0 ? duty : 0);
  setPWMDuty(ADDR_PCA_MOTORS, chB, pct < 0 ? duty : 0);
}

// Drive any of the 4 AO3400A MOSFET loads (0..3) at 0..100% via U22 ch8..11 (1.5 kHz)
void setMosfetLoad(uint8_t idx0to3, uint8_t pct) {
  if (!pcaMotorsOk || idx0to3 > 3) return;
  setPWMDuty(ADDR_PCA_MOTORS, 8 + idx0to3, map(constrain(pct, 0, 100), 0, 100, 0, 4095));
}

bool initPCA9555() {
  // P00-04 inputs (nav), P05-07 outputs (LoRa)
  // P10 output (DRV_nSLEEP), P11 input (DRV_nFAULT), P12-17 inputs (J18 free)
  if (!i2cWriteReg(ADDR_PCA9555, 0x06, 0x1F)) return false;
  if (!i2cWriteReg(ADDR_PCA9555, 0x07, 0xFE)) return false;
  i2cWriteReg(ADDR_PCA9555, 0x02, 0x60); // LoRa CS/RST HIGH
  return i2cWriteReg(ADDR_PCA9555, 0x03, 0x00); // DRV_nSLEEP LOW (safe OFF)
}

void setDriversEnabled(bool en) {
  if (!pcaGpioOk) return;
  i2cWriteReg(ADDR_PCA9555, 0x03, en ? 0x01 : 0x00); // P10
}

void scanI2C() {
  Serial.println("[I2C] Scanning SDA=IO8 SCL=IO9 (expecting up to 9 unique devices)...");
  int found = 0;
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) {
      Serial.printf("  -> 0x%02X\n", a);
      if (a == ADDR_INA226) inaOk = true;
      found++;
    }
  }
  Serial.printf("[I2C] Found %d / 9 devices\n", found);
}

void setup() {
  pinMode(PIN_BOOT_BTN, INPUT_PULLUP);
  pinMode(PIN_US_TRIG, OUTPUT);
  pinMode(PIN_US_ECHO, INPUT);
  pinMode(PIN_ENC1_A, INPUT_PULLUP); pinMode(PIN_ENC1_B, INPUT_PULLUP);
  pinMode(PIN_ENC2_A, INPUT_PULLUP); pinMode(PIN_ENC2_B, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC1_A), isrEnc1A, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC2_A), isrEnc2A, CHANGE);

  Serial.begin(115200);
  delay(800);
  Serial.println("\n=== RoboESP-S3 Ultimate v4.1 (Zero-Jumper) Self-Test ===");

  rgbStrip.begin(); rgbStrip.setBrightness(64);
  for (int i = 0; i < 9; i++) rgbStrip.setPixelColor(i, rgbStrip.Color(0, 180, 255));
  rgbStrip.show();

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
  scanI2C();
  pcaGpioOk   = initPCA9555();
  pcaServosOk = initPCA9685(ADDR_PCA_SERVOS, 121); // 50 Hz
  pcaMotorsOk = initPCA9685(ADDR_PCA_MOTORS, 3);   // ~1526 Hz
  if (pcaMotorsOk) {
    for (uint8_t i = 0; i < 4; i++) { setMotor4WD(i, 0); setMosfetLoad(i, 0); }
    setDriversEnabled(true);
  }
  Serial.printf("[INIT] PCA9555=%d | SERVOS(0x40)=%d | MOTORS(0x42)=%d | INA226=%d\n",
                pcaGpioOk, pcaServosOk, pcaMotorsOk, inaOk);
}

void loop() {
  delay(500);
}
