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
type LocalApiResponse = { status: number; body: string };
type ImportJob = {
  id: string; state: "queued" | "running" | "completed" | "failed"; stage: string;
  progress_percent: number; processed_messages: number; total_messages: number;
  imported_messages: number; partial_messages: number; imported_folders: number;
  attachment_count: number; already_imported: boolean; error: string | null;
};
type SearchResult = { id: string; subject: string; sender_name: string | null; received_at: string | null; folder_name: string | null; excerpt: string };
type MessageDetail = {
  id: string; subject: string; sender_name: string | null; sender_address: string | null;
  sent_at: string | null; received_at: string | null; body_text: string | null; has_html_body: boolean;
  folder_name: string | null; archive_name: string; attachments: { filename: string | null; mime_type: string | null; byte_size: number }[];
};

function App() {
  const [service, setService] = React.useState("Starting local service…");
  const [pstPath, setPstPath] = React.useState<string | null>(null);
  const [pickerError, setPickerError] = React.useState<string | null>(null);
  const [choosing, setChoosing] = React.useState(false);
  const [inspecting, setInspecting] = React.useState(false);
  const [inspectionError, setInspectionError] = React.useState<string | null>(null);
  const [inspection, setInspection] = React.useState<{ format: string; size_bytes: number; folder_count: number; message_count: number } | null>(null);
  const [browseResult, setBrowseResult] = React.useState<BrowseResult | null>(null);
  const [browsing, setBrowsing] = React.useState(false);
  const [browseError, setBrowseError] = React.useState<string | null>(null);
  const [importJob, setImportJob] = React.useState<ImportJob | null>(null);
  const [startingImport, setStartingImport] = React.useState(false);
  const [importError, setImportError] = React.useState<string | null>(null);
  const [searchQuery, setSearchQuery] = React.useState("");
  const [searchResults, setSearchResults] = React.useState<SearchResult[] | null>(null);
  const [searching, setSearching] = React.useState(false);
  const [searchError, setSearchError] = React.useState<string | null>(null);
  const [openMessage, setOpenMessage] = React.useState<MessageDetail | null>(null);
  const [loadingMessage, setLoadingMessage] = React.useState(false);

  async function localApiPost<T>(route: string, payload: unknown): Promise<T> {
    const response = await invoke<LocalApiResponse>("local_api_post", { route, body: JSON.stringify(payload) });
    return parseApiResponse<T>(response);
  }

  function parseApiResponse<T>(response: LocalApiResponse): T {
    const body = JSON.parse(response.body) as Record<string, unknown>;
    if (response.status < 200 || response.status >= 300) {
      throw new Error(typeof body.detail === "string" ? body.detail : `Local service returned HTTP ${response.status}.`);
    }
    return body as T;
  }

  async function importArchive() {
    if (!pstPath) return;
    setStartingImport(true);
    setImportError(null);
    setImportJob(null);
    try {
      const started = await localApiPost<ImportJob>("/v1/imports", { path: pstPath });
      setImportJob(started);
      let current = started;
      while (current.state === "queued" || current.state === "running") {
        await new Promise(resolve => setTimeout(resolve, 700));
        const response = await invoke<LocalApiResponse>("local_api_get", { route: `/v1/imports/${started.id}` });
        current = parseApiResponse<ImportJob>(response);
        setImportJob(current);
      }
      if (current.state === "failed") setImportError(current.error || "Import failed. The source archive was left unchanged.");
    } catch (error) {
      setImportError(error instanceof Error ? error.message : "Could not import this archive.");
    } finally {
      setStartingImport(false);
    }
  }

  async function searchMessages(event: React.FormEvent) {
    event.preventDefault();
    if (!searchQuery.trim()) return;
    setSearching(true);
    setSearchError(null);
    setOpenMessage(null);
    try {
      const result = await localApiPost<{ results: SearchResult[] }>("/v1/search", { query: searchQuery, limit: 50 });
      setSearchResults(result.results);
    } catch (error) {
      setSearchError(error instanceof Error ? error.message : "Could not search imported messages.");
    } finally {
      setSearching(false);
    }
  }

  async function showMessage(messageId: string) {
    setLoadingMessage(true);
    setSearchError(null);
    try {
      const response = await invoke<LocalApiResponse>("local_api_get", { route: `/v1/messages/${messageId}` });
      setOpenMessage(parseApiResponse<MessageDetail>(response));
    } catch (error) {
      setSearchError(error instanceof Error ? error.message : "Could not open this message.");
    } finally {
      setLoadingMessage(false);
    }
  }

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
          setImportJob(null);
          setImportError(null);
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
    if (!pstPath) return;
    setBrowsing(true);
    setBrowseError(null);
    try {
      const result = await localApiPost<BrowseResult>("/v1/archives/browse", { path: pstPath, folder_path: folderPath, limit: 50 });
      setBrowseResult(result);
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
    if (!pstPath) return;
    setInspecting(true);
    setInspection(null);
    setInspectionError(null);
    try {
      const result = await localApiPost<{ inspection: { format: string; size_bytes: number; folder_count: number; message_count: number } }>("/v1/archives/inspect", { path: pstPath });
      setInspection(result.inspection);
    } catch (error) {
      setInspectionError(error instanceof Error ? error.message : "Could not inspect this archive.");
    } finally {
      setInspecting(false);
    }
  }

  React.useEffect(() => {
    let alive = true;
    void (async () => {
      let lastHealthError = "No health response received";
      let backendStatus: { process: string; log_path: string } | null = null;
      for (let attempt = 0; attempt < 120 && alive; attempt++) {
        try {
          await invoke<void>("local_api_health");
          if (alive) setService("Local service connected");
          return;
        } catch (error) {
          lastHealthError = error instanceof Error ? error.message : String(error);
        }
        if (attempt === 59 && alive) {
          try {
            backendStatus = await invoke<{ process: string; log_path: string }>("local_api_status");
            setService(`Local service unavailable · ${backendStatus.process} · ${lastHealthError} · log: ${backendStatus.log_path}`);
          } catch {
            setService(`Local service is still starting · ${lastHealthError}`);
          }
        }
        await new Promise(resolve => setTimeout(resolve, 250));
      }
      if (alive) setService(backendStatus
        ? `Local service unavailable · ${backendStatus.process} · ${lastHealthError} · log: ${backendStatus.log_path}`
        : `Local service did not become ready · ${lastHealthError}`);
    })().catch(error => setService(`Desktop bridge unavailable · ${error instanceof Error ? error.message : String(error)}`));
    return () => { alive = false; };
  }, []);
  return <main>
    <div className="badge">MAILMIND · LOCAL ARCHIVE</div>
    <h1>MailMind</h1>
    <p className="lead">Start by choosing the Outlook archive you want to work with.</p>
    <section className="archive-card">
      <div className="section-label">GET STARTED</div>
      <h2>Choose a PST file</h2>
      <p>Select a PST archive on this device. MailMind reads it without modifying the source file.</p>
      <button className="choose-button" onClick={() => void choosePst()} disabled={choosing}>
        {choosing ? "Opening file picker…" : pstPath ? "Choose a different PST" : "Choose PST file"}
      </button>
      {pickerError && <p className="error" role="alert">{pickerError}</p>}
      {pstPath && <div className="selected-file">
        <span className="file-label">Selected archive path</span>
        <code>{pstPath}</code>
      </div>}
      {pstPath && <>
        <button className="inspect-button" onClick={() => void inspectPst()} disabled={inspecting || service !== "Local service connected"}>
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
      {inspection && <button className="browse-button" onClick={() => void loadFolder([])} disabled={browsing || service !== "Local service connected"}>
        {browsing && !browseResult ? "Loading folders…" : "Browse folders"}
      </button>}
      {inspection && <>
        <button className="inspect-button" onClick={() => void importArchive()} disabled={startingImport || service !== "Local service connected"}>
          {startingImport ? "Importing archive…" : "Import archive"}
        </button>
        <p className="inspection-note">Stores message text and metadata in a local database. Attachment contents are not opened or copied.</p>
      </>}
      {importJob && <div className="inspection-result" role="status" aria-live="polite">
        <strong>{importJob.already_imported ? "Archive already imported" : importJob.state === "completed" ? "Import complete" : importJob.state === "failed" ? "Import failed" : "Importing archive"}</strong>
        {(importJob.state === "queued" || importJob.state === "running") && <>
          <progress max={100} value={importJob.progress_percent} />
          <span>{importJob.stage} · {importJob.progress_percent}% · {importJob.processed_messages} of {importJob.total_messages} messages</span>
        </>}
        {importJob.state === "completed" && <span>{importJob.imported_folders} folders · {importJob.imported_messages} messages · {importJob.attachment_count} attachment records</span>}
        {importJob.partial_messages > 0 && <span>{importJob.partial_messages} messages have some unavailable fields.</span>}
      </div>}
      {importError && <p className="error" role="alert">{importError}</p>}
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
      <section className="search-panel" aria-label="Search imported messages">
        <h3>Search imported messages</h3>
        <p>Search message subjects, senders, and plain-text bodies stored on this device.</p>
        <form className="search-form" onSubmit={event => void searchMessages(event)}>
          <input aria-label="Search messages" value={searchQuery} onChange={event => setSearchQuery(event.target.value)} maxLength={200} placeholder="Search words or a phrase" />
          <button className="browse-button" type="submit" disabled={searching || !searchQuery.trim() || service !== "Local service connected"}>{searching ? "Searching…" : "Search"}</button>
        </form>
        {searchResults && <div className="search-results" aria-live="polite">
          <h4>{searchResults.length} result{searchResults.length === 1 ? "" : "s"}</h4>
          {searchResults.length === 0 ? <p className="empty-folder">No matches in imported archives.</p> : searchResults.map(result =>
            <button className="search-result" key={result.id} onClick={() => void showMessage(result.id)} disabled={loadingMessage}>
              <strong>{result.subject}</strong>
              <span>{result.sender_name || "Sender unavailable"}{result.received_at ? ` · ${result.received_at}` : ""}{result.folder_name ? ` · ${result.folder_name}` : ""}</span>
              {result.excerpt && <small>{result.excerpt}</small>}
            </button>
          )}
        </div>}
        {loadingMessage && <p className="inspection-note">Opening message…</p>}
        {openMessage && <article className="message-detail">
          <h4>{openMessage.subject}</h4>
          <p><strong>From:</strong> {openMessage.sender_name || "Sender unavailable"}{openMessage.sender_address ? ` <${openMessage.sender_address}>` : ""}</p>
          <p><strong>Received:</strong> {openMessage.received_at || "Date unavailable"}</p>
          {openMessage.sent_at && <p><strong>Sent:</strong> {openMessage.sent_at}</p>}
          <p><strong>Folder:</strong> {openMessage.folder_name || "Folder unavailable"} · <strong>Archive:</strong> {openMessage.archive_name}</p>
          <pre>{openMessage.body_text || (openMessage.has_html_body ? "This message has an HTML body. HTML display is not available in this read-only view." : "No readable message body.")}</pre>
          {openMessage.attachments.length > 0 && <div className="attachment-metadata"><strong>Attachments · metadata only</strong>{openMessage.attachments.map((attachment, index) => <span key={`${attachment.filename}-${index}`}>{attachment.filename || "Unnamed attachment"} · {(attachment.byte_size / 1024).toFixed(1)} KB</span>)}</div>}
        </article>}
        {searchError && <p className="error" role="alert">{searchError}</p>}
      </section>
      <div className="local-status"><i /> {service}</div>
    </section>
    <footer>Your archive stays on this device. MailMind reads the PST without modifying it; attachment contents are never opened or copied.</footer>
  </main>;
}
createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
