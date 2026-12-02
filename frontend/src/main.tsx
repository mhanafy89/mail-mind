import React from "react";
import { createRoot } from "react-dom/client";
import { invoke } from "@tauri-apps/api/core";
import { open } from "@tauri-apps/plugin-dialog";
import "./style.css";

function App() {
  const [service, setService] = React.useState("Starting local service…");
  const [pstPath, setPstPath] = React.useState<string | null>(null);
  const [pickerError, setPickerError] = React.useState<string | null>(null);
  const [choosing, setChoosing] = React.useState(false);

  async function choosePst() {
    setPickerError(null);
    setChoosing(true);
    try {
      const selected = await open({
        multiple: false,
        directory: false,
        filters: [{ name: "Outlook PST archive", extensions: ["pst"] }],
      });
      if (typeof selected === "string") {
        if (selected.toLowerCase().endsWith(".pst")) setPstPath(selected);
        else setPickerError("Choose a file with the .pst extension.");
      }
    } catch {
      setPickerError("Could not open the file picker. Please try again.");
    } finally {
      setChoosing(false);
    }
  }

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
  return <main>
    <div className="badge">MAILMIND · LOCAL ARCHIVE</div>
    <h1>MailMind</h1>
    <p className="lead">Start by choosing the Outlook archive you want to work with.</p>
    <section className="archive-card">
      <div className="section-label">GET STARTED</div>
      <h2>Choose a PST file</h2>
      <p>Select a PST archive on this device. Choosing a file only sets its path; MailMind will not modify or import it yet.</p>
      <button className="choose-button" onClick={() => void choosePst()} disabled={choosing}>
        {choosing ? "Opening file picker…" : pstPath ? "Choose a different PST" : "Choose PST file"}
      </button>
      {pickerError && <p className="error" role="alert">{pickerError}</p>}
      {pstPath && <div className="selected-file">
        <span className="file-label">Selected archive path</span>
        <code>{pstPath}</code>
      </div>}
      <div className="local-status"><i /> {service}</div>
    </section>
    <footer>Your archive stays on this device. Attachments are never opened by this step.</footer>
  </main>;
}
createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
