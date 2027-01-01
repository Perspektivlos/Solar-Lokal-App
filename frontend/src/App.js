import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { MotionProvider } from "./lib/motion";
import Layout from "./components/Layout";
import WallDisplay from "./pages/WallDisplay";
import Dashboard from "./pages/Dashboard";
import History from "./pages/History";
import Control from "./pages/Control";
import Devices from "./pages/Devices";
import Diagnose from "./pages/Diagnose";
import Integrations from "./pages/Integrations";
import KpiPreview from "./pages/preview/KpiPreview";
import ScadavisPreview from "./pages/preview/ScadavisPreview";
import Docs from "./pages/Docs";
import Report from "./pages/Report";
import SmartShuntPreview from "./pages/preview/SmartShuntPreview";
import SmartShuntPhase2 from "./pages/preview/SmartShuntPhase2";
import VerlaufDruck from "./pages/VerlaufDruck";
import PreviewIndex from "./pages/preview/PreviewIndex";

// Frühere Vorschau-Adresse: auf /verlauf weiterleiten, ?tag/?vergleich bleiben erhalten.
function ToHistory() {
  const { search } = useLocation();
  return <Navigate to={`/verlauf${search}`} replace />;
}

function App() {
  return (
    <MotionProvider>
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="verlauf" element={<History />} />
            <Route path="verlauf-preview" element={<Navigate to="/verlauf" replace />} />
            <Route path="verlauf-tageswahl" element={<ToHistory />} />
            <Route path="steuerung" element={<Control />} />
            <Route path="geraete" element={<Devices />} />
            <Route path="diagnose" element={<Diagnose />} />
            <Route path="integrationen" element={<Integrations />} />
            <Route path="doku" element={<Docs />} />
            <Route path="vorschau" element={<PreviewIndex />} />
          </Route>
          <Route path="/wanddisplay" element={<WallDisplay />} />
          <Route path="/kpi-preview" element={<KpiPreview />} />
          <Route path="/scadavis-preview" element={<ScadavisPreview />} />
          <Route path="/report-preview" element={<Report />} />
          <Route path="/bericht" element={<Report />} />
          <Route path="/smartshunt-preview" element={<SmartShuntPreview />} />
          <Route path="/smartshunt-phase2/*" element={<SmartShuntPhase2 />} />
          <Route path="/verlauf-druck" element={<VerlaufDruck />} />
        </Routes>
      </BrowserRouter>
      <Toaster position="top-right" richColors theme="dark" />
    </div>
    </MotionProvider>
  );
}

export default App;
