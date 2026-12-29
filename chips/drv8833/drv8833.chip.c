// FabZero Virtual Chip: TI DRV8833PWP Dual H-Bridge Motor Driver
// License: AGPL-3.0-only | ABI: velxio-chips / Wokwi C99 -> WASM
// Models nSLEEP, AIN1/AIN2 & BIN1/BIN2 truth table (coast/forward/reverse/brake),
// Rsense current chopping (I_trip = 0.2V / R_sense), and nFAULT over-current latch.

#include "../common/fabzero_chip_abi.h"

typedef enum {
  DRV_COAST = 0,
  DRV_FORWARD = 1,
  DRV_REVERSE = 2,
  DRV_BRAKE = 3
} drv8833_mode_t;

typedef struct {
  bool           n_sleep;
  bool           n_fault;
  float          vm_v;
  float          r_sense_ohm;
  float          load_current_a[2];
  float          stall_threshold_a;
  bool           in1[2];
  bool           in2[2];
  drv8833_mode_t mode[2];
  float          motor_v[2];  // signed output voltage (+forward, -reverse, 0 coast/brake)
} drv8833_state_t;

static drv8833_mode_t _eval_mode(bool in1, bool in2) {
  if (!in1 && !in2) return DRV_COAST;
  if (in1 && !in2)  return DRV_FORWARD;
  if (!in1 && in2)  return DRV_REVERSE;
  return DRV_BRAKE;
}

static void _drv8833_update(drv8833_state_t *s) {
  if (!s->n_sleep) {
    // Low-power sleep resets latched faults and Hi-Z's both bridges (datasheet 8.3.2).
    s->n_fault = true;
    for (int ch = 0; ch < 2; ch++) {
      s->mode[ch] = DRV_COAST;
      s->motor_v[ch] = 0.0f;
    }
    return;
  }
  bool ocp = false;
  for (int ch = 0; ch < 2; ch++) {
    s->mode[ch] = _eval_mode(s->in1[ch], s->in2[ch]);
    if (s->mode[ch] == DRV_FORWARD) s->motor_v[ch] = s->vm_v;
    else if (s->mode[ch] == DRV_REVERSE) s->motor_v[ch] = -s->vm_v;
    else s->motor_v[ch] = 0.0f;
    if (s->mode[ch] != DRV_COAST && s->load_current_a[ch] > s->stall_threshold_a) {
      ocp = true;
    }
  }
  if (ocp) {
    s->n_fault = false;
    s->motor_v[0] = 0.0f;
    s->motor_v[1] = 0.0f;
  }
}

FZ_EXPORT(drv8833_init) void drv8833_init(drv8833_state_t *s, float vm_v, float r_sense_ohm) {
  fz_zero(s, sizeof(*s));
  s->vm_v = vm_v > 0.0f ? vm_v : 7.4f;
  s->r_sense_ohm = r_sense_ohm > 0.0f ? r_sense_ohm : 0.1f;  // I_chop = 0.2V / 0.1 = 2.0A
  s->stall_threshold_a = 3.5f;  // OCP shutdown threshold
  s->n_sleep = true;
  s->n_fault = true;
  _drv8833_update(s);
}

FZ_EXPORT(drv8833_set_inputs) void drv8833_set_inputs(drv8833_state_t *s, bool n_sleep, bool ain1, bool ain2, bool bin1, bool bin2) {
  s->n_sleep = n_sleep;
  s->in1[0] = ain1; s->in2[0] = ain2;
  s->in1[1] = bin1; s->in2[1] = bin2;
  _drv8833_update(s);
}

FZ_EXPORT(drv8833_set_load_current) void drv8833_set_load_current(drv8833_state_t *s, uint8_t ch, float current_a) {
  if (ch >= 2) return;
  s->load_current_a[ch] = current_a < 0.0f ? -current_a : current_a;
  _drv8833_update(s);
}

FZ_EXPORT(drv8833_get_chop_limit_a) float drv8833_get_chop_limit_a(const drv8833_state_t *s) {
  return 0.200f / s->r_sense_ohm;
}
