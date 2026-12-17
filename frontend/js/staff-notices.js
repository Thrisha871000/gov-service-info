import { SEVERITY } from "/js/notices.js";
import { errorText, getMe, logout, request } from "/js/staff-api.js";

const STATE_LABEL = {
  scheduled: "Scheduled",
  active: "Active",
  expired: "Expired",
  archived: "Archived",
};

const welcome = document.getElementById("welcome");
const message = document.getElementById("message");
const form = document.getElementById("notice-form");
const heading = document.getElementById("form-heading");
const departmentRow = document.getElementById("department-row");
const departmentSelect = document.getElementById("department");
const titleInput = document.getElementById("title");
const bodyInput = document.getElementById("body");
const severitySelect = document.getElementById("severity");
const serviceSelect = document.getElementById("service");
const startsRow = document.getElementById("starts-row");
const startsInput = document.getElementById("starts");
const expiresInput = document.getElementById("expires");
const submitButton = document.getElementById("submit");
const cancelButton = document.getElementById("cancel");
const list = document.getElementById("notices");

let csrf = null;
let me = null;
let services = [];
let editing = null;
let busy = false;

document.getElementById("logout").addEventListener("click", logout);
cancelButton.addEventListener("click", resetForm);
departmentSelect.addEventListener("change", () => fillServices());

function say(text) {
  message.textContent = text;
  if (text) {
    message.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

function goTo(path) {
  window.location.href = path;
}

function formatTime(isoText) {
  return new Date(isoText).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

function toLocalInput(isoText) {
  const date = new Date(isoText);
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function toIso(localValue) {
  return new Date(localValue).toISOString();
}

function currentDepartmentId() {
  return me.user.role === "admin" ? Number(departmentSelect.value) : me.user.department_id;
}

function fillServices(selectedId = "") {
  const departmentId = currentDepartmentId();
  serviceSelect.replaceChildren();
  const whole = document.createElement("option");
  whole.value = "";
  whole.textContent = "The whole department";
  serviceSelect.append(whole);
  for (const service of services) {
    if (service.department.id !== departmentId) {
      continue;
    }
    const option = document.createElement("option");
    option.value = String(service.id);
    option.textContent = service.name_en;
    serviceSelect.append(option);
  }
  serviceSelect.value = selectedId === null ? "" : String(selectedId);
}

function resetForm() {
  editing = null;
  form.reset();
  heading.textContent = "Add a notice";
  submitButton.textContent = "Publish notice";
  cancelButton.hidden = true;
  startsRow.hidden = false;
  departmentSelect.disabled = false;
  fillServices();
}

function startEdit(notice) {
  editing = notice;
  heading.textContent = "Edit notice";
  submitButton.textContent = "Save changes";
  cancelButton.hidden = false;
  titleInput.value = notice.title_en;
  bodyInput.value = notice.body_en;
  severitySelect.value = notice.severity;
  if (me.user.role === "admin") {
    departmentSelect.value = String(notice.department.id);
    departmentSelect.disabled = true;
  }
  fillServices(notice.service_id ?? "");
  startsRow.hidden = notice.state !== "scheduled";
  startsInput.value = notice.state === "scheduled" ? toLocalInput(notice.starts_at) : "";
  expiresInput.value = toLocalInput(notice.expires_at);
  form.scrollIntoView({ behavior: "smooth", block: "start" });
  titleInput.focus();
}

function failureText(result) {
  if (result.status === 422 && Array.isArray(result.data?.detail)) {
    return "Please check the title, message and times.";
  }
  return errorText(result, "Something went wrong. Please try again.");
}

function setDisabled(disabled) {
  submitButton.disabled = disabled;
  for (const button of list.querySelectorAll("button")) {
    button.disabled = disabled;
  }
}

async function send(method, url, body, successText) {
  if (busy) {
    return false;
  }
  busy = true;
  setDisabled(true);
  let success = false;
  try {
    const result = await request(method, url, { body, csrf });
    if (result.status === 401) {
      goTo("/staff/login.html");
      return false;
    }
    if (result.ok) {
      success = true;
      say(successText);
    } else {
      say(failureText(result));
    }
  } catch {
    say("Could not reach the server. Please try again.");
  } finally {
    busy = false;
    await loadNotices();
    submitButton.disabled = false;
  }
  return success;
}

function makeButton(text, className, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = text;
  button.addEventListener("click", onClick);
  return button;
}

function makeCard(notice) {
  const level = SEVERITY[notice.severity] ?? SEVERITY.info;

  const card = document.createElement("li");
  card.className = `notice ${level.css}`;

  const tag = document.createElement("span");
  tag.className = "notice-tag";
  tag.textContent = level.label;

  const state = document.createElement("span");
  state.className = "notice-state";
  state.textContent = STATE_LABEL[notice.state] ?? notice.state;

  const title = document.createElement("h3");
  title.textContent = notice.title_en;

  const body = document.createElement("p");
  body.textContent = notice.body_en;

  const meta = document.createElement("p");
  meta.className = "notice-meta";
  const where = notice.service_name_en
    ? `${notice.department.name_en}, ${notice.service_name_en}`
    : notice.department.name_en;
  meta.textContent = `${where}. From ${formatTime(notice.starts_at)} to ${formatTime(notice.expires_at)}. Posted by ${notice.created_by_name}.`;

  card.append(tag, state, title, body, meta);

  if (notice.state === "scheduled" || notice.state === "active") {
    const actions = document.createElement("div");
    actions.className = "card-actions";
    actions.append(
      makeButton("Edit", "btn btn-secondary", () => startEdit(notice)),
      makeButton("Archive", "btn btn-secondary", async () => {
        if (!window.confirm(`Archive "${notice.title_en}"? Citizens will stop seeing it now.`)) {
          return;
        }
        if (await send("POST", `/api/v1/staff/notices/${notice.id}/archive`, undefined, "Notice archived.")) {
          if (editing && editing.id === notice.id) {
            resetForm();
          }
        }
      }),
    );
    card.append(actions);
  }
  return card;
}

async function loadNotices() {
  try {
    const result = await request("GET", "/api/v1/staff/notices");
    if (result.status === 401) {
      goTo("/staff/login.html");
      return;
    }
    if (!result.ok) {
      throw new Error(`Server answered ${result.status}`);
    }
    list.replaceChildren(...result.data.map(makeCard));
    if (result.data.length === 0) {
      say("No notices yet. Use the form above to add one.");
    }
  } catch {
    say("Could not load notices. Please reload the page.");
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const serviceId = serviceSelect.value ? Number(serviceSelect.value) : null;
  const base = {
    title_en: titleInput.value,
    body_en: bodyInput.value,
    severity: severitySelect.value,
    service_id: serviceId,
  };

  if (editing) {
    const body = { ...base };
    if (expiresInput.value !== toLocalInput(editing.expires_at)) {
      body.expires_at = toIso(expiresInput.value);
    }
    if (editing.state === "scheduled" && startsInput.value) {
      if (startsInput.value !== toLocalInput(editing.starts_at)) {
        body.starts_at = toIso(startsInput.value);
      }
    }
    if (await send("PATCH", `/api/v1/staff/notices/${editing.id}`, body, "Notice updated.")) {
      resetForm();
    }
    return;
  }

  const body = { ...base, expires_at: toIso(expiresInput.value) };
  if (startsInput.value) {
    body.starts_at = toIso(startsInput.value);
  }
  if (me.user.role === "admin") {
    body.department_id = Number(departmentSelect.value);
  }
  if (await send("POST", "/api/v1/staff/notices", body, "Notice published.")) {
    resetForm();
  }
});

(async () => {
  try {
    me = await getMe().then((data) => (data ? { ...data } : null));
    if (!me) {
      goTo("/staff/login.html");
      return;
    }
    if (me.user.must_change_password) {
      goTo("/staff/password.html");
      return;
    }
    csrf = me.csrf_token;
    welcome.textContent = `Signed in as ${me.user.full_name} (${me.user.role}).`;

    const serviceResult = await request("GET", "/api/v1/staff/services");
    if (!serviceResult.ok) {
      throw new Error(`Server answered ${serviceResult.status}`);
    }
    services = serviceResult.data;

    if (me.user.role === "admin") {
      document.getElementById("admin-link").hidden = false;
      departmentRow.hidden = false;
      const departments = await request("GET", "/api/v1/admin/departments");
      if (!departments.ok) {
        throw new Error(`Server answered ${departments.status}`);
      }
      for (const department of departments.data) {
        const option = document.createElement("option");
        option.value = String(department.id);
        option.textContent = department.name_en;
        departmentSelect.append(option);
      }
    }
    fillServices();
    await loadNotices();
  } catch {
    say("Could not load the page. Please reload it.");
  }
})();
