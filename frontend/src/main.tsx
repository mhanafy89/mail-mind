import React from "react";
import { createRoot } from "react-dom/client";
import { invoke } from "@tauri-apps/api/core";
import "./style.css";

function App() {
  const [service, setService] = React.useState("Starting local service…");
  React.useEffect(() => {
    let alive = true;
    void invoke<string>("local_api_token").then(async token => {
      for (let attempt = 0; attempt < 30 && alive; attempt++) {
        try {
          const response = await fetch("http://127.0.0.1:8765/health", { headers: { Authorization: `Bearer ${token}` } });
          if (response.ok) { if (alive) setService("Local service connected"); return; }
        } catch { /* service may still be starting */ }
        await new Promise(resolve => setTimeout(resolve, 250));
      }
      if (alive) setService("Local service unavailable");
    }).catch(() => setService("Desktop bridge unavailable"));
    return () => { alive = false; };
  }, []);
  return <main><div className="badge">PHASE 1 FOUNDATION</div><h1>MailMind</h1><p className="lead">A private workspace for your email archive.</p><section><h2>Foundation is ready</h2><p>The desktop shell is connected to the local service. PST support is still a proof of concept and uses synthetic data only.</p><span className="status"><i /> {service}</span></section><footer>All mail processing is designed to stay on this device.</footer></main>;
}
createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
