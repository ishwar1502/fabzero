/**
 * RoboESP-S3 Ultimate v4.0 — Hardware Bring-Up & Self-Test Firmware
 *
 * MCU: ESP32-S3-WROOM-1-N16R8 (16 MB Flash, 8 MB Octal PSRAM, IO35-37 & IO45-46 NC)
 * Serial console: native USB-C (IO19 D-, IO20 D+, USB CDC on boot).
 *
 * Smart I2C Bus (IO8 SDA / IO9 SCL, 8 unique devices, zero conflicts):
 *   0x20 : PCA9555PW     (16-bit GPIO expander: P00-04 5-way nav, P05-07 LoRa ctrl, P10-17 J18)
 *   0x29 : VL53L0X       (Time-of-Flight laser distance, up to 2 m)
 *   0x3C : 1.3" OLED     (SSD1306 / SH1106 display on J21 B.Cu bay)
 *   0x40 : PCA9685PW     (16-ch PWM: PWM0-3 servos, PWM4-11 J17, PWM12-15 4x MOSFET loads)
 *   0x41 : INA226AIDGSR  (High-side VMOT power meter: 20 mOhm shunt, 4.1 A full-scale)
 *   0x51 : PCF8563T      (RTC w/ 32.768 kHz crystal Y1 for microSD timestamps)
 *   0x68 : MPU-6050      (6-axis IMU)
 *   0x76 : BME280        (Temperature / Humidity / Pressure / Altitude)
 *
 * Default 0R Mode-Select Jumpers:
 *   POPULATED : R57-60 (Audio I2S + CAN on IO15-18), R65/R68 (IR TX/RX on IO2/IO14)
 *   DNP ALT   : R61-64 (4WD Motors M3/M4 on IO15-18), R66/R69 (HC-SR04 on IO2/IO14)
 *
 * SAFETY: Place robot on a stand (wheels off ground) before motor/load tests.
 */

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_NeoPixel.h>

// ---- Motor Drivers (DRV8833PWP / AT8833CT) ----
constexpr int PIN_DRV_NSLEEP = 48; // HIGH = enable drivers (10k pull-down -> safe OFF at boot)
constexpr int PIN_DRV_NFAULT = 47; // LOW  = fault

constexpr int PIN_M1_IN1 = 4;
constexpr int PIN_M1_IN2 = 5;
constexpr int PIN_M2_IN1 = 6;
constexpr int PIN_M2_IN2 = 7;

// ---- Shared Mux Pins (0R Jumper-Selectable) ----
constexpr int PIN_MUX_IO15 = 15; // Default: I2S_DOUT (MAX98357A) | Alt DNP: M3_IN1
constexpr int PIN_MUX_IO16 = 16; // Default: I2S_DIN  (INMP441)   | Alt DNP: M3_IN2
constexpr int PIN_MUX_IO17 = 17; // Default: CAN_TX   (SN65HVD230)| Alt DNP: M4_IN1
constexpr int PIN_MUX_IO18 = 18; // Default: CAN_RX   (SN65HVD230)| Alt DNP: M4_IN2
constexpr int PIN_MUX_IO2  = 2;  // Default: IR_TX    (Q11 940nm) | Alt DNP: US_TRIG
constexpr int PIN_MUX_IO14 = 14; // Default: IR_RX    (TSOP38238) | Alt DNP: US_ECHO

// ---- Dedicated I2S Audio Clocks (MAX98357A + INMP441) ----
constexpr int PIN_I2S_LRC  = 3;
constexpr int PIN_I2S_BCLK = 21;

// ---- I2C Bus (8 Unique Devices) ----
constexpr int PIN_I2C_SDA = 8;
constexpr int PIN_I2C_SCL = 9;
constexpr uint8_t ADDR_PCA9555 = 0x20;
constexpr uint8_t ADDR_VL53L0X = 0x29;
constexpr uint8_t ADDR_OLED    = 0x3C;
constexpr uint8_t ADDR_PCA9685 = 0x40;
constexpr uint8_t ADDR_INA226  = 0x41;
constexpr uint8_t ADDR_PCF8563 = 0x51;
constexpr uint8_t ADDR_MPU6050 = 0x68;
constexpr uint8_t ADDR_BME280  = 0x76;

// ---- SPI Bus (microSD + Optional SX1262 LoRa DNP) ----
constexpr int PIN_SD_CS   = 39; // microSD J20 push-push (B.Cu left edge)
constexpr int PIN_SD_MOSI = 40;
constexpr int PIN_SD_SCK  = 41;
constexpr int PIN_SD_MISO = 42;
// SX1262 LoRa control pins live on PCA9555: P05=CS, P06=RST, P07=DIO1

// ---- Encoders, Battery ADC & RGB Status Strip ----
constexpr int PIN_ENC1_A   = 10;
constexpr int PIN_ENC1_B   = 11;
constexpr int PIN_ENC2_A   = 12;
constexpr int PIN_ENC2_B   = 13;
constexpr int PIN_VBAT_ADC = 1;   // ADC1_CH0, R4=100k / R5=33k
constexpr int PIN_RGB_LED  = 38;  // D3 front + LD1..LD8 back edge status bar (9 pixels total!)
constexpr int PIN_BOOT_BTN = 0;

constexpr uint8_t RGB_TOTAL_PIXELS = 9; // D3 (index 0) + LD1..LD8 (indices 1..8)
constexpr uint8_t RGB_BRIGHTNESS   = 64; // 25% cap (~70 mA max for bar)

constexpr float VBAT_DIV_RATIO  = 33.0f / (100.0f + 33.0f);
constexpr float VBAT_CUTOFF_V   = 6.10f;
constexpr float INA_SHUNT_OHM   = 0.020f;

Adafruit_NeoPixel rgbStrip(RGB_TOTAL_PIXELS, PIN_RGB_LED, NEO_GRB + NEO_KHZ800);

volatile long encLeft = 0;
volatile long encRight = 0;
bool pca9685Ok = false;
bool pca9555Ok = false;
bool ina226Ok  = false;

void IRAM_ATTR isrEnc1A() { encLeft += (digitalRead(PIN_ENC1_A) == digitalRead(PIN_ENC1_B)) ? 1 : -1; }
void IRAM_ATTR isrEnc2A() { encRight += (digitalRead(PIN_ENC2_A) == digitalRead(PIN_ENC2_B)) ? 1 : -1; }

bool i2cWriteReg(uint8_t addr, uint8_t reg, uint8_t val) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

bool i2cReadBytes(uint8_t addr, uint8_t reg, uint8_t *buf, uint8_t len) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(addr, len) != len) return false;
  for (uint8_t i = 0; i < len; i++) buf[i] = Wire.read();
  return true;
}

bool initPCA9685() {
  if (!i2cWriteReg(ADDR_PCA9685, 0x00, 0x10)) return false;
  delay(5);
  if (!i2cWriteReg(ADDR_PCA9685, 0xFE, 0x79)) return false; // 50 Hz
  if (!i2cWriteReg(ADDR_PCA9685, 0x00, 0x20)) return false;
  delay(5);
  return i2cWriteReg(ADDR_PCA9685, 0x00, 0xA0);
}

// PCA9685 ch0-3: Servos (J10-J13) | ch12-15: 4x AO3400A MOSFET Loads (J24)
void setPCA9685Duty(uint8_t ch, uint16_t offTicks) {
  if (!pca9685Ok || ch > 15) return;
  offTicks = constrain(offTicks, 0, 4095);
  Wire.beginTransmission(ADDR_PCA9685);
  Wire.write(0x06 + 4 * ch);
  Wire.write(0x00);
  Wire.write(0x00);
  Wire.write(offTicks & 0xFF);
  Wire.write((offTicks >> 8) & 0x0F);
  Wire.endTransmission();
}

void setMosfetLoadPct(uint8_t loadIdx0to3, uint8_t pct) {
  if (loadIdx0to3 > 3) return;
  uint16_t ticks = map(constrain(pct, 0, 100), 0, 100, 0, 4095);
  setPCA9685Duty(12 + loadIdx0to3, ticks);
}

bool initPCA9555() {
  // Port 0: P00-04 inputs (5-way nav), P05-07 outputs (LoRa CS/RST/DIO1)
  // Port 1: P10-17 free inputs (J18)
  if (!i2cWriteReg(ADDR_PCA9555, 0x06, 0x1F)) return false;
  if (!i2cWriteReg(ADDR_PCA9555, 0x07, 0xFF)) return false;
  return i2cWriteReg(ADDR_PCA9555, 0x02, 0x60); // P05=CS HIGH, P06=RST HIGH
}

float readINA226BusVolts() {
  uint8_t b[2];
  if (!i2cReadBytes(ADDR_INA226, 0x02, b, 2)) return -1.0f;
  uint16_t raw = (uint16_t)((b[0] << 8) | b[1]);
  return raw * 0.00125f; // 1.25 mV/LSB
}

float readINA226CurrentA() {
  uint8_t b[2];
  if (!i2cReadBytes(ADDR_INA226, 0x01, b, 2)) return 0.0f;
  int16_t raw = (int16_t)((b[0] << 8) | b[1]);
  float vShunt = raw * 2.5e-6f; // 2.5 uV/LSB
  return vShunt / INA_SHUNT_OHM;
}

float readBatteryVolts() {
  uint32_t mv = 0;
  for (int i = 0; i < 16; i++) mv += analogReadMilliVolts(PIN_VBAT_ADC);
  return ((mv / 16.0f) / 1000.0f) / VBAT_DIV_RATIO;
}

void setStatusBar(uint8_t r, uint8_t g, uint8_t b) {
  for (uint8_t i = 0; i < RGB_TOTAL_PIXELS; i++) {
    rgbStrip.setPixelColor(i, rgbStrip.Color(r, g, b));
  }
  rgbStrip.show();
}

void scanI2C() {
  Serial.println("[I2C] Scanning SDA=IO8 SCL=IO9 (expecting up to 8 unique devices)...");
  int found = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      const char *name = "";
      switch (addr) {
        case ADDR_PCA9555: name = " (PCA9555 16-bit GPIO + 5-way nav)"; break;
        case ADDR_VL53L0X: name = " (VL53L0X ToF Laser)"; break;
        case ADDR_OLED:    name = " (1.3\" OLED Display)"; break;
        case ADDR_PCA9685: name = " (PCA9685 16-ch PWM + 4x MOSFET)"; break;
        case ADDR_INA226:  name = " (INA226 Power Meter)"; break;
        case ADDR_PCF8563: name = " (PCF8563T RTC)"; break;
        case ADDR_MPU6050: name = " (MPU-6050 6-axis IMU)"; break;
        case ADDR_BME280:  name = " (BME280 Env Sensor)"; break;
        default: break;
      }
      Serial.printf("  -> 0x%02X%s\n", addr, name);
      if (addr == ADDR_INA226) ina226Ok = true;
      found++;
    }
  }
  Serial.printf("[I2C] Total found: %d / 8\n", found);
}

void setup() {
  pinMode(PIN_DRV_NSLEEP, OUTPUT);
  digitalWrite(PIN_DRV_NSLEEP, LOW);
  pinMode(PIN_DRV_NFAULT, INPUT_PULLUP);
  pinMode(PIN_BOOT_BTN, INPUT_PULLUP);
  pinMode(PIN_ENC1_A, INPUT_PULLUP);
  pinMode(PIN_ENC1_B, INPUT_PULLUP);
  pinMode(PIN_ENC2_A, INPUT_PULLUP);
  pinMode(PIN_ENC2_B, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC1_A), isrEnc1A, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC2_A), isrEnc2A, CHANGE);

  analogReadResolution(12);
  analogSetPinAttenuation(PIN_VBAT_ADC, ADC_11db);

  Serial.begin(115200);
  delay(800);
  Serial.println("\n=== RoboESP-S3 Ultimate v4.0 Self-Test ===");

  rgbStrip.begin();
  rgbStrip.setBrightness(RGB_BRIGHTNESS);
  setStatusBar(0, 120, 255);

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
  scanI2C();
  pca9555Ok = initPCA9555();
  pca9685Ok = initPCA9685();
  i2cWriteReg(ADDR_MPU6050, 0x6B, 0x00);

  if (pca9685Ok) {
    for (uint8_t i = 0; i < 4; i++) setMosfetLoadPct(i, 0);
  }

  float vbat = readBatteryVolts();
  Serial.printf("[PWR] ADC=%.2fV | INA226=%s (%.2fV, %.3fA) | PCA9685=%s | PCA9555=%s\n",
                vbat, ina226Ok ? "OK" : "MISSING",
                ina226Ok ? readINA226BusVolts() : 0.0f,
                ina226Ok ? readINA226CurrentA() : 0.0f,
                pca9685Ok ? "OK" : "MISSING",
                pca9555Ok ? "OK" : "MISSING");

  if (vbat >= VBAT_CUTOFF_V) {
    digitalWrite(PIN_DRV_NSLEEP, HIGH);
    setStatusBar(0, 220, 100);
  } else {
    Serial.println("[PWR] USB-only mode (<6.1V) — motors disabled, OLED/Sensors/Audio/RGB active.");
    setStatusBar(255, 160, 0);
  }
}

void loop() {
  static uint32_t last = 0;
  if (millis() - last < 500) return;
  last = millis();

  uint8_t nav = 0xFF;
  if (pca9555Ok) i2cReadBytes(ADDR_PCA9555, 0x00, &nav, 1);

  Serial.printf("[TELEM] VBAT=%.2fV | INA=%.2fV %.3fA | ENC=(%ld,%ld) | NAV=0x%02X | nFAULT=%d\n",
                readBatteryVolts(),
                ina226Ok ? readINA226BusVolts() : 0.0f,
                ina226Ok ? readINA226CurrentA() : 0.0f,
                encLeft, encRight, nav & 0x1F, digitalRead(PIN_DRV_NFAULT));
}
