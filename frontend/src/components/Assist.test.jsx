import { act } from "react";
import { createRoot } from "react-dom/client";
import { LocalAI, RulePanel, SystemCheck } from "./Assist";
import { api } from "../lib/api";

jest.mock("../lib/api", () => ({api:{get:jest.fn(),put:jest.fn(),post:jest.fn()}}));
let host, root;
beforeEach(() => {
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => root.unmount());
  delete globalThis.IS_REACT_ACT_ENVIRONMENT;
  jest.resetAllMocks();
});

test("Aus bleibt nach verspäteter Prüfung und erneutem Öffnen erhalten",async () => {
  let data = {enabled:true,revision:"a",host:"192.168.1.1",model:"local",port:11434};
  let finish;
  api.get.mockImplementation(async () => ({data}));
  api.post.mockImplementation(() => new Promise(resolve => {finish=resolve;}));
  api.put.mockImplementation(async (_,next) => {
    data={...next,revision:"b"};
    return {data};
  });
  await act(async () => root.render(<LocalAI/>));
  await act(async () => host.querySelector("button").click());
  await act(async () => finish({data:{available:true}}));
  expect(host.querySelector("[role=status]").textContent).toBe("Aus");
  await act(async () => root.render(<LocalAI key="new"/>));
  expect(api.post).toHaveBeenCalledTimes(1);
  expect(host.querySelector("[role=switch]").getAttribute("aria-checked")).toBe("false");
});

test("KI-Ausfall lässt Sperren und Messlücken stehen",async () => {
  api.get.mockImplementation(async path => ({data:path.endsWith("rule") ?
    {blocked:["SmartShunt fehlt"],notes:["Hoymiles fehlt"]} : {enabled:true}}));
  api.post.mockRejectedValue(new Error("offline"));
  await act(async () => root.render(<RulePanel/>));
  await act(async () => host.querySelectorAll("button")[1].click());
  expect(host.textContent).toMatch(/SmartShunt fehlt.*Hoymiles fehlt.*KI nicht erreichbar/);
});

test("Broker und Geräte zusammenfassen, unbekannte Sicherung kennzeichnen",async () => {
  api.get.mockResolvedValue({data:{database:true}});
  await act(async () => root.render(<SystemCheck alarms={[{code:"mqtt-down"},{code:"unreachable",device:"sun"}]}/>));
  expect(host.textContent).toMatch(/Sicherung · Unbekannt.*MQTT ausgefallen.*sun/);
});
