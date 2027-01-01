import { passes, passURL } from "./Handbook";
import { act } from "react";
import { createRoot } from "react-dom/client";
jest.mock("react-router-dom",()=>({
  useLocation:()=>({hash:"#pass-mppt2"}),
  Link:({to,children})=><a href={to}>{children}</a>
}),{virtual:true});
import Handbook from "./Handbook";

jest.mock("../lib/api",()=>({api:{get:async()=>({data:{
  instances:[288,289],devices:[{device:"trucki",enabled:false,report:{at:"2026-01-01",target:0,feedback:0,after:0}}]
}})}}));

test("QR-Ziele übernehmen weder Anmeldedaten noch Suchparameter",()=>{
  expect(new Set(passes.map(([id])=>id)).size).toBe(9);
  for (const [id] of passes) {
    expect(passURL("https://user:pass@solar.local:8000/test?token=abc#xyz",id))
      .toBe("https://solar.local:8000/doku#pass-"+id);
  }
});

test("Gerätepässe sind erreichbar und trennen Null von unbekannt",async()=>{
  globalThis.IS_REACT_ACT_ENVIRONMENT=true;
  const host=document.createElement("div");
  document.body.appendChild(host);
  const root=createRoot(host);
  try {
    await act(async()=>root.render(<Handbook/>));
    expect(document.activeElement.id).toBe("pass-mppt2");
    expect(host.querySelector("#pass-mppt1").textContent).toContain("288");
    expect(host.querySelector("#pass-mppt2").textContent).toContain("289");
    expect(host.querySelector("#pass-trucki").textContent).toContain("Rücklesung 0 W");
    expect(host.querySelectorAll("article svg")).toHaveLength(9);
  } finally {
    act(()=>root.unmount());
    host.remove();
    delete globalThis.IS_REACT_ACT_ENVIRONMENT;
  }
});
