import { mkdir, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { MemorySink, PstStore } from "./pst-writer/dist/index.js";

const here = dirname(fileURLToPath(import.meta.url));
const output = resolve(process.argv[2] ?? `${here}/../../tests/fixtures/mailmind-synthetic.pst`);
const sink = new MemorySink();
const store = new PstStore(sink, "MailMind Synthetic Test Archive");
const inbox = store.folder("Inbox");
const unicode = store.folder("Inbox/Unicode samples");
const project = store.folder("Projects/Phase 1");

store.addMessage(inbox, {
  subject: "Synthetic welcome message",
  body: "This message is invented for MailMind parser testing. It contains no personal data.",
  html: "<p>Synthetic <strong>HTML</strong> body for parser testing.</p>",
  senderName: "Alice Example",
  senderEmail: "alice@example.invalid",
  displayTo: "Bob Example",
  recipients: [{ name: "Bob Example", email: "bob@example.invalid", type: 1 }],
  attachments: [],
  received: new Date("2026-10-01T09:00:00Z"),
  sent: new Date("2026-10-01T08:59:00Z"),
  messageId: "<synthetic-welcome@mailmind.invalid>",
});

store.addMessage(unicode, {
  subject: "Unicode test: café · Καλημέρα · 世界 · ☕",
  body: "Unicode body: naïve résumé, Καλημέρα, 世界, and مرحبًا.",
  senderName: "Zoë Example",
  senderEmail: "zoe@example.invalid",
  displayTo: "李 Example",
  recipients: [{ name: "李 Example", email: "li@example.invalid", type: 1 }],
  attachments: [],
  received: new Date("2026-10-02T10:30:00Z"),
  sent: new Date("2026-10-02T10:29:00Z"),
  messageId: "<synthetic-unicode@mailmind.invalid>",
});

store.addMessage(project, {
  subject: "Synthetic attachment metadata check",
  body: "The attached text is inert sample data. MailMind inspection must not open it.",
  senderName: "Bob Example",
  senderEmail: "bob@example.invalid",
  displayTo: "Alice Example",
  recipients: [{ name: "Alice Example", email: "alice@example.invalid", type: 1 }],
  attachments: [{
    name: "synthetic-notes.txt",
    mime: "text/plain",
    data: new TextEncoder().encode("Synthetic attachment contents only.\n"),
  }],
  received: new Date("2026-10-03T11:00:00Z"),
  sent: new Date("2026-10-03T10:59:00Z"),
  messageId: "<synthetic-attachment@mailmind.invalid>",
});

store.finish();
await mkdir(dirname(output), { recursive: true });
await writeFile(output, new Uint8Array(await sink.blob().arrayBuffer()));
console.log(`Generated synthetic PST: ${output} (${store.messages} messages, ${sink.position} bytes)`);
