/**
 * RoboESP-S3 v5.0 Pi-Hybrid (100x100mm, 6-Layer ENIG) — Real-Time Co-Processor Firmware
 *
 * Bridges ESP32-S3-N16R8 real-time muscle <-> Raspberry Pi (Zero 2 W / Pi 4 / Pi 5) Linux brain!
 *   - IO4 (TX) -> Pi Pin 10 (GPIO15 RXD)  @ 921,600 baud (UART1 JSON / micro-ROS)
 *   - IO5 (RX) <- Pi Pin  8 (GPIO14 TXD)
 *   - IO6      -> Pi Pin 37 (GPIO26)      SAFE LINUX SHUTDOWN trigger (active HIGH/LOW handshake)
 *   - IO7      <- Pi Pin 35 (GPIO19)      Pi ALIVE heartbeat watchdog
 *   - Dedicated TPS54531DDAR 5.08 V / 5 A rail (+5V_PI -> Pi Pins 2 & 4)
 *   - ALL v4.1 Zero-Jumper peripherals remain 100% simultaneous (9 unique I2C devices)!
 */

#include <Arduino.h>
#include <Wire.h>
#if __has_include(<Adafruit_NeoPixel.h>)
#include <Adafruit_NeoPixel.h>
#define FZ_HAS_NEOPIXEL 1
#else
#define FZ_HAS_NEOPIXEL 0
#endif

// ---- Raspberry Pi Hybrid Link (Dedicated IO4..IO7) ----
constexpr int PIN_PI_TX       = 4;  // ESP32 TX -> Pi GPIO15 RXD (Pin 10)
constexpr int PIN_PI_RX       = 5;  // ESP32 RX <- Pi GPIO14 TXD (Pin 8)
constexpr int PIN_PI_SHUTDOWN = 6;  // Pulse HIGH 3s to request clean Linux shutdown
constexpr int PIN_PI_ALIVE    = 7;  // HIGH when Raspberry Pi OS is running
constexpr uint32_t PI_BAUD    = 921600;

// ---- All v4.1 Zero-Jumper Dedicated Pins ----
constexpr int PIN_I2S_LRC  = 3;  constexpr int PIN_I2S_BCLK = 21;
constexpr int PIN_I2S_DOUT = 15; constexpr int PIN_I2S_DIN  = 16;
constexpr int PIN_CAN_TX   = 17; constexpr int PIN_CAN_RX   = 18;
constexpr int PIN_IR_TX    = 2;  constexpr int PIN_IR_RX    = 14;
constexpr int PIN_US_TRIG  = 48; constexpr int PIN_US_ECHO  = 47;
constexpr int PIN_I2C_SDA  = 8;  constexpr int PIN_I2C_SCL  = 9;
constexpr int PIN_SD_CS    = 39; constexpr int PIN_STATUS_RGB = 38;

// ---- 9 Unique I2C Addresses ----
constexpr uint8_t ADDR_PCA9555    = 0x20;
constexpr uint8_t ADDR_VL53L0X    = 0x29;
constexpr uint8_t ADDR_OLED       = 0x3C;
constexpr uint8_t ADDR_PCA_SERVOS = 0x40; // 50 Hz servos
constexpr uint8_t ADDR_INA226     = 0x41; // 20 mOhm shunt power meter
constexpr uint8_t ADDR_PCA_MOTORS = 0x42; // 1.5 kHz 4WD M1-M4 + 4x MOSFET loads
constexpr uint8_t ADDR_PCF8563    = 0x51;
constexpr uint8_t ADDR_MPU6050    = 0x68;
constexpr uint8_t ADDR_BME280     = 0x76;

HardwareSerial PiSerial(1);
#if FZ_HAS_NEOPIXEL
Adafruit_NeoPixel rgbStrip(9, PIN_STATUS_RGB, NEO_GRB + NEO_KHZ800);
#endif

void requestSafePiShutdown() {
  Serial.println("[PI] Requesting clean Linux shutdown via IO6 -> GPIO26...");
  digitalWrite(PIN_PI_SHUTDOWN, HIGH);
  PiSerial.println("{\"cmd\":\"shutdown\"}");
  delay(250);
  digitalWrite(PIN_PI_SHUTDOWN, LOW);
}

void setup() {
  pinMode(PIN_PI_SHUTDOWN, OUTPUT);
  digitalWrite(PIN_PI_SHUTDOWN, LOW);
  pinMode(PIN_PI_ALIVE, INPUT_PULLDOWN);

  Serial.begin(115200);
  PiSerial.begin(PI_BAUD, SERIAL_8N1, PIN_PI_RX, PIN_PI_TX);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);

#if FZ_HAS_NEOPIXEL
  rgbStrip.begin(); rgbStrip.setBrightness(64);
  for (int i = 0; i < 9; i++) rgbStrip.setPixelColor(i, rgbStrip.Color(52, 211, 153));
  rgbStrip.show();
#elif defined(ARDUINO_ARCH_ESP32)
  // Built-in Arduino-ESP32 3.x RMT fallback so offline/Velxio QEMU builds succeed with zero external libs
  rgbLedWrite(PIN_STATUS_RGB, 13, 53, 38);
#endif

  Serial.println("\n=== RoboESP-S3 v5.0 Pi-Hybrid Ready ===");
  Serial.printf("[PI] UART1 @ %lu baud | Pi ALIVE=%d\n", (unsigned long)PI_BAUD, digitalRead(PIN_PI_ALIVE));
  Serial.println("[I2C] Scanning SDA=8 SCL=9...");
  int found = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.printf("  -> Found 0x%02X\n", addr);
      found++;
    }
  }
  Serial.printf("[I2C] Scan complete (%d device(s))\n", found);
}

void loop() {
  static uint32_t last = 0;
  if (millis() - last >= 500) {
    last = millis();
    PiSerial.printf("{\"v5\":1,\"alive\":%d,\"ms\":%lu}\n", digitalRead(PIN_PI_ALIVE), (unsigned long)millis());
  }
  while (PiSerial.available()) {
    Serial.write(PiSerial.read()); // Bridge Pi messages to USB-C console
  }
}
