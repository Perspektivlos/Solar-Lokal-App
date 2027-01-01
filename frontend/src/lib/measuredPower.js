// Device readings only. A total, setpoint or offline sample cannot replace a measurement.
export function measuredPower(device, value = device?.total_power) {
  if (device?.online !== true || device.stale || device.status === "stale") return null;
  if (typeof value !== "number" && (typeof value !== "string" || !value.trim())) return null;
  return Number.isFinite(Number(value)) ? Number(value) : null;
}
