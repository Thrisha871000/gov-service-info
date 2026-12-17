export const SEVERITY = {
  closure: { label: "Closure", css: "notice-closure" },
  warning: { label: "Warning", css: "notice-warning" },
  info: { label: "Information", css: "notice-info" },
};

function formatTime(isoText) {
  return new Date(isoText).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

export function makeNoticeCard(notice) {
  const level = SEVERITY[notice.severity] ?? SEVERITY.info;

  const card = document.createElement("li");
  card.className = `notice ${level.css}`;

  const tag = document.createElement("span");
  tag.className = "notice-tag";
  tag.textContent = level.label;

  const title = document.createElement("h3");
  title.textContent = notice.title_en;

  const body = document.createElement("p");
  body.textContent = notice.body_en;

  const meta = document.createElement("p");
  meta.className = "notice-meta";
  const where = notice.service_name_en
    ? `${notice.department.name_en}, ${notice.service_name_en}`
    : notice.department.name_en;
  meta.textContent = `${where}. Shown until ${formatTime(notice.expires_at)}.`;

  card.append(tag, title, body, meta);
  return card;
}

export async function loadNotices(url, section, list, message) {
  try {
    const response = await fetch(url);
    if (!response.ok) {
      throw new Error(`Server answered ${response.status}`);
    }
    const notices = await response.json();
    list.replaceChildren(...notices.map(makeNoticeCard));
    message.textContent = "";
    section.hidden = notices.length === 0;
  } catch (error) {
    message.textContent = "Could not load notices. Please reload the page.";
    section.hidden = false;
    console.error(error);
  }
}