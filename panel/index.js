import { activity, api, clock, clockDate, dollars, draw, duration, h, number, plural, problem, size, steps, table } from "/panel.js";

const STAGES = [
  { n: 1, name: "Source systems", short: "Source systems", say: [
    "These are two separate businesses: hospitals and a health insurer. Each keeps its own database.",
    "The hospital knows why someone came in. The insurer knows what it paid. Neither can see the other.",
    "Katherine Jones at the hospital is Kathy Jones at the insurer. Same person, different codes.",
    "The pipeline only ever reads from these systems. It never changes them."] },
  { n: 2, name: "Copy with Data Factory", short: "Copy", button: "Copy all tables", busy: "Copying", job: "copy", path: "/api/copy", say: [
    "Data Factory is empty. This one click builds the pipeline first: how to sign in, what to read and what to write.",
    "It's written as code, so the same pipeline can be built again anywhere, exactly the same way.",
    "Azure Data Factory is the courier. It collects all six tables from both systems at once.",
    "It signs in with a read-only identity, so it can't change the source, and there's no password to leak.",
    "For each table it copies every row, then saves the row count, so we can prove later that nothing was lost.",
    "Every copy is logged with its rows, time and result. An auditor can see exactly what moved and when.",
    "The copy takes about a minute. Most of that is Azure starting up, not the size of the data."] },
  { n: 3, name: "Land in Blob Storage", short: "Land", say: [
    "The copies arrive here as files, one for each table, named with the date and time.",
    "It's a staging area. If anything goes wrong later, we reload from here without touching the source again.",
    "The small files are the saved row counts."] },
  { n: 4, name: "Load into Snowflake", short: "Load", button: "Load the files", busy: "Loading", job: "load", path: "/api/load", say: [
    "Snowflake starts with nothing. This creates the database, a table for each source table, and a loader for each.",
    "Snowflake reads the files directly from Azure. The data doesn't pass through this laptop.",
    "This first layer is called bronze. It keeps the data exactly as it arrived, mistakes included.",
    "The green ticks compare the count at the source with the count in Snowflake.",
    "Snowflake remembers every file it has loaded, so loading twice can't create duplicates.",
    "This takes about a minute: building the tables, then starting brand-new loaders. In live mode, new files load in seconds."] },
  { n: 5, name: "Clean and match", short: "Clean and match", button: "Clean and match", again: "Run again", busy: "Working", job: "build", path: "/api/build", say: [
    "This creates two more layers. Silver is the cleaned data, and gold holds the answers.",
    "Bad rows are set aside with the reason, never deleted.",
    "People are matched automatically only when their name, birth date and ZIP code all agree.",
    "Near matches, like Katherine and Kathy, wait for a person to decide. The computer suggests, a person approves.",
    "After approving in the review app, run this again and watch the numbers rise."] },
  { n: 6, name: "Answer", short: "Answer", say: [
    "This is the question neither system could answer alone.",
    "The reason for the stay comes from the hospital. The amount paid comes from the insurer.",
    "Average paid covers paid stays only. The denial rate sits next to it, so nothing is hidden.",
    "The dashboard's second page shows how far you can trust these numbers."] },
];

let state = null, links = {}, code = {}, openCode = new Set(), lastRefresh = 0, minutes = 30, pageError = null, version = null, pressed = null, cardError = null;

const fact = (name) => state.facts[name]?.data;
const job = () => state.job;
const jobIs = (kind) => (job()?.kind === kind ? job() : null);
const running = () => job()?.status === "running";

// CARD is the stage whose button was pressed, so any error appears right there
async function act(path, body = {}, card = null) {
  pageError = cardError = null;
  pressed = card;
  if (state) redraw();
  try {
    await api(path, body);
  } catch (error) {
    if (card) cardError = { card, error };
    else pageError = error;
  }
  pressed = null;
  await update();
}
const fix = (action) => act("/api/fix", { action });

// --- What each vessel and card shows ----------------------------------------

function amount(n) {
  if (n === 1) return fact("sources") && number(fact("sources").databases.flatMap((d) => d.tables).reduce((a, t) => a + t.rows, 0));
  if (n === 2) return fact("copy")?.run && number(fact("copy").run.tables.reduce((a, t) => a + (t.rows ?? 0), 0));
  if (n === 3) return fact("files")?.files.length ? number(fact("files").files.length) : null;
  if (n === 4) return number(fact("snowflake")?.load.reduce((a, t) => a + t.total, 0) || null);
  if (n === 5) return number((fact("snowflake")?.silver.exact ?? 0) + (fact("snowflake")?.silver.reviewed ?? 0) || null);
  const paid = fact("snowflake")?.gold.headline?.total_paid;
  return paid ? `$${(paid / 1e6).toFixed(2)}M` : null;
}
const UNITS = ["rows", "rows copied", "files", "rows loaded", "people matched", "paid for pneumonia"];

const figure = (value, label, big) => h("div", { class: big ? "figure big" : "figure" }, h("b", {}, value), h("span", {}, label));
const link = (name, text) => (links[name] ? h("a", { href: links[name], target: "_blank", rel: "noopener noreferrer" }, text) : null);
const empty = (text) => h("p", { class: "soft" }, text);

const BODY = {
  1: () => {
    const data = fact("sources");
    if (!data) return empty("Reading the source databases. If they were asleep, this takes about a minute.");
    const titles = { hospital: "Hospital system", insurance: "Insurance system" };
    return [h("div", { class: "pair" }, data.databases.map((d) => h("div", {},
      h("h3", {}, titles[d.system]),
      table([{ text: "Table" }, { text: "Rows", n: true }], d.tables.map((t) => [t.table, number(t.rows)])),
      table([{ text: "Code" }, { text: "Name" }, { text: "Born" }, { text: "ZIP" }], d.sample.map((p) => ({
        mark: p.last_name === "Jones" && p.zip_code === "00001",
        cells: [p.code, `${p.first_name} ${p.last_name}`, p.birth_date, p.zip_code] })))))),
    data.original ? null : h("p", { class: "soft" }, "Live activity has changed this data since the start.")];
  },
  2: () => {
    const run = fact("copy")?.run, pieces = fact("factory")?.pieces ?? [];
    if (!run && !state.prepared_at) return empty("Prepare the demo first.");
    if (!run) {
      if (jobIs("copy")?.status === "running") return null;
      return empty(pieces.some((x) => x.exists) ? "The pipeline is built. No runs yet." : "Data Factory is empty. There is no pipeline yet.");
    }
    return [table([{ text: "Table" }, { text: "Status" }, { text: "Rows copied", n: true }, { text: "Time", n: true }],
      run.tables.map((t) => [t.table, t.status, number(t.rows), duration(t.seconds)])),
    h("p", { class: "soft" }, `Run started ${clock(run.start)}${run.status === "Succeeded" ? `, took ${duration(run.seconds)}` : ""}. `
      + `To see only this demo in the portal, filter Pipeline runs to pl_full_copy and a custom time from ${clockDate(state.prepared_at)}.`)];
  },
  3: () => {
    const files = fact("files")?.files ?? [];
    if (!files.length) return empty("Empty. Files appear here when the copy finishes.");
    const newest = [...files].sort((a, b) => b.time.localeCompare(a.time)).slice(0, 14);
    return [table([{ text: "Folder" }, { text: "File" }, { text: "Size", n: true }, { text: "Arrived", n: true }],
      newest.map((f) => { const at = f.name.lastIndexOf("/"); return [f.name.slice(0, at), f.name.slice(at + 1), size(f.bytes), clock(f.time)]; })),
    files.length > newest.length ? empty(`The newest ${newest.length} of ${files.length} files.`) : null];
  },
  4: () => {
    const load = fact("snowflake")?.load;
    if (!load?.some((t) => t.total)) {
      const waiting = state.progress.waiting_files.length;
      return empty((fact("snowflake")?.exists.bronze ? "The tables are built and empty." : "There is no demo database in Snowflake yet.")
        + (waiting ? ` ${plural(waiting, "file")} waiting to load.` : ""));
    }
    const extra = load.some((t) => t.source !== null && t.total > t.loaded);
    return [table([{ text: "Table" }, { text: "At the source", n: true }, { text: "In Snowflake", n: true }, { text: "" }, ...(extra ? [{ text: "With live updates", n: true }] : [])],
      load.map((t) => [t.table, number(t.source), number(t.loaded),
        t.source === null ? "" : t.source === t.loaded ? h("span", { class: "ok" }, "✓ Match") : h("span", { class: "no" }, "✕ Not yet"),
        ...(extra ? [number(t.total)] : [])]))];
  },
  5: () => {
    const s = fact("snowflake")?.silver;
    if (!s?.claims) return empty("Nothing is built yet.");
    return [h("div", { class: "figures" }, figure(number(s.exact), "matched automatically"), figure(number(s.reviewed), "approved by a person"),
      figure(number(s.pending), "suggestions to review"), figure(number(s.linked), "claims linked to a visit"), figure(number(s.waiting), "claims waiting for review")),
    h("h3", {}, "Rows set aside"),
    s.rejected.length ? table([{ text: "Table" }, { text: "Reason" }, { text: "Rows", n: true }], s.rejected.map((r) => [r.table_name, r.reason, number(r.n)])) : empty("None."),
    h("p", { class: s.balanced ? "ok" : "no" }, s.balanced ? "✓ Every row is accounted for" : "✕ Some rows are unaccounted for")];
  },
  6: () => {
    const gold = fact("snowflake")?.gold, g = gold?.headline;
    if (!g) return empty("No data yet.");
    return [h("h3", {}, "What do members' pneumonia stays cost?"),
      h("div", { class: "figures" }, figure(number(g.stays), "inpatient stays", true), figure(dollars(g.total_paid), "total paid", true)),
      h("div", { class: "figures" }, figure(dollars(g.average_paid), "average paid per paid stay"),
        figure(g.denial_rate === null ? "–" : `${(g.denial_rate * 100).toFixed(1)}%`, "denial rate"),
        figure(g.average_nights === null ? "–" : g.average_nights.toFixed(1), "average nights")),
      h("p", {}, gold.may_be_added ? `Up to ${plural(gold.may_be_added, "more stay")} may be added once people are reviewed.` : "No more stays are waiting for review."),
      gold.as_of ? h("p", { class: "soft" }, `Data as of ${clock(gold.as_of)}`) : null];
  },
};

const LINKS = {
  1: () => [link("hospital_db", "Open the hospital database"), link("insurance_db", "Open the insurance database")],
  2: () => [link("author", "Open the pipeline in Data Factory"), link("run", "Open this run"), link("monitor", "Open the Monitor screen")],
  3: () => [link("files", "Open the files in Azure")],
  4: () => [link("databases", "Open the databases in Snowflake"), fact("snowflake")?.exists.bronze ? link("bronze", "Open the bronze tables") : null],
  5: () => [link("review_app", "Open the review app"), link("silver", "Open the silver tables")],
  6: () => [link("dashboard", "Open the dashboard")],
};
const NEEDS = { 1: ["sources"], 2: ["factory", "copy"], 3: ["files"], 4: ["snowflake"], 5: ["snowflake"], 6: ["snowflake"] };

async function toggleCode(n, details) {
  details.open ? openCode.add(n) : openCode.delete(n);
  if (details.open && !code[n]) {
    code[n] = (await api(`/api/code/${n}`)).parts;
    details.append(...codeParts(n));
  }
}
const codeParts = (n) => (code[n] ?? []).flatMap((p) => [h("p", {}, `${p.title}, from `, h("strong", {}, p.file), p.line > 1 ? `, line ${p.line}` : ""), h("pre", { tabindex: "0" }, p.text)]);

function waitingFor(n) {
  if (!state.prepared_at) return "Waiting for Prepare demo";
  if (running()) return "Waiting";
  const next = state.stages.find((x) => x.stage > 1 && x.status !== "done")?.stage ?? n;
  return next < n ? `Waiting for stage ${next}` : "Waiting";
}

function drawCard(s) {
  const st = state.stages[s.n - 1], own = s.job && jobIs(s.job), starting = pressed === s.n;
  const failed = cardError?.card === s.n ? cardError.error : null, press = () => act(s.path, {}, s.n);
  const troubles = NEEDS[s.n].map((x) => state.facts[x]).filter((f) => f && !f.ok).map((f) => f.error);
  const turn = st.status === "waiting" && !st.enabled && !own && !failed && s.n > 1;
  const model = [st, own, troubles, NEEDS[s.n].map(fact), state.prepared_at, state.progress.waiting_files.length, links, running(), starting, failed];
  draw(`stage-${s.n}`, model, () => {
    document.getElementById(`stage-${s.n}`).className = turn ? "card waiting-turn" : "card";
    const label = { waiting: starting ? "Starting" : st.enabled ? "Ready" : waitingFor(s.n), running: s.busy ?? "Running", done: s.n === 1 ? "Already full" : "Done" }[st.status];
    const details = h("details", { open: openCode.has(s.n) }, h("summary", {}, "Show the code"), codeParts(s.n));
    details.addEventListener("toggle", () => toggleCode(s.n, details));
    return [
      h("header", {}, h("h2", {}, `${s.n}. ${s.name}`), h("span", { class: `status ${st.status}` }, label),
        s.button ? h("button", { class: st.enabled && st.status !== "done" ? "main" : null, disabled: !st.enabled || starting, onclick: press },
          starting ? "Starting..." : st.status === "running" ? s.busy : st.status === "done" && s.again ? s.again : s.button) : null),
      h("div", { class: "split" },
        h("div", { class: "data" },
          own?.status === "running" ? steps(own) : null,
          failed ? problem(failed, press, fix) : null,
          own?.status === "failed" && !failed ? problem(own.error, press, fix) : null,
          own ? null : troubles.map((e) => problem(e, () => act("/api/refresh", { only: NEEDS[s.n] }), fix)),
          BODY[s.n]()),
        h("aside", { class: "say" }, h("h3", {}, "What to say"), h("ul", {}, s.say.map((x) => h("li", {}, x))))),
      details, h("div", { class: "links" }, LINKS[s.n]())];
  });
}

function drawVessels() {
  const model = STAGES.map((s) => [state.stages[s.n - 1].status, amount(s.n)]);
  draw("vessels", model, () => STAGES.map((s, i) => h("a", { class: `vessel ${model[i][0]}`, href: `#stage-${s.n}`, title: UNITS[i] },
    h("span", { class: "tank" }, h("span", { class: "fluid" }), h("span", { class: "amount" }, model[i][1] && model[i][1] !== "–" ? model[i][1] : "")),
    h("span", { class: "name" }, s.short))));
}

function drawLive() {
  const live = fact("live"), own = jobIs("live"), can = state.progress.built && !running(), gold = fact("snowflake")?.gold;
  const active = live && (live.on || live.generator.enabled || live.trigger.started);
  const ended = active && !live.on;
  draw("live", [live, own, can, gold?.as_of, state.facts.live?.ok, running()], () => {
    const choose = h("select", { "aria-label": "How long", onchange: (e) => { minutes = Number(e.target.value); } },
      [15, 30, 60, 90, 120].map((m) => h("option", { value: m, selected: m === minutes }, `${m} minutes`)));
    return [
      h("header", {}, h("h2", {}, "Live mode"),
        h("span", { class: `status ${live?.on ? "running" : "waiting"}` }, live?.on ? "On" : ended ? "Time limit reached" : "Off"),
        active ? h("button", { class: "main", disabled: running(), onclick: () => act("/api/live", { on: false }) }, ended ? "Finish live mode" : "Turn live mode off")
          : [h("label", {}, "Stop after", choose), h("button", { disabled: !can, onclick: () => act("/api/live", { on: true, minutes }) }, "Turn live mode on")]),
      h("div", { class: "split" }, h("div", { class: "data" },
        own?.status === "running" ? steps(own) : null,
        own?.status === "failed" ? problem(own.error, () => act("/api/live", active ? { on: false } : { on: true, minutes }), fix) : null,
        active ? [h("div", { class: "figures" }, figure(gold?.as_of ? clock(gold.as_of) : "–", "data as of", true),
          figure(live.generator.until && live.generator.on ? clock(live.generator.until) : "Stopped", "new activity stops")),
        empty("The numbers above refresh every 30 seconds.")]
          : empty(state.progress.built ? "New activity in the source systems will flow through every stage by itself." : "Available after stage 5.")),
      h("aside", { class: "say" }, h("h3", {}, "What to say"), h("ul", {}, [
        "Until now I clicked each step. From here nobody clicks anything.",
        "Every 5 minutes, only the rows that changed are copied. Then Snowflake loads them and cleans them by itself.",
        "A change in the hospital takes about 5 minutes to reach the dashboard.",
        "It turns itself off, so a forgotten demo doesn't run up a bill."].map((x) => h("li", {}, x)))))];
  });
}

function drawNotice() {
  const own = ["prepare", "check", "fix", "restore", "rebuild"].map(jobIs).find(Boolean), list = state.checklist;
  draw("notice", [own, list, pageError, state.prepared_at], () => {
    const parts = [];
    if (pageError) parts.push(problem(pageError, null, fix));
    if (own?.status === "running") parts.push(h("section", { class: "card" }, h("header", {}, h("h2", {}, own.title), h("span", { class: "status running" }, duration(own.seconds))), steps(own)));
    if (own?.status === "failed") {
      const again = { prepare: () => act("/api/prepare", { restore: document.getElementById("restore").checked }), check: () => act("/api/check") }[own.kind];
      parts.push(h("section", { class: "card" }, h("header", {}, h("h2", {}, own.title)), problem(own.error, again, fix)));
    }
    if (list && own?.status === "done" && ["prepare", "check"].includes(own.kind)) {
      parts.push(h("section", { class: "card" },
        h("header", {}, h("h2", {}, list.ready ? "Ready for demo" : "Not ready yet"), h("span", { class: "soft" }, `Checked at ${clock(list.time)}`)),
        h("ul", { class: "checks" }, list.items.map((c) => h("li", {}, h("span", { class: c.ok ? "ok" : "no" }, c.ok ? "✓" : "✕"),
          h("span", {}, c.text, c.fix ? h("span", { class: "no" }, `. ${c.fix}`) : null),
          c.action ? h("button", { onclick: () => fix(c.action) }, c.action === "firewall" ? "Allow this computer" : "Sign in to Azure") : null)))));
    }
    if (!state.prepared_at && !own) parts.push(h("section", { class: "card" }, h("h2", {}, "Start with Prepare demo"), h("p", {}, "It removes everything after the source systems, so you can build and fill each stage live.")));
    return h("div", { class: "data" }, parts);
  });
}

// --- Keeping up to date ------------------------------------------------------

async function update() {
  try {
    state = await api("/api/state");
    version ??= state.version;
    if (state.version !== version) return location.reload();
    if (pageError?.offline) pageError = null;
  } catch (error) {
    if (state) { pageError = error; drawNotice(); }
    else document.getElementById("notice").replaceChildren(problem(error));
    return;
  }
  document.getElementById("prepared").textContent = state.prepared_at ? `Prepared ${clockDate(state.prepared_at)}` : "";
  for (const id of ["refresh", "check", "prepare"]) document.getElementById(id).disabled = running() || (id === "refresh" && state.refreshing);
  redraw();
}

function redraw() {
  drawNotice();
  drawVessels();
  STAGES.forEach(drawCard);
  drawLive();
  draw("activity", state.log, () => activity(state.log));
}

async function loadLinks() {
  try { links = await api("/api/links"); } catch { /* the cards still work without links */ }
}

async function loop() {
  await update();
  if (state) {
    const live = fact("live");
    // Reading the systems costs money, so only live mode does it by itself
    if (live?.on && !running() && !document.hidden && Date.now() - lastRefresh > 30000) {
      lastRefresh = Date.now();
      api("/api/refresh", {}).catch(() => {});
    }
    const run = fact("copy")?.run?.id;
    if (!links.monitor || (run && !links.run?.includes(run))) { await loadLinks(); await update(); }
  }
  setTimeout(loop, running() || state?.refreshing ? 1500 : 5000);
}

document.getElementById("refresh").onclick = () => act("/api/refresh");
document.getElementById("check").onclick = () => act("/api/check");
const dialog = document.getElementById("confirm");
document.getElementById("prepare").onclick = () => { document.getElementById("restore").checked = true; dialog.showModal(); };
document.getElementById("cancel").onclick = () => dialog.close();
document.getElementById("go").onclick = () => { dialog.close(); scrollTo(0, 0); act("/api/prepare", { restore: document.getElementById("restore").checked }); };

api("/api/refresh", {}).catch(() => {});
loadLinks().then(update);
loop();
