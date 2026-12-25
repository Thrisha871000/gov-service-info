const SUPPORTED = ["en", "kn"];
const STORAGE_KEY = "seva-language";

let english = {};
let messages = {};
let current = "en";

async function loadFile(code) {
  const response = await fetch(`/i18n/${code}.json`);
  if (!response.ok) {
    throw new Error(`Could not load the ${code} language file`);
  }
  return response.json();
}

function savedLanguage() {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    return SUPPORTED.includes(saved) ? saved : null;
  } catch {
    return null;
  }
}

function browserLanguage() {
  const languages = navigator.languages ?? [navigator.language ?? "en"];
  return languages.some((code) => code.toLowerCase().startsWith("kn")) ? "kn" : "en";
}

function lookup(key) {
  return messages[key] ?? english[key];
}

export function t(key) {
  return lookup(key) ?? key;
}

export function getLanguage() {
  return current;
}

export function applyTranslations(root = document) {
  document.documentElement.lang = current;
  for (const element of root.querySelectorAll("[data-i18n]")) {
    const text = lookup(element.dataset.i18n);
    if (text !== undefined) {
      element.textContent = text;
    }
  }
  for (const element of root.querySelectorAll("[data-i18n-placeholder]")) {
    const text = lookup(element.dataset.i18nPlaceholder);
    if (text !== undefined) {
      element.placeholder = text;
    }
  }
  for (const element of root.querySelectorAll("[data-i18n-label]")) {
    const text = lookup(element.dataset.i18nLabel);
    if (text !== undefined) {
      element.setAttribute("aria-label", text);
    }
  }
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.setAttribute("aria-pressed", String(button.dataset.lang === current));
  }
}

async function loadMessages(code) {
  try {
    english = await loadFile("en");
    messages = code === "en" ? english : await loadFile(code);
  } catch (error) {
    console.error(error);
    messages = english;
  }
}

export async function setLanguage(code) {
  if (!SUPPORTED.includes(code)) {
    return;
  }
  current = code;
  try {
    window.localStorage.setItem(STORAGE_KEY, code);
  } catch {
    // Saving the choice is optional. The page still works without it.
  }
  await loadMessages(code);
  applyTranslations();
  document.dispatchEvent(new CustomEvent("languagechange", { detail: code }));
}

export async function initLanguage() {
  current = savedLanguage() ?? browserLanguage();
  await loadMessages(current);
  applyTranslations();
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.addEventListener("click", () => setLanguage(button.dataset.lang));
  }
}