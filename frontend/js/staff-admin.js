import { errorText, getMe, logout, request } from "/js/staff-api.js";

const welcome = document.getElementById("welcome");
const message = document.getElementById("message");
const list = document.getElementById("staff");
const form = document.getElementById("create-form");
const nameInput = document.getElementById("full-name");
const emailInput = document.getElementById("email");
const departmentSelect = document.getElementById("department");
const createButton = document.getElementById("create");
const tempBox = document.getElementById("temp-box");
const tempFor = document.getElementById("temp-for");
const tempCode = document.getElementById("temp-code");

let csrf = null;
let myId = null;
let busy = false;

document.getElementById("logout").addEventListener("click", logout);
document.getElementById("dismiss").addEventListener("click", clearTemporary);
document.getElementById("copy").addEventListener("click", copyTemporary);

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

function clearTemporary() {
  tempBox.hidden = true;
  tempCode.textContent = "";
  tempFor.textContent = "";
}

function showTemporary(email, password) {
  tempFor.textContent = `Temporary password for ${email}`;
  tempCode.textContent = password;
  tempBox.hidden = false;
  tempBox.scrollIntoView({ behavior: "smooth", block: "center" });
}

async function copyTemporary() {
  try {
    await navigator.clipboard.writeText(tempCode.textContent);
    say("Copied. Paste it into a private message to the person.");
  } catch {
    say("Could not copy automatically. Select the password and copy it by hand.");
  }
}

function setDisabled(disabled) {
  createButton.disabled = disabled;
  for (const button of list.querySelectorAll("button")) {
    button.disabled = disabled;
  }
}

function makeTag(text, className = "tag") {
  const tag = document.createElement("span");
  tag.className = className;
  tag.textContent = text;
  return tag;
}

function makeButton(text, className, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = text;
  button.addEventListener("click", onClick);
  return button;
}

async function act(url, { confirmText, success, temporary = false }) {
  if (busy) {
    return;
  }
  if (!window.confirm(confirmText)) {
    return;
  }
  busy = true;
  setDisabled(true);
  try {
    const result = await request("POST", url, { csrf });
    if (result.status === 401) {
      goTo("/staff/login.html");
      return;
    }
    if (!result.ok) {
      say(errorText(result, "Something went wrong. Please try again."));
      return;
    }
    if (temporary) {
      showTemporary(result.data.user.email, result.data.temporary_password);
    } else {
      clearTemporary();
    }
    say(success);
  } catch {
    say("Could not reach the server. Please try again.");
  } finally {
    busy = false;
    await loadStaff();
  }
}

function makeCard(person) {
  const card = document.createElement("li");
  card.className = "card";

  const title = document.createElement("h3");
  title.textContent = person.full_name;

  const email = document.createElement("p");
  email.className = "dept";
  email.textContent = person.email;

  const role = document.createElement("p");
  role.className = "small";
  role.textContent = `${person.role === "admin" ? "Admin" : "Staff"}, ${
    person.department ? person.department.name_en : "all departments"
  }`;

  const tags = document.createElement("div");
  tags.className = "tags";
  tags.append(person.is_active ? makeTag("Active") : makeTag("Deactivated", "tag tag-off"));
  if (person.is_locked) {
    tags.append(makeTag("Locked", "tag tag-off"));
  }
  if (person.must_change_password) {
    tags.append(makeTag("Temporary password not changed yet", "tag tag-required"));
  }

  const lastLogin = document.createElement("p");
  lastLogin.className = "small";
  lastLogin.textContent = person.last_login_at
    ? `Last login: ${formatTime(person.last_login_at)}`
    : "Has never logged in.";

  card.append(title, email, role, tags, lastLogin);

  if (person.id === myId) {
    const own = document.createElement("p");
    own.className = "small";
    own.textContent = "This is your account.";
    card.append(own);
    return card;
  }

  const actions = document.createElement("div");
  actions.className = "card-actions";
  const base = `/api/v1/admin/staff/${person.id}`;
  if (person.is_active) {
    actions.append(
      makeButton("Deactivate", "btn btn-secondary", () =>
        act(`${base}/deactivate`, {
          confirmText: `Deactivate ${person.full_name}? They will be logged out immediately.`,
          success: `${person.full_name} has been deactivated.`,
        }),
      ),
      makeButton("Reset password", "btn btn-secondary", () =>
        act(`${base}/reset-password`, {
          confirmText: `Reset the password for ${person.full_name}? They will be logged out and need the new temporary password.`,
          success: `A new temporary password was created for ${person.full_name}.`,
          temporary: true,
        }),
      ),
    );
  } else {
    actions.append(
      makeButton("Reactivate", "btn btn-secondary", () =>
        act(`${base}/reactivate`, {
          confirmText: `Reactivate ${person.full_name}?`,
          success: `${person.full_name} can log in again.`,
        }),
      ),
    );
  }
  card.append(actions);
  return card;
}

async function loadStaff() {
  try {
    const result = await request("GET", "/api/v1/admin/staff");
    if (result.status === 401) {
      goTo("/staff/login.html");
      return;
    }
    if (!result.ok) {
      throw new Error(`Server answered ${result.status}`);
    }
    list.replaceChildren(...result.data.map(makeCard));
  } catch {
    say("Could not load the staff list. Please reload the page.");
  }
}

async function loadDepartments() {
  const result = await request("GET", "/api/v1/admin/departments");
  if (!result.ok) {
    throw new Error(`Server answered ${result.status}`);
  }
  for (const department of result.data) {
    const option = document.createElement("option");
    option.value = String(department.id);
    option.textContent = department.name_en;
    departmentSelect.append(option);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) {
    return;
  }
  busy = true;
  setDisabled(true);
  try {
    const result = await request("POST", "/api/v1/admin/staff", {
      body: {
        full_name: nameInput.value,
        email: emailInput.value,
        department_id: Number(departmentSelect.value),
      },
      csrf,
    });
    if (result.status === 401) {
      goTo("/staff/login.html");
      return;
    }
    if (result.ok) {
      showTemporary(result.data.user.email, result.data.temporary_password);
      say(`Account created for ${result.data.user.full_name}.`);
      form.reset();
    } else if (result.status === 422) {
      say("Please check the name, the email address and the department.");
    } else {
      say(errorText(result, "Could not create the account. Please try again."));
    }
  } catch {
    say("Could not reach the server. Please try again.");
  } finally {
    busy = false;
    await loadStaff();
    createButton.disabled = false;
  }
});

(async () => {
  try {
    const me = await getMe();
    if (!me) {
      goTo("/staff/login.html");
      return;
    }
    if (me.user.must_change_password) {
      goTo("/staff/password.html");
      return;
    }
    if (me.user.role !== "admin") {
      goTo("/staff/dashboard.html");
      return;
    }
    csrf = me.csrf_token;
    myId = me.user.id;
    welcome.textContent = `Signed in as ${me.user.full_name} (admin).`;
    await loadDepartments();
    await loadStaff();
  } catch {
    say("Could not reach the server. Please reload the page.");
  }
})();