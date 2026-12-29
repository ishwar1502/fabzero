/**
 * RoboESP-S3 v2.0 — Hardware Bring-Up & Self-Test Firmware
 *
 * Pin map matches docs/DESIGN_GUIDE.md and kicad/RoboESP-S3.kicad_sch 1:1.
 * Serial console runs over native USB-C (GPIO19/GPIO20, USB CDC on boot).
 *
 * Hardware changes in v2.0:
 *  - Buzzer removed; IO21 now drives the back-side 8x8 WS2812B-2020-V6 RGB
 *    matrix via SN74AHCT1G125 level shifter (capped <=25% brightness = ~0.58 A).
 *  - PCA9685 (I2C 0x40) drives servos S1-S4 (PWM0-3) + 12 extra PWM (J17).
 *  - PCA9555 (I2C 0x20) adds 16x 5V-tolerant I2C GPIOs (J18).
 *  - Native IO3 and IO39-IO42 are freed and broken out on DevKit header J19.
 *
 * SAFETY: Put the robot on a stand (wheels off the ground!) before running
 * motor and servo tests.
 */

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_NeoPixel.h>

// ---- Motor Driver 1 & 2 (DRV8833PWP / AT8833CT) ----
constexpr int PIN_DRV_NSLEEP = 48; // HIGH = enable drivers (10k pull-down -> safe OFF at boot)
constexpr int PIN_DRV_NFAULT = 47; // LOW  = fault (overcurrent / thermal / UVLO)

constexpr int PIN_M1_IN1 = 4;
constexpr int PIN_M1_IN2 = 5;
constexpr int PIN_M2_IN1 = 6;
constexpr int PIN_M2_IN2 = 7;
constexpr int PIN_M3_IN1 = 15;
constexpr int PIN_M3_IN2 = 16;
constexpr int PIN_M4_IN1 = 17;
constexpr int PIN_M4_IN2 = 18;

// ---- I2C Bus & Expanders ----
constexpr int PIN_I2C_SDA = 8;
constexpr int PIN_I2C_SCL = 9;
constexpr uint8_t ADDR_PCA9555 = 0x20;
constexpr uint8_t ADDR_PCA9685 = 0x40;
constexpr uint8_t ADDR_MPU6050 = 0x68;

// ---- Sensors, Encoders & microSD (SPI on freed IO39-42) ----
constexpr int PIN_SD_CS   = 39; // J20 microSD push-push slot (B.Cu, 10k pull-up)
constexpr int PIN_SD_MOSI = 40;
constexpr int PIN_SD_SCK  = 41;
constexpr int PIN_SD_MISO = 42;
constexpr int PIN_ENC1_A  = 10;
constexpr int PIN_ENC1_B  = 11;
constexpr int PIN_ENC2_A  = 12;
constexpr int PIN_ENC2_B  = 13;
constexpr int PIN_US_TRIG = 2;
constexpr int PIN_US_ECHO = 14; // Divided 5V -> 3.00V via R36 (10k) / R37 (15k)

// ---- Power, RGB Status & Back 8x8 RGB Matrix ----
constexpr int PIN_VBAT_ADC   = 1;  // ADC1_CH0 (Wi-Fi safe!), R4=100k / R5=33k
constexpr int PIN_MATRIX_DIN = 21; // -> R41 (1k) -> SN74AHCT1G125 -> R39 (330R) -> LD1..LD96
constexpr int PIN_RGB_LED    = 38; // Front status D3 WS2812B-2020-V6 via 330R
constexpr int PIN_BOOT_BTN   = 0;  // Active LOW

constexpr uint8_t MATRIX_COLS = 12;
constexpr uint8_t MATRIX_ROWS = 8;
constexpr uint8_t MATRIX_MAX_BRIGHTNESS = 64; // 25% cap -> ~0.84 A worst-case white on +5V_BUCK

constexpr float VBAT_DIV_RATIO = 33.0f / (100.0f + 33.0f); // 0.24812
constexpr float VBAT_LOW_WARN_V = 6.60f;                   // 3.30V/cell warning
constexpr float VBAT_CUTOFF_V   = 6.10f;                   // 3.05V/cell software stop

// ---- Objects ----
Adafruit_NeoPixel statusLed(1, PIN_RGB_LED, NEO_GRB + NEO_KHZ800);
Adafruit_NeoPixel matrix(MATRIX_COLS * MATRIX_ROWS, PIN_MATRIX_DIN, NEO_GRB + NEO_KHZ800);

volatile long encLeft = 0;
volatile long encRight = 0;
bool pca9685Ok = false;
bool pca9555Ok = false;

void IRAM_ATTR isrEnc1A() {
  encLeft += (digitalRead(PIN_ENC1_A) == digitalRead(PIN_ENC1_B)) ? 1 : -1;
}
void IRAM_ATTR isrEnc2A() {
  encRight += (digitalRead(PIN_ENC2_A) == digitalRead(PIN_ENC2_B)) ? 1 : -1;
}

// ---- Minimal I2C Register Helpers ----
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

// ---- PCA9685 (16-ch 12-bit PWM @ 50 Hz for servos) ----
bool initPCA9685() {
  if (!i2cWriteReg(ADDR_PCA9685, 0x00, 0x10)) return false; // MODE1: sleep
  delay(5);
  // 25 MHz / (4096 * 50 Hz) - 1 = 121 (0x79)
  if (!i2cWriteReg(ADDR_PCA9685, 0xFE, 0x79)) return false; // PRE_SCALE
  if (!i2cWriteReg(ADDR_PCA9685, 0x00, 0x20)) return false; // Wake + auto-increment
  delay(5);
  return i2cWriteReg(ADDR_PCA9685, 0x00, 0xA0);             // Restart + auto-increment
}

void setPCA9685ServoDeg(uint8_t ch, uint8_t deg) {
  if (!pca9685Ok || ch > 15) return;
  deg = constrain(deg, 0, 180);
  // 500..2400 us @ 50 Hz (4.883 us/tick) -> 102..492 ticks
  uint16_t off = map(deg, 0, 180, 102, 492);
  Wire.beginTransmission(ADDR_PCA9685);
  Wire.write(0x06 + 4 * ch);
  Wire.write(0x00); // ON_L
  Wire.write(0x00); // ON_H
  Wire.write(off & 0xFF);
  Wire.write((off >> 8) & 0x0F);
  Wire.endTransmission();
}

// ---- PCA9555 (16-bit I2C GPIO Expander) ----
bool initPCA9555() {
  // Port 0 (P00..P07) = outputs, Port 1 (P10..P17) = inputs
  if (!i2cWriteReg(ADDR_PCA9555, 0x06, 0x00)) return false;
  if (!i2cWriteReg(ADDR_PCA9555, 0x07, 0xFF)) return false;
  return i2cWriteReg(ADDR_PCA9555, 0x02, 0x00);
}

bool readPCA9555Port1(uint8_t &val) {
  return i2cReadBytes(ADDR_PCA9555, 0x01, &val, 1);
}

// ---- Back 8x8 Serpentine RGB Matrix ----
uint16_t matrixXY(uint8_t x, uint8_t y) {
  // Even rows left->right, odd rows right->left (matches B.Cu MAT_D1..63)
  return (y % 2 == 0) ? (y * MATRIX_COLS + x) : (y * MATRIX_COLS + (MATRIX_COLS - 1 - x));
}

void drawSmileMatrix(uint8_t mood = 0) {
  static const char *smile[8] = {
    "..XXXX..",
    ".X....X.",
    "X.O..O.X",
    "X......X",
    "X.M..M.X",
    "X..MM..X",
    ".X....X.",
    "..XXXX..",
  };
  uint32_t cBorder = (mood == 2) ? matrix.Color(255, 60, 40) : matrix.Color(56, 189, 248);
  uint32_t cEye    = (mood == 1) ? matrix.Color(255, 190, 0) : matrix.Color(52, 211, 153);
  uint32_t cMouth  = matrix.Color(244, 114, 182);

  matrix.clear();
  for (uint8_t r = 0; r < 8; r++) {
    for (uint8_t c = 0; c < 8; c++) {
      char ch = smile[r][c];
      uint32_t col = 0;
      if (ch == 'X') col = cBorder;
      else if (ch == 'O') col = cEye;
      else if (ch == 'M') col = cMouth;
      if (col) matrix.setPixelColor(matrixXY(c, r), col);
    }
  }
  matrix.show();
}

float readBatteryVolts() {
  uint32_t mv = 0;
  constexpr int SAMPLES = 16;
  for (int i = 0; i < SAMPLES; i++) {
    mv += analogReadMilliVolts(PIN_VBAT_ADC);
  }
  float adcV = (mv / (float)SAMPLES) / 1000.0f;
  return adcV / VBAT_DIV_RATIO;
}

void setLed(uint8_t r, uint8_t g, uint8_t b) {
  statusLed.setPixelColor(0, statusLed.Color(r, g, b));
  statusLed.show();
}

// Drive one H-bridge (-255 .. +255). 0 = coast.
void setMotorPins(int in1, int in2, int speed) {
  speed = constrain(speed, -255, 255);
  if (speed > 0) {
    analogWrite(in1, speed);
    analogWrite(in2, 0);
  } else if (speed < 0) {
    analogWrite(in1, 0);
    analogWrite(in2, -speed);
  } else {
    analogWrite(in1, 0);
    analogWrite(in2, 0);
  }
}

void stopAllMotors() {
  setMotorPins(PIN_M1_IN1, PIN_M1_IN2, 0);
  setMotorPins(PIN_M2_IN1, PIN_M2_IN2, 0);
  setMotorPins(PIN_M3_IN1, PIN_M3_IN2, 0);
  setMotorPins(PIN_M4_IN1, PIN_M4_IN2, 0);
}

float readUltrasonicCm() {
  digitalWrite(PIN_US_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_US_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_US_TRIG, LOW);
  long durUs = pulseIn(PIN_US_ECHO, HIGH, 25000); // ~4.3m timeout
  if (durUs == 0) return -1.0f;
  return durUs * 0.0343f / 2.0f;
}

void scanI2C() {
  Serial.println("[I2C] Scanning SDA=IO8 SCL=IO9...");
  int found = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      const char *name = "";
      if (addr == ADDR_PCA9555) name = " (PCA9555 16-bit GPIO Exp)";
      else if (addr == ADDR_PCA9685) name = " (PCA9685 16-ch PWM/Servo)";
      else if (addr == ADDR_MPU6050) name = " (MPU-6050 IMU)";
      Serial.printf("  -> Found 0x%02X%s\n", addr, name);
      found++;
    }
  }
  if (!found) Serial.println("  -> No I2C devices detected.");
}

bool readMpu6050AccelZ(int16_t &az) {
  uint8_t b[2];
  if (!i2cReadBytes(ADDR_MPU6050, 0x3F, b, 2)) return false;
  az = (int16_t)((b[0] << 8) | b[1]);
  return true;
}

void setup() {
  pinMode(PIN_DRV_NSLEEP, OUTPUT);
  digitalWrite(PIN_DRV_NSLEEP, LOW); // Keep motors off during init
  pinMode(PIN_DRV_NFAULT, INPUT_PULLUP);
  pinMode(PIN_BOOT_BTN, INPUT_PULLUP);

  pinMode(PIN_US_TRIG, OUTPUT);
  pinMode(PIN_US_ECHO, INPUT);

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
  Serial.println("\n=== RoboESP-S3 v2.0 Self-Test ===");

  // Front RGB status LED + back 8x8 matrix (hardware-safe 25% brightness cap)
  statusLed.begin();
  statusLed.setBrightness(32);
  setLed(0, 80, 255);

  matrix.begin();
  matrix.setBrightness(MATRIX_MAX_BRIGHTNESS);
  drawSmileMatrix(0);

  // I2C bring-up: PCA9555 (0x20), PCA9685 (0x40), MPU-6050 (0x68)
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
  scanI2C();
  pca9555Ok = initPCA9555();
  pca9685Ok = initPCA9685();
  i2cWriteReg(ADDR_MPU6050, 0x6B, 0x00); // Wake MPU-6050 if present

  if (pca9685Ok) {
    for (uint8_t ch = 0; ch < 4; ch++) setPCA9685ServoDeg(ch, 90);
  }

  float vbat = readBatteryVolts();
  Serial.printf("[PWR] VBAT = %.2f V | PCA9685=%s | PCA9555=%s\n",
                vbat, pca9685Ok ? "OK" : "MISSING", pca9555Ok ? "OK" : "MISSING");

  if (vbat >= VBAT_CUTOFF_V) {
    digitalWrite(PIN_DRV_NSLEEP, HIGH);
    Serial.printf("[DRV] Enabled. nFAULT=%d (1=OK, 0=FAULT)\n", digitalRead(PIN_DRV_NFAULT));
    setLed(0, 220, 80);
  } else {
    Serial.println("[PWR] USB-only or low battery (<6.1V) — motors stay disabled.");
    setLed(255, 160, 0);
    drawSmileMatrix(1);
  }

  Serial.println("Press BOOT (GPIO0) to run M1-M4 + PCA9685 S1-S4 sweep (wheels OFF ground!).");
}

void runMotorSweep() {
  if (readBatteryVolts() < VBAT_CUTOFF_V) {
    Serial.println("[MOT] Blocked: battery < 6.1V.");
    drawSmileMatrix(2);
    return;
  }
  Serial.println("[MOT] Sweeping M1-M4 forward/reverse + PCA9685 servos...");
  digitalWrite(PIN_DRV_NSLEEP, HIGH);
  setLed(255, 0, 80);

  if (pca9685Ok) {
    for (uint8_t ch = 0; ch < 4; ch++) setPCA9685ServoDeg(ch, 45);
    delay(250);
    for (uint8_t ch = 0; ch < 4; ch++) setPCA9685ServoDeg(ch, 135);
    delay(250);
    for (uint8_t ch = 0; ch < 4; ch++) setPCA9685ServoDeg(ch, 90);
  }

  const int pairs[4][2] = {
    {PIN_M1_IN1, PIN_M1_IN2},
    {PIN_M2_IN1, PIN_M2_IN2},
    {PIN_M3_IN1, PIN_M3_IN2},
    {PIN_M4_IN1, PIN_M4_IN2},
  };
  for (int m = 0; m < 4; m++) {
    Serial.printf("  M%d FWD...\n", m + 1);
    setMotorPins(pairs[m][0], pairs[m][1], 140);
    delay(350);
    Serial.printf("  M%d REV...\n", m + 1);
    setMotorPins(pairs[m][0], pairs[m][1], -140);
    delay(350);
    setMotorPins(pairs[m][0], pairs[m][1], 0);
    if (digitalRead(PIN_DRV_NFAULT) == LOW) {
      Serial.println("  [FAULT] DRV8833 nFAULT asserted! Stopping all motors.");
      stopAllMotors();
      digitalWrite(PIN_DRV_NSLEEP, LOW);
      setLed(255, 0, 0);
      drawSmileMatrix(2);
      return;
    }
  }
  Serial.println("[MOT] Sweep done.");
  setLed(0, 220, 80);
  drawSmileMatrix(0);
}

void loop() {
  static uint32_t lastPrint = 0;
  static uint8_t expPhase = 0;

  if (digitalRead(PIN_BOOT_BTN) == LOW) {
    delay(40);
    if (digitalRead(PIN_BOOT_BTN) == LOW) {
      runMotorSweep();
      while (digitalRead(PIN_BOOT_BTN) == LOW) delay(10);
    }
  }

  if (millis() - lastPrint >= 1000) {
    lastPrint = millis();
    float vbat = readBatteryVolts();
    float cm = readUltrasonicCm();
    int16_t az = 0;
    bool imuOk = readMpu6050AccelZ(az);

    uint8_t p1 = 0;
    bool p1Ok = false;
    if (pca9555Ok) {
      i2cWriteReg(ADDR_PCA9555, 0x02, (uint8_t)(1u << (expPhase++ & 7)));
      p1Ok = readPCA9555Port1(p1);
    }

    Serial.printf("[TEL] VBAT=%.2fV | nFAULT=%d | ENC=(%ld,%ld) | US=%.1fcm | IMU_AZ=%s | P1=0x%02X\n",
                  vbat, digitalRead(PIN_DRV_NFAULT), encLeft, encRight, cm,
                  imuOk ? String(az).c_str() : "N/A", p1Ok ? p1 : 0);

    if (vbat > 1.0f && vbat < VBAT_LOW_WARN_V) {
      if (vbat < VBAT_CUTOFF_V) {
        stopAllMotors();
        digitalWrite(PIN_DRV_NSLEEP, LOW);
        setLed(255, 0, 0);
        drawSmileMatrix(2);
      } else {
        setLed(255, 120, 0);
        drawSmileMatrix(1);
      }
    }
  }
}
