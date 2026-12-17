import { loadNotices } from "/js/notices.js";
import { STATUS } from "/js/status.js";

const params = new URLSearchParams(window.location.search);
const id = params.get("id");

const message = document.getElementById("message");
const detail = document.getElementById("detail");

function formatTime(isoText) {
  return new Date(isoText).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

function formatDate(dateText) {
  return new Date(`${dateText}T00:00:00Z`).toLocaleDateString("en-IN", {
    dateStyle: "medium",
    timeZone: "UTC",
  });
}

function show(service) {
  const status = STATUS[service.status] ?? {
    label: service.status,
    css: "badge-closed",
    explain: "",
  };

  document.title = `${service.name_en} | Seva Info`;
  document.getElementById("name").textContent = service.name_en;
  document.getElementById("dept").textContent = service.department.name_en;

  const badge = document.getElementById("badge");
  badge.className = `badge ${status.css}`;
  badge.textContent = status.label;

  document.getElementById("explain").textContent = status.explain;
  document.getElementById("confirmed").textContent = service.last_confirmed_at
    ? formatTime(service.last_confirmed_at)
    : "No confirmation has been recorded yet.";
  document.getElementById("checked").textContent = formatTime(service.checked_at);
  document.getElementById("description").textContent =
    service.description_en ?? "No description has been added yet.";

  message.hidden = true;
  detail.hidden = false;
}

function makeDocument(item) {
  const row = document.createElement("li");
  row.className = "doc";

  const label = document.createElement("label");
  const box = document.createElement("input");
  box.type = "checkbox";

  const name = document.createElement("span");
  name.className = "doc-name";
  name.textContent = item.name_en;

  const tag = document.createElement("span");
  tag.className = item.is_required ? "tag tag-required" : "tag";
  tag.textContent = item.is_required ? "Required" : "Optional";

  label.append(box, name, tag);
  row.append(label);

  if (item.note_en) {
    const note = document.createElement("p");
    note.className = "doc-note";
    note.textContent = item.note_en;
    row.append(note);
  }
  return row;
}

async function loadDocuments() {
  const docsNote = document.getElementById("docs-note");
  const docs = document.getElementById("docs");
  try {
    const response = await fetch(`/api/v1/services/${id}/documents`);
    if (!response.ok) {
      throw new Error(`Server answered ${response.status}`);
    }
    const data = await response.json();

    if (data.documents.length === 0) {
      docsNote.textContent = "No document list has been added for this service yet.";
      return;
    }
    docsNote.textContent = data.reviewed_on
      ? `List last reviewed on ${formatDate(data.reviewed_on)}. Please confirm with the office. Ticks stay on this device only.`
      : "Review date not available. Please confirm with the office. Ticks stay on this device only.";
    docs.append(...data.documents.map(makeDocument));
  } catch (error) {
    docsNote.textContent = "Could not load the document list. Please try again.";
    console.error(error);
  }
}

async function load() {
  if (!id || !/^\d+$/.test(id)) {
    message.textContent = "Service not found.";
    return;
  }
  try {
    const response = await fetch(`/api/v1/services/${id}`);
    if (response.status === 404) {
      message.textContent = "Service not found.";
      return;
    }
    if (!response.ok) {
      throw new Error(`Server answered ${response.status}`);
    }
    show(await response.json());
    loadNotices(
      `/api/v1/services/${id}/notices`,
      document.getElementById("notices-section"),
      document.getElementById("notices"),
      document.getElementById("notices-message"),
    );
    loadDocuments();
  } catch (error) {
    message.textContent = "Could not load this service. Please try again.";
    console.error(error);
  }
}

load();