import React from "react";
import { createRoot } from "react-dom/client";
import { invoke } from "@tauri-apps/api/core";
import { open } from "@tauri-apps/plugin-dialog";
import "./style.css";

type FolderNode = { name: string; path: string[]; message_count: number; children: FolderNode[] };
type MessageSummary = { index: number; subject: string; sender_name: string | null; received: string | null; attachment_count: number | null };
type BrowseResult = {
  folders: FolderNode[];
  selected: { folder_path: string[]; message_count: number; has_more: boolean; messages: MessageSummary[] };
};

function App() {
  const [service, setService] = React.useState("Starting local service…");
  const [apiConfig, setApiConfig] = React.useState<{ token: string; base_url: string } | null>(null);
  const [pstPath, setPstPath] = React.useState<string | null>(null);
  const [pickerError, setPickerError] = React.useState<string | null>(null);
  const [choosing, setChoosing] = React.useState(false);
  const [inspecting, setInspecting] = React.useState(false);
  const [inspectionError, setInspectionError] = React.useState<string | null>(null);
  const [inspection, setInspection] = React.useState<{ format: string; size_bytes: number; folder_count: number; message_count: number } | null>(null);
  const [browseResult, setBrowseResult] = React.useState<BrowseResult | null>(null);
  const [browsing, setBrowsing] = React.useState(false);
  const [browseError, setBrowseError] = React.useState<string | null>(null);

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
          setBrowseResult(null);
          setBrowseError(null);
        }
        else setPickerError("Choose a file with the .pst extension.");
      }
    } catch {
      setPickerError("Could not open the file picker. Please try again.");
    } finally {
      setChoosing(false);
    }
  }

  async function loadFolder(folderPath: string[] = []) {
    if (!pstPath || !apiConfig) return;
    setBrowsing(true);
    setBrowseError(null);
    try {
      const response = await fetch(`${apiConfig.base_url}/v1/archives/browse`, {
        method: "POST",
        headers: { Authorization: `Bearer ${apiConfig.token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ path: pstPath, folder_path: folderPath, limit: 50 }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Could not browse this archive.");
      setBrowseResult(body as BrowseResult);
    } catch (error) {
      setBrowseError(error instanceof Error ? error.message : "Could not browse this archive.");
    } finally {
      setBrowsing(false);
    }
  }

  function renderFolder(folder: FolderNode): React.ReactNode {
    const selected = browseResult?.selected.folder_path.join("\u0000") === folder.path.join("\u0000");
    return <li key={folder.path.join("\u0000")}>
      <button className={`folder-choice${selected ? " is-selected" : ""}`} onClick={() => void loadFolder(folder.path)} disabled={browsing}>
        <span>{folder.name}</span><span>{folder.message_count}</span>
      </button>
      {folder.children.length > 0 && <ul>{folder.children.map(renderFolder)}</ul>}
    </li>;
  }

  async function inspectPst() {
    if (!pstPath || !apiConfig) return;
    setInspecting(true);
    setInspection(null);
    setInspectionError(null);
    try {
      const response = await fetch(`${apiConfig.base_url}/v1/archives/inspect`, {
        method: "POST",
        headers: { Authorization: `Bearer ${apiConfig.token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ path: pstPath }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Archive inspection failed.");
      setInspection(body.inspection);
    } catch (error) {
      if (error instanceof TypeError) {
        setService("Local service unavailable");
        setInspectionError("Could not reach MailMind’s local service. Quit MailMind completely, restart it, and try again.");
      } else {
        setInspectionError(error instanceof Error ? error.message : "Could not inspect this archive.");
      }
    } finally {
      setInspecting(false);
    }
  }

  React.useEffect(() => {
    let alive = true;
    void invoke<{ token: string; base_url: string }>("local_api_config").then(async config => {
      if (alive) setApiConfig(config);
      let backendStatus: { process: string; log_path: string } | null = null;
      for (let attempt = 0; attempt < 120 && alive; attempt++) {
        try {
          const response = await fetch(`${config.base_url}/health`, { headers: { Authorization: `Bearer ${config.token}` } });
          if (response.ok) { if (alive) setService("Local service connected"); return; }
        } catch { /* service may still be starting */ }
        if (attempt === 59 && alive) {
          try {
            backendStatus = await invoke<{ process: string; log_path: string }>("local_api_status");
            setService(`Local service unavailable · backend ${backendStatus.process} · log: ${backendStatus.log_path}`);
          } catch {
            setService("Local service is still starting");
          }
        }
        await new Promise(resolve => setTimeout(resolve, 250));
      }
      if (alive) setService(backendStatus
        ? `Local service unavailable · backend ${backendStatus.process} · log: ${backendStatus.log_path}`
        : "Local service did not become ready; restart MailMind and check its backend log");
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
        <button className="inspect-button" onClick={() => void inspectPst()} disabled={inspecting || !apiConfig || service !== "Local service connected"}>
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
      {inspection && <button className="browse-button" onClick={() => void loadFolder([])} disabled={browsing || !apiConfig}>
        {browsing && !browseResult ? "Loading folders…" : "Browse folders"}
      </button>}
      {browseError && <p className="error" role="alert">{browseError}</p>}
      {browseResult && <div className="browser-panel">
        <h3>Folders</h3>
        <ul className="folder-tree">{browseResult.folders.map(renderFolder)}</ul>
        <div className="message-list">
          <h3>Messages · {browseResult.selected.message_count} in this folder</h3>
          {browseResult.selected.messages.length === 0 ? <p className="empty-folder">Choose a folder with messages to see its metadata.</p> : browseResult.selected.messages.map(message =>
            <article className="message-summary" key={`${browseResult.selected.folder_path.join("/")}-${message.index}`}>
              <strong>{message.subject}</strong>
              <span>{message.sender_name || "Sender unavailable"}{message.received ? ` · ${message.received}` : ""}</span>
              <small>{message.attachment_count === null ? "Attachment count unavailable" : `${message.attachment_count} attachment${message.attachment_count === 1 ? "" : "s"}`}</small>
            </article>
          )}
          {browseResult.selected.has_more && <p className="inspection-note">Showing the first 50 messages in this folder.</p>}
        </div>
      </div>}
      <div className="local-status"><i /> {service}</div>
    </section>
    <footer>Your archive stays on this device. Inspection reads the selected archive without modifying it; attachments are never opened.</footer>
  </main>;
}
createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
