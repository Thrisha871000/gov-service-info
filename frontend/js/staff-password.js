import { errorText, getMe, logout, request } from "/js/staff-api.js";

const form = document.getElementById("password-form");
const current = document.getElementById("current");
const next = document.getElementById("next");
const repeat = document.getElementById("repeat");
const button = document.getElementById("submit");
const errorBox = document.getElementById("error");

let csrf = null;

document.getElementById("logout").addEventListener("click", logout);

(async () => {
  try {
    const me = await getMe();
    if (!me) {
      window.location.href = "/staff/login.html";
      return;
    }
    csrf = me.csrf_token;
  } catch {
    errorBox.textContent = "Could not reach the server. Please reload the page.";
  }
})();

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.textContent = "";

  if (next.value.length < 10) {
    errorBox.textContent = "The new password must be at least 10 characters long.";
    return;
  }
  if (next.value !== repeat.value) {
    errorBox.textContent = "The two new passwords do not match.";
    return;
  }
  if (!csrf) {
    errorBox.textContent = "Please reload the page and try again.";
    return;
  }

  button.disabled = true;
  try {
    const result = await request("POST", "/api/v1/auth/change-password", {
      body: { current_password: current.value, new_password: next.value },
      csrf,
    });
    if (result.ok) {
      window.location.href = "/staff/dashboard.html";
      return;
    }
    if (result.status === 401) {
      window.location.href = "/staff/login.html";
      return;
    }
    errorBox.textContent = errorText(result, "Could not change the password. Please try again.");
  } catch {
    errorBox.textContent = "Could not reach the server. Please try again.";
  } finally {
    button.disabled = false;
    current.value = "";
    next.value = "";
    repeat.value = "";
  }
});