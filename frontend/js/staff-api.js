export async function request(method, url, { body, csrf } = {}) {
  const headers = {};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (csrf) {
    headers["X-CSRF-Token"] = csrf;
  }
  const response = await fetch(url, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: "same-origin",
  });
  let data = null;
  if (response.status !== 204) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }
  return { status: response.status, ok: response.ok, data };
}

export function errorText(result, fallback) {
  const detail = result.data?.detail;
  return typeof detail === "string" ? detail : fallback;
}

export async function getMe() {
  const result = await request("GET", "/api/v1/auth/me");
  return result.ok ? result.data : null;
}

export async function logout() {
  try {
    await request("POST", "/api/v1/auth/logout");
  } finally {
    window.location.href = "/staff/login.html";
  }
}