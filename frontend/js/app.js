import { initLanguage } from "/js/i18n.js";
import { loadNotices } from "/js/notices.js";
import { STATUS } from "/js/status.js";

const form = document.getElementById("search-form");
const input = document.getElementById("q");
const list = document.getElementById("results");
const message = document.getElementById("message");

function makeCard(service) {
  const status = STATUS[service.status] ?? { label: service.status, css: "badge-closed" };

  const card = document.createElement("li");
  card.className = "card";

  const title = document.createElement("h3");
  const link = document.createElement("a");
  link.href = `/service.html?id=${service.id}`;
  link.textContent = service.name_en;
  title.append(link);

  const department = document.createElement("p");
  department.className = "dept";
  department.textContent = service.department.name_en;

  const badge = document.createElement("span");
  badge.className = `badge ${status.css}`;
  badge.textContent = status.label;

  card.append(title, department, badge);
  return card;
}

async function loadServices(query = "") {
  message.textContent = "Loading services...";
  list.replaceChildren();

  try {
    const url = new URL("/api/v1/services", window.location.origin);
    if (query) {
      url.searchParams.set("q", query);
    }
    const response = await fetch(url);
    if (!response.ok) {
      throw new Error(`Server answered ${response.status}`);
    }
    const services = await response.json();

    if (services.length === 0) {
      message.textContent = "No services found. Try a different word.";
      return;
    }
    list.append(...services.map(makeCard));
    message.textContent = `${services.length} service(s) shown. Status checked at ${new Date().toLocaleTimeString()}.`;
  } catch (error) {
    message.textContent = "Could not load services. Please try again.";
    console.error(error);
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  loadServices(input.value.trim());
});

await initLanguage();
loadNotices(
  "/api/v1/notices",
  document.getElementById("notices-section"),
  document.getElementById("notices"),
  document.getElementById("notices-message"),
);
loadServices();