import { activity, api, draw, duration, h, problem, steps } from "/panel.js";

const $ = (id) => document.getElementById(id);
let pageError = null, plan = null;

async function act(path, body = {}) {
  pageError = null;
  try { await api(path, body); } catch (error) { pageError = error; }
  await update();
}

async function update() {
  let state;
  try {
    [state, plan] = [await api("/api/state"), await api("/api/rebuild")];
  } catch (error) {
    $("job").replaceChildren(problem(error));
    return false;
  }
  const job = state.job, running = job?.status === "running";
  $("restore").disabled = $("rebuild").disabled = running;
  $("rebuild").textContent = plan.unfinished ? "Carry on rebuilding" : "Rebuild everything";
  draw("job", [job, pageError], () => h("div", { class: "data" },
    pageError ? problem(pageError) : null,
    job && ["restore", "rebuild", "fix"].includes(job.kind) ? h("section", { class: "card" },
      h("header", {}, h("h2", {}, job.title), h("span", { class: `status ${job.status}` }, job.status === "running" ? duration(job.seconds) : job.result ?? "Stopped")),
      steps(job), job.error ? problem(job.error, null, (action) => act("/api/fix", { action })) : null) : null));
  draw("plan", plan, () => [
    h("p", {}, "For emergencies only. Not part of the demo."),
    h("ul", { class: "steps" }, plan.steps.map((s) => h("li", {}, h("span", { class: "ok" }, s.done && plan.unfinished ? "✓" : ""), h("span", {}, s.text), ""))),
    h("div", {}, h("h3", {}, "What is kept"), h("ul", {}, plan.kept.map((k) => h("li", {}, k)))),
  ]);
  draw("activity", state.log, () => activity(state.log));
  return running;
}

async function loop() { setTimeout(loop, (await update()) ? 1500 : 5000); }

document.querySelectorAll("[data-close]").forEach((b) => { b.onclick = () => b.closest("dialog").close(); });
$("restore").onclick = () => $("confirm-restore").showModal();
$("restore-go").onclick = () => { $("confirm-restore").close(); act("/api/restore"); };
$("rebuild").onclick = () => {
  $("word").value = ""; $("rebuild-go").disabled = true; $("restart").checked = false;
  $("again").hidden = !plan?.unfinished;
  $("confirm-rebuild").showModal();
};
$("word").oninput = () => { $("rebuild-go").disabled = $("word").value.trim() !== "rebuild"; };
$("rebuild-go").onclick = () => { $("confirm-rebuild").close(); act("/api/rebuild", { confirm: $("word").value.trim(), restart: $("restart").checked }); };
loop();
