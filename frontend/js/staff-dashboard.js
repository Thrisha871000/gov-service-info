import { STATUS } from "/js/status.js";
import { errorText, getMe, logout, request } from "/js/staff-api.js";

const REASONS = {
  server_down: "Server down",
  power_cut: "Power cut",
  staff_meeting: "Staff meeting",
  maintenance: "System maintenance",
  other: "Other",
};

const welcome = document.getElementById("welcome");
const message = document.getElementById("message");
const list = document.getElementById("services");

let csrf = null;
let busy = false;

document.getElementById("logout").addEventListener("click", logout);

function say(text) {
  message.textContent = text;
}

function formatTime(isoText) {
  return new Date(isoText).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

function setButtonsDisabled(disabled) {
  for (const button of list.querySelectorAll("button")) {
    button.disabled = disabled;
  }
}

function goToLogin() {
  window.location.href = "/staff/login.html";
}

async function perform(url, body, successText) {
  if (busy) {
    return;
  }
  busy = true;
  setButtonsDisabled(true);
  try {
    const result = await request("POST", url, { body, csrf });
    if (result.status === 401) {
      goToLogin();
      return;
    }
    say(
      result.ok
        ? successText
        : errorText(result, "Please check the details and try again."),
    );
  } catch {
    say("Could not reach the server. Please try again.");
  } finally {
    busy = false;
    await loadServices();
  }
}

function makeButton(text, className, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = text;
  button.addEventListener("click", onClick);
  return button;
}

function makeReportForm(service) {
  const form = document.createElement("form");
  form.className = "report-form";
  form.hidden = true;

  const reasonLabel = document.createElement("label");
  reasonLabel.textContent = "Reason";
  const reason = document.createElement("select");
  for (const [value, label] of Object.entries(REASONS)) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    reason.append(option);
  }
  reasonLabel.append(reason);

  const detailsLabel = document.createElement("label");
  detailsLabel.textContent = "Details (optional)";
  const details = document.createElement("textarea");
  details.maxLength = 300;
  details.rows = 2;
  detailsLabel.append(details);

  const endLabel = document.createElement("label");
  endLabel.textContent = "Expected back by (optional)";
  const end = document.createElement("input");
  end.type = "datetime-local";
  endLabel.append(end);

  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "btn btn-danger";
  submit.textContent = "Report problem";

  form.append(reasonLabel, detailsLabel, endLabel, submit);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const body = {
      reason: reason.value,
      details: details.value.trim() || null,
      expected_end_at: end.value ? new Date(end.value).toISOString() : null,
    };
    perform(
      `/api/v1/staff/services/${service.id}/interruptions`,
      body,
      "Problem reported. Citizens now see this service as temporarily unavailable.",
    );
  });
  return form;
}

function makeProblemBox(problem) {
  const box = document.createElement("p");
  box.className = "problem";
  let text = `Problem reported: ${REASONS[problem.reason] ?? problem.reason}, since ${formatTime(problem.started_at)}.`;
  if (problem.expected_end_at) {
    text += ` Expected back by ${formatTime(problem.expected_end_at)}.`;
  }
  if (problem.details) {
    text += ` Note: ${problem.details}`;
  }
  box.textContent = text;
  return box;
}

function makeCard(service) {
  const status = STATUS[service.status] ?? { label: service.status, css: "badge-closed" };

  const card = document.createElement("li");
  card.className = "card";

  const title = document.createElement("h3");
  title.textContent = service.name_en;

  const department = document.createElement("p");
  department.className = "dept";
  department.textContent = service.department.name_en;

  const badge = document.createElement("span");
  badge.className = `badge ${status.css}`;
  badge.textContent = status.label;

  const confirmed = document.createElement("p");
  confirmed.className = "small";
  confirmed.textContent = service.last_confirmed_at
    ? `Last confirmed: ${formatTime(service.last_confirmed_at)}`
    : "Never confirmed yet.";

  card.append(title, department, badge, confirmed);

  const actions = document.createElement("div");
  actions.className = "card-actions";

  if (service.active_interruption) {
    const problem = service.active_interruption;
    card.append(makeProblemBox(problem));
    actions.append(
      makeButton("Mark resolved", "btn", () =>
        perform(
          `/api/v1/staff/interruptions/${problem.id}/resolve`,
          undefined,
          "Marked resolved. Please confirm the service once you have checked that it works.",
        ),
      ),
    );
    card.append(actions);
  } else {
    const form = makeReportForm(service);
    actions.append(
      makeButton("Confirm working", "btn", () =>
        perform(
          `/api/v1/staff/services/${service.id}/confirm`,
          undefined,
          "Confirmed. Citizens see this for the next 3 hours.",
        ),
      ),
      makeButton("Report a problem", "btn btn-secondary", () => {
        form.hidden = !form.hidden;
      }),
    );
    card.append(actions, form);
  }
  return card;
}

async function loadServices() {
  try {
    const result = await request("GET", "/api/v1/staff/services");
    if (result.status === 401) {
      goToLogin();
      return;
    }
    if (result.status === 403) {
      window.location.href = "/staff/password.html";
      return;
    }
    if (!result.ok) {
      throw new Error(`Server answered ${result.status}`);
    }
    list.replaceChildren(...result.data.map(makeCard));
    if (result.data.length === 0) {
      say("No services are assigned to you yet.");
    }
  } catch {
    say("Could not load services. Please reload the page.");
  }
}

(async () => {
  try {
    const me = await getMe();
    if (!me) {
      goToLogin();
      return;
    }
    if (me.user.must_change_password) {
      window.location.href = "/staff/password.html";
      return;
    }
    csrf = me.csrf_token;
        if (me.user.role === "admin") {
      document.getElementById("admin-link").hidden = false;
    }
    welcome.textContent = `Signed in as ${me.user.full_name} (${me.user.role}).`;
    await loadServices();
  } catch {
    say("Could not reach the server. Please reload the page.");
  }
})();