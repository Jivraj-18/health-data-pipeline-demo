// Shared by both pages: talking to the backend, building elements, formatting.

export async function api(path, body) {
  const options = body === undefined ? {} : {
    method: "POST", body: JSON.stringify(body),
    headers: { "Content-Type": "application/json", "X-Demo-Panel": "1" },
  };
  let answer;
  try {
    answer = await fetch(path, options);
  } catch {
    throw { message: "The panel's backend isn't running.", fix: "Double-click \"Start demo panel.cmd\" again.", offline: true };
  }
  const data = await answer.json();
  if (!answer.ok) throw data.error;
  return data;
}

// h("p", { class: "soft" }, "text", otherElement). Text is never read as HTML.
export function h(tag, attributes = {}, ...children) {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
    else element.setAttribute(name, value === true ? "" : value);
  }
  element.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return element;
}

export const number = (n) => (n === null || n === undefined ? "–" : Math.round(n).toLocaleString("en-US"));
export const dollars = (n) => (n === null || n === undefined ? "–" : "$" + number(n));
export const plural = (n, word) => `${number(n)} ${word}${n === 1 ? "" : "s"}`;
export const clock = (text) => new Date(text).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
export const clockDate = (text) => new Date(text).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
export const size = (bytes) => (bytes < 1024 ? `${bytes} B` : bytes < 1048576 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / 1048576).toFixed(1)} MB`);
export const duration = (s) => (s === null || s === undefined ? "" : s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`);

export function table(headings, rows) {
  const cell = (tag, value, i) => h(tag, { class: headings[i].n ? "n" : null }, value ?? "–");
  return h("div", { class: "scroll" }, h("table", {},
    h("thead", {}, h("tr", {}, headings.map((x, i) => cell("th", x.text, i)))),
    h("tbody", {}, rows.map((row) => h("tr", { class: row.mark ? "person" : null }, (row.cells ?? row).map((v, i) => cell("td", v, i)))))));
}

export function steps(job) {
  const sign = { done: "✓", running: "…", failed: "✕" };
  return h("ul", { class: "steps" }, job.steps.map((s) => h("li", { class: s.status },
    h("span", { class: s.status === "done" ? "ok" : s.status === "failed" ? "no" : "" }, sign[s.status]),
    h("span", {}, s.text, s.note ? h("span", { class: "soft" }, ` (${s.note})`) : null),
    h("span", { class: "soft" }, duration(s.seconds)))));
}

// A problem in plain English, with whatever can be done about it.
export function problem(error, retry, act) {
  const fixes = { firewall: "Allow this computer", signin: "Sign in to Azure" };
  return h("div", { class: "problem", role: "alert" },
    h("strong", {}, error.message), h("span", {}, error.fix ?? ""),
    h("div", { class: "actions" },
      error.action && act ? h("button", { onclick: () => act(error.action) }, fixes[error.action]) : null,
      retry ? h("button", { onclick: retry }, "Retry") : null),
    error.detail ? h("details", {}, h("summary", {}, "Technical detail"), h("p", { class: "soft" }, error.detail)) : null);
}

export function activity(log) {
  if (!log.length) return h("p", { class: "soft" }, "Nothing yet. Each action you take is listed here with its result.");
  return table([{ text: "Time" }, { text: "Action" }, { text: "Result" }, { text: "Took", n: true }],
    log.map((x) => [clockDate(x.time), x.action, h("span", { class: x.ok ? "" : "no" }, x.result), duration(x.seconds)]));
}

// Replacing a button between pressing and releasing the mouse loses the click, so
// nothing is redrawn while the mouse is down. The next update catches up.
let mouseDown = false;
addEventListener("pointerdown", () => { mouseDown = true; }, true);
// By the time a click arrives the mouse is up, so its button may show "Starting..."
addEventListener("click", () => { mouseDown = false; }, true);
for (const end of ["pointerup", "pointercancel", "blur"]) addEventListener(end, () => setTimeout(() => { mouseDown = false; }, 50), true);

// Redraw an element only when what it shows has changed.
const drawn = new Map();
export function draw(id, model, build) {
  if (mouseDown) return;
  const text = JSON.stringify(model);
  if (drawn.get(id) === text) return;
  drawn.set(id, text);
  document.getElementById(id).replaceChildren(...[build()].flat().filter(Boolean));
}
