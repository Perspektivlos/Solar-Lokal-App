import { measuredPower } from "./measuredPower";

test.each([
  [{ online: true, total_power: 320 }, 320],
  [{ online: true, total_power: 0 }, 0],
  [{ online: true, total_power: -120 }, -120],
  [{ online: true, total_power: null }, null],
  [{ online: true, total_power: "" }, null],
  [{ online: false, total_power: 320 }, null],
  [{ online: true, stale: true, total_power: 320 }, null],
  [{ online: true, ac_setpoint_w: 320 }, null],
])("measuredPower(%j)", (device, expected) => {
  expect(measuredPower(device)).toBe(expected);
});
