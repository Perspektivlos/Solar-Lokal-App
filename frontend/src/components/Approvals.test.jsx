import { act } from "react";
import { createRoot } from "react-dom/client";
import { api } from "../lib/api";
import Approvals from "./Approvals";

jest.mock("../lib/api",()=>({api:{get:jest.fn(),post:jest.fn(),delete:jest.fn()}}));

test("Einzelprüfung übernimmt nur die Serverwerte und verwirft ohne Versand",async()=>{
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  const host = document.createElement("div");
  const root = createRoot(host);
  const item = {device:"ahoy",profile:"Normalbetrieb",old:600,target:300,blocked:[]};
  api.get.mockResolvedValue({data:{devices:[{device:"ahoy",ready:true,enabled:true,profiles:[item]}],instances:[288,289]}});
  api.post.mockResolvedValue({data:{token:"sample",item:{...item,target:0}}});
  api.delete.mockResolvedValue({data:{}});
  const click = label => act(async()=>[...host.querySelectorAll("button")].find(b=>b.textContent===label).click());
  try {
    await act(async()=>root.render(<Approvals/>));
    await click("Vorschlag prüfen");
    expect(api.post.mock.calls[0][1]).toEqual({device:"ahoy",profile:"Normalbetrieb"});
    expect(host.querySelector("[role=group]").textContent).toContain("600 W → 0 W");
    await click("Verwerfen");
    expect(api.delete.mock.calls[0][0]).toBe("/assist/pending/sample");
    expect(api.post).toHaveBeenCalledTimes(1);
    expect(host.querySelector("[role=group]")).toBeNull();
  } finally {
    act(()=>root.unmount());
    delete globalThis.IS_REACT_ACT_ENVIRONMENT;
  }
});
