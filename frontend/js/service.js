import { STATUS } from "/js/status.js";

const params = new URLSearchParams(window.location.search);
const id = params.get("id");

const message = document.getElementById("message");
const detail = document.getElementById("detail");

function formatTime(isoText) {
  return new Date(isoText).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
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
  } catch (error) {
    message.textContent = "Could not load this service. Please try again.";
    console.error(error);
  }
}

load();