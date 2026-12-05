import { errorText, getMe, request } from "/js/staff-api.js";

const form = document.getElementById("login-form");
const email = document.getElementById("email");
const password = document.getElementById("password");
const button = document.getElementById("submit");
const errorBox = document.getElementById("error");

function go(user) {
  window.location.href = user.must_change_password
    ? "/staff/password.html"
    : "/staff/dashboard.html";
}

(async () => {
  try {
    const me = await getMe();
    if (me) {
      go(me.user);
    }
  } catch {
    // Not reachable or not logged in: stay on the login page.
  }
})();

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.textContent = "";
  button.disabled = true;
  try {
    const result = await request("POST", "/api/v1/auth/login", {
      body: { email: email.value.trim(), password: password.value },
    });
    if (result.ok) {
      go(result.data.user);
      return;
    }
    errorBox.textContent =
      result.status === 422
        ? "Please enter a valid email and password."
        : errorText(result, "Could not log in. Please try again.");
  } catch {
    errorBox.textContent = "Could not reach the server. Please try again.";
  } finally {
    button.disabled = false;
    password.value = "";
  }
});