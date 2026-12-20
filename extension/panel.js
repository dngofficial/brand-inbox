const extension = location.protocol === "chrome-extension:";
const SERVER = extension ? "http://127.0.0.1:8000" : location.origin;
const REPLY_PATH = extension ? "/api/extension/inbox" : "/api/reply";
const el = (id) => document.getElementById(id);
const editor = el("editor");
const messages = el("messages");
const resultPanel = el("result");
const analyze = el("analyze");
const analyzeOnline = el("analyze-online");
const connect = el("connect");
const status = el("status");
const providerNames = { adaption: "Adaption", openai: "OpenAI" };
const fallbackMessages = {
  live_timeout: "Offline analysis returned after the live time limit.",
  live_unavailable: "Offline analysis returned because the live provider was unavailable or its answer failed validation.",
  live_busy: "Offline analysis returned while another live request finishes."
};
const termLabels = {
  budget: "Budget",
  deliverables: "Deliverables",
  timeline: "Timeline",
  usage_rights: "Usage rights",
  exclusivity: "Exclusivity"
};
let connected = false;
let onlineProvider;

function today() {
  const now = new Date();
  return [now.getFullYear(), now.getMonth() + 1, now.getDate()]
    .map((part) => String(part).padStart(2, "0")).join("-");
}

function labelMessages() {
  [...messages.children].forEach((message, index) => {
    message.querySelector("legend").textContent = "Message " + (index + 1);
    message.querySelector(".remove").hidden = messages.children.length === 1;
    message.querySelector(".move-earlier").hidden = !extension || index === 0;
  });
}

function addMessage(imported) {
  const message = el("message-template").content.firstElementChild.cloneNode(true);
  const date = message.querySelector(".date");
  date.max = date.value = today();
  if (imported) {
    date.value = imported.date && imported.date <= date.max ? imported.date : "";
    message.querySelector(".role").value = imported.role;
    message.querySelector(".sender").value = imported.sender;
    message.querySelector(".body").value = imported.body;
    const hint = message.querySelector(".date-hint");
    hint.textContent = imported.timestamp;
    hint.hidden = !!date.value || !imported.timestamp;
  }
  message.querySelector(".remove").addEventListener("click", () => {
    message.remove();
    labelMessages();
    resultPanel.hidden = true;
  });
  message.querySelector(".move-earlier").addEventListener("click", () => {
    const previous = message.previousElementSibling;
    if (!previous) return;
    messages.insertBefore(message, previous);
    labelMessages();
    message.querySelector(".role").focus();
    resultPanel.hidden = true;
  });
  messages.append(message);
  labelMessages();
  return message.querySelector(".body");
}

async function importOpenEmail() {
  const button = el("import-email");
  button.disabled = true;
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id) throw new Error("Open a message in Gmail or Outlook Web.");
    const { readOpenEmail } = await import("./mail-import.mjs");
    const [captured] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: readOpenEmail });
    const thread = captured?.result;
    if (!thread || thread.error) throw new Error(thread?.error || "The open email could not be read.");
    if (thread.messages.some((message) => message.body.length > 50000)) {
      throw new Error("An open message exceeds 50,000 characters. Capture a shorter selection.");
    }
    if ([...messages.querySelectorAll(".body")].some((body) => body.value.trim())
        && !window.confirm("Replace the current conversation with the open email?")) return;

    const mailbox = el("mailbox-address").value.trim().toLowerCase();
    const imported = thread.messages.map((message) => ({
      ...message,
      role: mailbox && message.address ? (message.address.toLowerCase() === mailbox ? "creator" : "brand") : ""
    }));
    el("subject").value = thread.subject;
    el("brand").value = imported.find((message) => message.role === "brand")?.sender || "";
    messages.replaceChildren();
    for (const message of imported) addMessage(message);
    resultPanel.hidden = true;
    status.textContent = "Imported " + imported.length + (imported.length === 1 ? " message." : " expanded messages.")
      + " Review the subject, sender roles, and dates. Keep same-day messages oldest first.";
  } catch (error) {
    status.textContent = /permission|access|cannot be scripted/i.test(error.message)
      ? "Click Brand Inbox in the toolbar on the webmail tab, then retry."
      : error.message;
  } finally {
    button.disabled = false;
  }
}

async function captureSelection() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id) throw new Error("Open a webmail tab first.");
    const [captured] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => window.getSelection()?.toString().trim() || ""
    });
    const text = captured.result;
    if (!text) {
      status.textContent = "Highlight a message body before capturing, or paste its text here.";
      return;
    }
    if (text.length > 50000) {
      status.textContent = "Select one message under 50,000 characters.";
      return;
    }
    const empty = [...messages.querySelectorAll(".body")].find((body) => !body.value.trim());
    (empty || addMessage()).value = text;
    resultPanel.hidden = true;
    status.textContent = "Message captured. Check the sender and date before analyzing.";
  } catch {
    status.textContent = "Open Brand Inbox from the webmail tab and retry, or paste the message here.";
  }
}

function conversation() {
  const subject = el("subject").value.trim();
  const creator = el("creator").value.trim() || "Creator";
  const brand = el("brand").value.trim() || "Unspecified brand";
  const history = Array.from(messages.children, (row) => {
    const role = row.querySelector(".role").value;
    return {
      role,
      sender: row.querySelector(".sender").value.trim() || (role === "creator" ? creator : brand),
      sent_at: row.querySelector(".date").value,
      body: row.querySelector(".body").value.trim()
    };
  });
  if (!subject || history.some((message) => !message.body)) {
    throw new Error("Enter a subject and text for each message.");
  }
  history.sort((left, right) => left.sent_at.localeCompare(right.sent_at));
  return {
    as_of: today(),
    creator: {
      name: creator,
      niche: el("niche").value.trim() || "Unspecified",
      voice: el("voice").value.trim() || "Clear and concise",
      restrictions: el("restrictions").value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean)
    },
    threads: [{ id: "selected-thread", subject, brand, messages: history }]
  };
}

function showResult(result) {
  const category = result.category.replaceAll("_", " ");
  el("decision").textContent = category[0].toUpperCase() + category.slice(1)
    + " · " + result.priority + " priority · " + result.state;
  el("summary").textContent = result.summary;
  el("next-action").textContent = result.next_action;
  const terms = el("terms");
  terms.replaceChildren();
  for (const [key, name] of Object.entries(termLabels)) {
    const quote = result.deal_terms[key];
    if (!quote) continue;
    const title = document.createElement("dt");
    title.textContent = name;
    const value = document.createElement("dd");
    value.textContent = quote + " · " + result.term_sources[key];
    terms.append(title, value);
  }
  const evidence = el("evidence");
  evidence.replaceChildren();
  for (const quote of result.evidence) {
    const item = document.createElement("li");
    item.textContent = quote;
    evidence.append(item);
  }
  el("evidence-panel").hidden = !result.evidence.length;
  el("draft").value = result.draft_body;
  el("draft-label").hidden = !result.draft_body;
  el("copy").hidden = !result.draft_body;
  el("draft-status").textContent = result.draft_body ? "Review and edit before copying." : "Reply draft withheld.";
  resultPanel.hidden = false;
}

async function checkConnection() {
  connected = false;
  onlineProvider = undefined;
  analyze.disabled = true;
  analyzeOnline.disabled = true;
  connect.hidden = true;
  try {
    const response = await fetch(SERVER + "/api/config", {
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      targetAddressSpace: "loopback",
      signal: AbortSignal.timeout(5000)
    });
    if (!response.ok) throw new Error("Server unavailable");
    const config = await response.json();
    onlineProvider = Object.hasOwn(providerNames, config.online_provider) ? config.online_provider : undefined;
    el("mode").textContent = onlineProvider
      ? "Online analysis sends the reviewed conversation and creator profile to " + providerNames[onlineProvider] + "."
      : "Offline analysis is available. Configure a model provider and API key on the local server to enable online analysis.";
    connected = true;
    analyze.disabled = false;
    analyzeOnline.disabled = !onlineProvider;
    status.textContent = "";
  } catch {
    el("mode").textContent = "Local app disconnected";
    status.textContent = "Start Brand Inbox on port 8000, then retry.";
    connect.hidden = false;
  }
}

el("thread").addEventListener("submit", async (event) => {
  event.preventDefault();
  const provider = event.submitter === analyzeOnline ? onlineProvider : "fixture";
  if (!connected || !provider) return;
  resultPanel.hidden = true;
  try {
    const body = JSON.stringify({ provider, input: conversation() });
    if (new TextEncoder().encode(body).length > 128 * 1024) throw new Error("This thread is too large. Use a shorter selection.");
    editor.disabled = true;
    status.textContent = provider === "fixture" ? "Analyzing offline…" : "Analyzing with " + providerNames[provider] + "…";
    const headers = { "Content-Type": "application/json" };
    if (!extension) headers["X-Inbox-Run"] = "1";
    const response = await fetch(SERVER + REPLY_PATH, {
      method: "POST",
      headers,
      credentials: "omit",
      redirect: "error",
      targetAddressSpace: "loopback",
      signal: AbortSignal.timeout(290000),
      body
    });
    if (extension && response.status === 403) {
      throw new Error("Restart Brand Inbox with INBOX_EXTENSION_ID set to " + chrome.runtime.id + ".");
    }
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Analysis failed.");
    showResult(data.items[0].result);
    const elapsed = data.elapsed_ms < 1000 ? "under one second" : (data.elapsed_ms / 1000).toFixed(1) + " seconds";
    const completion = data.items[0].result.provider === "local-safety" && provider !== "fixture"
      ? "Reviewed locally. No online request was sent."
      : "Analysis complete.";
    status.textContent = (fallbackMessages[data.fallback_reason] || completion) + " Took " + elapsed + ".";
  } catch (error) {
    status.textContent = error.message;
    connect.hidden = false;
  } finally {
    editor.disabled = false;
  }
});

el("add").addEventListener("click", () => {
  addMessage().focus();
  resultPanel.hidden = true;
});
el("thread").addEventListener("input", () => { resultPanel.hidden = true; });
if (extension) {
  el("import-email").hidden = false;
  el("import-email").addEventListener("click", importOpenEmail);
  el("mailbox-address-label").hidden = false;
  el("capture").hidden = false;
  el("capture").addEventListener("click", captureSelection);
  el("message-help").textContent = "Open a Gmail or Outlook Web message to import it. You can also capture selected text or paste it here.";
} else {
  el("back").hidden = false;
}
connect.addEventListener("click", checkConnection);
el("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(el("draft").value);
    el("draft-status").textContent = "Draft copied.";
  } catch {
    el("draft").select();
    el("draft-status").textContent = "Press Ctrl+C to copy the selected draft.";
  }
});

addMessage();
checkConnection();
