import React from "react";
import { createRoot } from "react-dom/client";
import { invoke } from "@tauri-apps/api/core";
import { open } from "@tauri-apps/plugin-dialog";
import "./style.css";

function App() {
  const [service, setService] = React.useState("Starting local service…");
  const [apiToken, setApiToken] = React.useState<string | null>(null);
  const [pstPath, setPstPath] = React.useState<string | null>(null);
  const [pickerError, setPickerError] = React.useState<string | null>(null);
  const [choosing, setChoosing] = React.useState(false);
  const [inspecting, setInspecting] = React.useState(false);
  const [inspectionError, setInspectionError] = React.useState<string | null>(null);
  const [inspection, setInspection] = React.useState<{ format: string; size_bytes: number; folder_count: number; message_count: number } | null>(null);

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
        if (selected.toLowerCase().endsWith(".pst")) {
          setPstPath(selected);
          setInspection(null);
          setInspectionError(null);
        }
        else setPickerError("Choose a file with the .pst extension.");
      }
    } catch {
      setPickerError("Could not open the file picker. Please try again.");
    } finally {
      setChoosing(false);
    }
  }

  async function inspectPst() {
    if (!pstPath || !apiToken) return;
    setInspecting(true);
    setInspection(null);
    setInspectionError(null);
    try {
      const response = await fetch("http://127.0.0.1:8765/v1/archives/inspect", {
        method: "POST",
        headers: { Authorization: `Bearer ${apiToken}`, "Content-Type": "application/json" },
        body: JSON.stringify({ path: pstPath }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Archive inspection failed.");
      setInspection(body.inspection);
    } catch (error) {
      setInspectionError(error instanceof Error ? error.message : "Could not inspect this archive.");
    } finally {
      setInspecting(false);
    }
  }

  React.useEffect(() => {
    let alive = true;
    void invoke<string>("local_api_token").then(async token => {
      if (alive) setApiToken(token);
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
      {pstPath && <>
        <button className="inspect-button" onClick={() => void inspectPst()} disabled={inspecting || !apiToken || service !== "Local service connected"}>
          {inspecting ? "Inspecting archive…" : "Inspect archive"}
        </button>
        <p className="inspection-note">Read-only check. This reports the PST format and item counts; it does not import messages or open attachments.</p>
      </>}
      {inspectionError && <p className="error" role="alert">{inspectionError}</p>}
      {inspection && <div className="inspection-result" role="status">
        <strong>Archive inspection complete</strong>
        <span>{inspection.format} · {(inspection.size_bytes / (1024 * 1024)).toFixed(1)} MB</span>
        <span>{inspection.folder_count} folders · {inspection.message_count} messages</span>
      </div>}
      <div className="local-status"><i /> {service}</div>
    </section>
    <footer>Your archive stays on this device. Inspection reads the selected archive without modifying it; attachments are never opened.</footer>
  </main>;
}
createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
