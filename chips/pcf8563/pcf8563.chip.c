// FabZero Virtual Chip: NXP PCF8563T Real-Time Clock / Calendar (I2C 0x51)
// License: AGPL-3.0-only | ABI: velxio-chips / Wokwi C99 -> WASM
// Full BCD timekeeping (0x02..0x08), leap-year rollover, STOP bit, and alarm flag (AF).

#include "../common/fabzero_chip_abi.h"

#define PCF8563_REG_CTRL1    0x00
#define PCF8563_REG_CTRL2    0x01
#define PCF8563_REG_SECONDS  0x02
#define PCF8563_REG_MINUTES  0x03
#define PCF8563_REG_HOURS    0x04
#define PCF8563_REG_DAYS     0x05
#define PCF8563_REG_WEEKDAYS 0x06
#define PCF8563_REG_MONTHS   0x07
#define PCF8563_REG_YEARS    0x08
#define PCF8563_REG_ALM_MIN  0x09
#define PCF8563_REG_ALM_HR   0x0A
#define PCF8563_REG_ALM_DAY  0x0B
#define PCF8563_REG_ALM_WDAY 0x0C

typedef struct {
  uint8_t  address;
  uint8_t  regs[16];
  uint8_t  reg_ptr;
  bool     expecting_reg;
  uint32_t sub_ms;
  bool     int_n;
} pcf8563_state_t;

static bool _is_leap(uint16_t year) {
  return ((year % 4u == 0u) && (year % 100u != 0u)) || (year % 400u == 0u);
}

static uint8_t _days_in_month(uint8_t month, uint16_t year) {
  static const uint8_t dim[13] = {0,31,28,31,30,31,30,31,31,30,31,30,31};
  if (month < 1 || month > 12) return 30;
  if (month == 2 && _is_leap(year)) return 29;
  return dim[month];
}

FZ_EXPORT(pcf8563_set_datetime) void pcf8563_set_datetime(
  pcf8563_state_t *s, uint16_t year, uint8_t month, uint8_t day,
  uint8_t weekday, uint8_t hour, uint8_t minute, uint8_t second
) {
  uint8_t cent = (year < 2000u) ? 0x80u : 0x00u;
  s->regs[PCF8563_REG_SECONDS]  = (uint8_t)(fz_to_bcd(second % 60u) & 0x7Fu); // clears VL
  s->regs[PCF8563_REG_MINUTES]  = (uint8_t)(fz_to_bcd(minute % 60u) & 0x7Fu);
  s->regs[PCF8563_REG_HOURS]    = (uint8_t)(fz_to_bcd(hour % 24u) & 0x3Fu);
  s->regs[PCF8563_REG_DAYS]     = (uint8_t)(fz_to_bcd(day ? day : 1u) & 0x3Fu);
  s->regs[PCF8563_REG_WEEKDAYS] = (uint8_t)(weekday % 7u);
  s->regs[PCF8563_REG_MONTHS]   = (uint8_t)(cent | (fz_to_bcd((month >= 1 && month <= 12) ? month : 1u) & 0x1Fu));
  s->regs[PCF8563_REG_YEARS]    = fz_to_bcd((uint8_t)(year % 100u));
}

FZ_EXPORT(pcf8563_init) void pcf8563_init(pcf8563_state_t *s, uint8_t i2c_addr) {
  fz_zero(s, sizeof(*s));
  s->address = (uint8_t)(i2c_addr & 0x7Fu);
  s->expecting_reg = true;
  s->int_n = true;
  // Disable all alarm fields by default (AE = bit 7 = 1)
  s->regs[PCF8563_REG_ALM_MIN]  = 0x80u;
  s->regs[PCF8563_REG_ALM_HR]   = 0x80u;
  s->regs[PCF8563_REG_ALM_DAY]  = 0x80u;
  s->regs[PCF8563_REG_ALM_WDAY] = 0x80u;
  pcf8563_set_datetime(s, 2026, 12, 30, 3, 0, 0, 0);
}

static void _pcf8563_check_alarm(pcf8563_state_t *s) {
  bool any_en = false, match = true;
  uint8_t pairs[4][2] = {
    {PCF8563_REG_ALM_MIN,  PCF8563_REG_MINUTES},
    {PCF8563_REG_ALM_HR,   PCF8563_REG_HOURS},
    {PCF8563_REG_ALM_DAY,  PCF8563_REG_DAYS},
    {PCF8563_REG_ALM_WDAY, PCF8563_REG_WEEKDAYS}
  };
  for (int i = 0; i < 4; i++) {
    uint8_t a = s->regs[pairs[i][0]];
    if (!(a & 0x80u)) {
      any_en = true;
      if ((a & 0x7Fu) != (s->regs[pairs[i][1]] & 0x7Fu)) match = false;
    }
  }
  if (any_en && match) {
    s->regs[PCF8563_REG_CTRL2] |= 0x08u;  // AF flag
    if (s->regs[PCF8563_REG_CTRL2] & 0x02u) s->int_n = false; // AIE
  }
}

FZ_EXPORT(pcf8563_tick_ms) void pcf8563_tick_ms(pcf8563_state_t *s, uint32_t dt_ms) {
  if (s->regs[PCF8563_REG_CTRL1] & 0x20u) return;  // STOP bit set
  s->sub_ms += dt_ms;
  while (s->sub_ms >= 1000u) {
    s->sub_ms -= 1000u;
    uint8_t vl   = (uint8_t)(s->regs[PCF8563_REG_SECONDS] & 0x80u);
    uint8_t sec  = fz_from_bcd((uint8_t)(s->regs[PCF8563_REG_SECONDS] & 0x7Fu));
    uint8_t min  = fz_from_bcd((uint8_t)(s->regs[PCF8563_REG_MINUTES] & 0x7Fu));
    uint8_t hr   = fz_from_bcd((uint8_t)(s->regs[PCF8563_REG_HOURS] & 0x3Fu));
    uint8_t day  = fz_from_bcd((uint8_t)(s->regs[PCF8563_REG_DAYS] & 0x3Fu));
    uint8_t wday = (uint8_t)(s->regs[PCF8563_REG_WEEKDAYS] & 0x07u);
    uint8_t cent = (uint8_t)(s->regs[PCF8563_REG_MONTHS] & 0x80u);
    uint8_t mon  = fz_from_bcd((uint8_t)(s->regs[PCF8563_REG_MONTHS] & 0x1Fu));
    uint8_t yr2  = fz_from_bcd(s->regs[PCF8563_REG_YEARS]);
    uint16_t year = (uint16_t)((cent ? 1900u : 2000u) + yr2);

    if (++sec >= 60u) {
      sec = 0;
      if (++min >= 60u) {
        min = 0;
        if (++hr >= 24u) {
          hr = 0;
          wday = (uint8_t)((wday + 1u) % 7u);
          if (++day > _days_in_month(mon, year)) {
            day = 1;
            if (++mon > 12u) {
              mon = 1;
              year++;
              if (year >= 2000u) cent = 0x00u;
            }
          }
        }
      }
    }
    s->regs[PCF8563_REG_SECONDS]  = (uint8_t)(vl | fz_to_bcd(sec));
    s->regs[PCF8563_REG_MINUTES]  = fz_to_bcd(min);
    s->regs[PCF8563_REG_HOURS]    = fz_to_bcd(hr);
    s->regs[PCF8563_REG_DAYS]     = fz_to_bcd(day);
    s->regs[PCF8563_REG_WEEKDAYS] = wday;
    s->regs[PCF8563_REG_MONTHS]   = (uint8_t)(cent | fz_to_bcd(mon));
    s->regs[PCF8563_REG_YEARS]    = fz_to_bcd((uint8_t)(year % 100u));
    if (sec == 0) _pcf8563_check_alarm(s);
  }
}

FZ_EXPORT(pcf8563_i2c_start) void pcf8563_i2c_start(pcf8563_state_t *s) {
  s->expecting_reg = true;
}

FZ_EXPORT(pcf8563_i2c_write) bool pcf8563_i2c_write(pcf8563_state_t *s, uint8_t byte) {
  if (s->expecting_reg) {
    s->reg_ptr = (uint8_t)(byte & 0x0Fu);
    s->expecting_reg = false;
    return true;
  }
  s->regs[s->reg_ptr] = byte;
  if (s->reg_ptr == PCF8563_REG_CTRL2 && !(byte & 0x08u)) {
    s->int_n = true;  // clearing AF releases nINT
  }
  s->reg_ptr = (uint8_t)((s->reg_ptr + 1u) & 0x0Fu);
  return true;
}

FZ_EXPORT(pcf8563_i2c_read) uint8_t pcf8563_i2c_read(pcf8563_state_t *s) {
  uint8_t val = s->regs[s->reg_ptr];
  s->reg_ptr = (uint8_t)((s->reg_ptr + 1u) & 0x0Fu);
  return val;
}

fz_i2c_chip_t pcf8563_as_chip(pcf8563_state_t *s) {
  fz_i2c_chip_t c = {
    "PCF8563T", s->address, s,
    (void (*)(void *))pcf8563_i2c_start,
    (bool (*)(void *, uint8_t))pcf8563_i2c_write,
    (uint8_t (*)(void *))pcf8563_i2c_read,
    (void (*)(void *, uint32_t))pcf8563_tick_ms
  };
  return c;
}
