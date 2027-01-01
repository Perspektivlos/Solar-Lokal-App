import { act } from "react";
import { createRoot } from "react-dom/client";
import FlowDetails from "./FlowDetails";

test("Messalter stammt vom Leistungswert, fehlende Werte bleiben erkennbar", () => {
  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  const previous = globalThis.IS_REACT_ACT_ENVIRONMENT;
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  // jsdom does not implement modal dialogs.
  const proto = HTMLDialogElement.prototype;
  const { showModal, close } = proto;
  proto.showModal = function () { this.setAttribute("open", ""); };
  proto.close = function () { this.removeAttribute("open"); };
  try {
    const render = watts => act(() => root.render(
      <FlowDetails id="sun2000" timestamp="2026-12-31T12:00:15Z"
        detail={{ title: "SUN", rows: [] }} onClose={() => {}}
        readings={{ sun2000: [{ online: true, _via_mqtt: true,
          _ts: "2026-12-31T12:00:14Z", power_ts: "2026-12-31T12:00:00Z" }, watts] }} />
    ));
    render(0);
    expect(host.textContent).toContain("Messwert vorhanden");
    expect(host.textContent).toContain("15 s");
    render(null);
    expect(host.textContent).toContain("Messwert fehlt");
    expect(host.textContent).toContain("ACDISPLAY");
  } finally {
    act(() => root.unmount());
    host.remove();
    globalThis.IS_REACT_ACT_ENVIRONMENT = previous;
    if (showModal) proto.showModal = showModal;
    else delete proto.showModal;
    if (close) proto.close = close;
    else delete proto.close;
  }
});
