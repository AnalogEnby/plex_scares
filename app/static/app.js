"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  if (!r.ok) {
    let msg = `HTTP ${r.status}`;
    try { msg = (await r.json()).detail || msg; } catch {}
    throw new Error(msg);
  }
  const ct = r.headers.get("content-type") || "";
  return ct.includes("json") ? r.json() : r.text();
}

let snackTimer;
function snack(msg) {
  const el = $("#snackbar");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(snackTimer);
  snackTimer = setTimeout(() => el.classList.remove("show"), 4000);
}

const state = { libraries: [], library: null, movies: [], filterAvail: false, filterTodo: false, query: "", settings: null, detail: null };
const thumbUrl = (p, w = 300, h = 450) => p ? `/api/thumb?w=${w}&h=${h}&path=${encodeURIComponent(p)}` : "";
const fmtOffset = (v) => `${v > 0 ? "+" : ""}${Number(v).toFixed(1)}`;

/* ---------------------------------------------------------------- navigation */
function showView(name) {
  $$(".view").forEach((v) => (v.hidden = v.id !== `view-${name}`));
  $$("[data-view]").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  if (name === "settings") loadSettings();
  history.replaceState(null, "", name === "library" ? "#" : `#${name}`);
}
$$("[data-view]").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));

/* ---------------------------------------------------------------- library */
async function loadLibraries() {
  const st = $("#library-state");
  try {
    state.libraries = await api("/api/libraries");
  } catch (e) {
    // don't leave movies of another media server on screen
    state.libraries = [];
    state.movies = [];
    $("#library-chips").innerHTML = $("#grid").innerHTML = $("#movie-count").textContent = "";
    st.hidden = false;
    st.innerHTML = `<span class="ms">link_off</span><p class="title-medium">${esc(t("lib.no_plex"))}</p><p class="body-medium">${esc(e.message)}</p>
      <button class="btn tonal" onclick="showView('settings')"><span class="ms">settings</span>${esc(t("lib.open_settings"))}</button>`;
    return;
  }
  if (!state.libraries.length) {
    st.hidden = false;
    st.innerHTML = `<span class="ms">video_library</span><p class="title-medium">${esc(t("lib.no_library"))}</p>`;
    return;
  }
  const chips = $("#library-chips");
  chips.innerHTML = state.libraries.map((l) => `<button class="chip" role="tab" data-key="${esc(l.key)}" aria-selected="false">${esc(l.title)}</button>`).join("");
  $$(".chip", chips).forEach((c) => c.addEventListener("click", () => selectLibrary(c.dataset.key)));
  selectLibrary(localStorage.getItem("library") || state.libraries[0].key);
}

async function selectLibrary(key) {
  if (!state.libraries.some((l) => l.key === key)) key = state.libraries[0].key;
  state.library = key;
  localStorage.setItem("library", key);
  $$("#library-chips .chip").forEach((c) => c.setAttribute("aria-selected", c.dataset.key === key));
  $("#library-state").hidden = true;
  $("#grid").innerHTML = Array.from({ length: 18 }, () => `<div class="skeleton"></div>`).join("");
  try {
    state.movies = await api(`/api/libraries/${encodeURIComponent(key)}/movies`);
  } catch (e) {
    $("#grid").innerHTML = "";
    $("#library-state").hidden = false;
    $("#library-state").innerHTML = `<span class="ms">error</span><p>${esc(e.message)}</p>`;
    return;
  }
  renderGrid();
}

function renderGrid() {
  const q = state.query.trim().toLowerCase();
  const list = state.movies
    .filter((m) => !q || (m.title || "").toLowerCase().includes(q) || String(m.year || "").includes(q))
    .filter((m) => !state.filterAvail || m.has_jumpscares)
    .filter((m) => !state.filterTodo || !m.generated)
    .sort((a, b) => (b.has_jumpscares === true) - (a.has_jumpscares === true) || (a.title || "").localeCompare(b.title || "", LANG));
  $("#movie-count").textContent = t(list.length === 1 ? "lib.count_one" : "lib.count", { n: list.length });
  const st = $("#library-state");
  st.hidden = list.length > 0;
  if (!list.length && state.movies.length) st.innerHTML = `<span class="ms">search_off</span><p class="title-medium">${esc(t("lib.none"))}</p>`;
  $("#grid").innerHTML = list.map((m) => {
    let flag = "";
    if (m.generated) flag = `<span class="flag done" title="${esc(t("flag.done"))}"><span class="ms">task_alt</span></span>`;
    else if (m.has_jumpscares) flag = `<span class="flag ok" title="${esc(t("flag.ok"))}"><span class="ms">bolt</span></span>`;
    return `<button class="movie ${m.has_jumpscares === false ? "unavailable" : ""}" data-key="${esc(m.rating_key)}">
      <img class="poster" loading="lazy" src="${thumbUrl(m.thumb)}" alt="">
      ${flag}
      <div class="meta"><div class="t">${esc(m.title)}</div><div class="y">${esc(m.year || "")}</div></div>
    </button>`;
  }).join("");
  $$("#grid .movie").forEach((b) => b.addEventListener("click", () => openDetail(b.dataset.key)));
}

$("#search").addEventListener("input", (e) => { state.query = e.target.value; renderGrid(); });
for (const [id, key] of [["#filter-available", "filterAvail"], ["#filter-todo", "filterTodo"]]) {
  $(id).addEventListener("click", (e) => {
    state[key] = !state[key];
    e.currentTarget.setAttribute("aria-pressed", state[key]);
    renderGrid();
  });
}

/* ---------------------------------------------------------------- detail */
const dlg = $("#detail");
$("#detail-close").addEventListener("click", () => dlg.close());
dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });

function fmtDuration(ms) {
  if (!ms) return "";
  const m = Math.round(ms / 60000);
  return t("dur", { h: Math.floor(m / 60), m: m % 60 });
}
const tcToSec = (tc) => tc.split(":").reduce((a, v) => a * 60 + Number(v), 0);

async function openDetail(key, tmdbOverride) {
  const base = state.movies.find((m) => String(m.rating_key) === String(key)) || {};
  $("#detail-title").textContent = base.title || "";
  $("#detail-meta").textContent = base.year || "";
  $("#detail-poster").src = thumbUrl(base.thumb, 240, 360);
  $("#detail-art").style.backgroundImage = base.art ? `url("${thumbUrl(base.art, 1280, 720)}")` : "none";
  $("#detail-badges").innerHTML = "";
  $("#detail-body").innerHTML = `<div class="progress"><div class="linear"></div><p class="body-medium muted">${esc(t("det.loading"))}</p></div>`;
  if (!dlg.open) dlg.showModal();
  let m;
  try {
    m = await api(`/api/movies/${encodeURIComponent(key)}${tmdbOverride ? `?tmdb=${tmdbOverride}` : ""}`);
  } catch (e) {
    $("#detail-body").innerHTML = `<div class="result err"><span class="ms">error</span><div>${esc(e.message)}</div></div>`;
    return;
  }
  state.detail = m;
  renderDetail(m, tmdbOverride);
}

function renderDetail(m, tmdbOverride) {
  $("#detail-meta").textContent = [m.year, fmtDuration(m.duration)].filter(Boolean).join(" · ");
  const data = m.jumpscare_data;
  const scares = data?.jumpscares || [];
  const majors = scares.filter((s) => s.severity === "major").length;
  const badges = [];
  if (data) {
    badges.push(`<span class="badge major"><span class="ms">bolt</span>${esc(t("det.major", { n: majors }))}</span>`);
    badges.push(`<span class="badge"><span class="ms">notifications</span>${esc(t("det.minor", { n: scares.length - majors }))}</span>`);
  }
  if (m.generated) badges.push(`<span class="badge"><span class="ms">task_alt</span>${esc(t("det.created"))}</span>`);
  $("#detail-badges").innerHTML = badges.join("");

  let html = "";
  if (!data) {
    html += `<div class="result err"><span class="ms">help</span><div>${esc(m.jumpscare_error || "")}<br>${esc(t("det.no_data"))}</div></div>`;
  } else {
    const total = Math.max((m.duration || 0) / 1000, ...scares.map((s) => tcToSec(s.t) + 60));
    html += `<div class="section"><p class="section-title">${esc(t("det.when"))}</p>
      <div class="timeline">${scares.map((s) => `<i class="${s.severity === "major" ? "major" : ""}" style="left:${(tcToSec(s.t) / total) * 100}%"></i>`).join("")}</div>
      <div class="timeline-legend"><span>0:00</span><a href="${esc(data.url)}" target="_blank" rel="noopener" class="btn text" style="height:auto">${esc(data.source_name || "whenjumpscare.com")} <span class="ms" style="font-size:16px;margin:0">open_in_new</span></a><span>${fmtDuration(total * 1000)}</span></div>
      <details><summary>${esc(t("det.show_all"))}<span class="ms">expand_more</span></summary>
        <ul class="list-scares">${scares.map((s) => `<li><span class="tc">${esc(s.t)}</span><span class="sev ${s.severity}">${esc(t(s.severity === "major" ? "det.sev_major" : "det.sev_minor"))}</span><span>${esc(s.desc)}</span></li>`).join("")}</ul>
      </details></div>`;
  }

  const autoDefault = state.settings ? state.settings.auto_offset !== false : true;
  if (m.language_mode === "per_movie") {
    html += `<div class="section"><div class="field select"><select id="opt-lang">${langOptions(m.language)}</select><label>${esc(t("det.language"))}</label></div></div>`;
  }
  html += `<div class="section inline-fields">
      <div class="field with-action"><input id="opt-offset" type="number" step="0.1" value="${m.generated?.offset || 0}" placeholder=" "><label>${esc(t("det.offset"))}</label>
        <button class="btn text" id="detect" type="button" ${data && m.local_path ? "" : "disabled"}><span class="ms">graphic_eq</span><span>${esc(t("det.detect"))}</span></button>
        <p class="supporting">${esc(t("det.offset_help"))}</p></div>
      <div class="field"><input id="opt-tmdb" type="number" value="${esc(tmdbOverride || m.tmdb_id || "")}" placeholder=" "><label>${esc(t("det.tmdb"))}</label>
        <p class="supporting">${esc(t("det.tmdb_help"))}</p></div>
    </div>
    <div id="detect-out"></div>
    <label class="switch-row compact"><span>${esc(t("det.auto"))}</span><input type="checkbox" id="opt-auto" class="switch" ${autoDefault ? "checked" : ""}></label>`;

  if (!m.folder_ok) {
    html += `<div class="result err"><span class="ms">folder_off</span><div>${esc(t("det.folder"))}<br><code>${esc(m.local_path || t("det.no_file"))}</code><br>${esc(t("det.folder_help"))}</div></div>`;
  } else {
    html += `<p class="supporting" style="margin:12px 0 0">${esc(t("det.saved_as"))} <code id="out-path">${esc(m.output_path)}</code></p>`;
  }

  const can = data && m.folder_ok ? "" : "disabled";
  html += `<div class="cta">
      <button class="btn tonal large" id="go-warnings" ${can} title="${esc(t("det.btn_warnings_help"))}"><span class="ms">warning</span>${esc(t("det.btn_warnings"))}</button>
      <button class="btn filled large" id="go-both" ${can} title="${esc(t("det.btn_both_help"))}"><span class="ms">subtitles</span>${esc(t("det.btn_both"))}</button>
      ${m.generated ? `<button class="btn outlined" id="remove"><span class="ms">delete</span>${esc(t("det.remove"))}</button>` : ""}
    </div>
    <p class="supporting cta-help">${esc(t("det.btn_warnings"))}: ${esc(t("det.btn_warnings_help"))} ${esc(t("det.btn_both"))}: ${esc(t("det.btn_both_help"))}</p>
    <div id="job"></div>`;
  $("#detail-body").innerHTML = html;

  $("#opt-tmdb").addEventListener("change", (e) => {
    const v = parseInt(e.target.value, 10);
    if (v && v !== m.tmdb_id) openDetail(m.rating_key, v);
  });
  $("#go-warnings")?.addEventListener("click", () => runJob(m, true));
  $("#go-both")?.addEventListener("click", () => runJob(m, false));
  $("#opt-offset").addEventListener("input", (e) => { e.target.dataset.typed = "1"; });
  $("#detect")?.addEventListener("click", () => detectOffset(m));
  $("#opt-lang")?.addEventListener("change", (e) => {
    const p = $("#out-path");
    if (p) p.textContent = p.textContent.replace(/\.[a-z]{2,3}((?:\.(?:forced|sdh))?\.(?:ass|srt))$/, `.${e.target.value}$1`);
  });
  $("#remove")?.addEventListener("click", async () => {
    try {
      const r = await api(`/api/movies/${encodeURIComponent(m.rating_key)}/subtitle`, { method: "DELETE" });
      snack(t(r.restored ? "det.removed_restored" : "det.removed"));
      const mm = state.movies.find((x) => String(x.rating_key) === String(m.rating_key));
      if (mm) mm.generated = false;
      renderGrid();
      openDetail(m.rating_key);
    } catch (e) { snack(e.message); }
  });
}

async function pollJob(job, onLog) {
  while (job.status === "running") {
    await sleep(700);
    try { job = await api(`/api/jobs/${job.id}`); } catch { continue; }
    onLog?.(job);
  }
  return job;
}

// Only a value the user typed counts as a hint, not one left over from an earlier detection.
function offsetHint() {
  const el = $("#opt-offset");
  const v = parseFloat(el.value);
  return el.dataset.typed && Number.isFinite(v) ? v : null;
}

function setOffset(v) {
  const el = $("#opt-offset");
  el.value = v;
  delete el.dataset.typed;
}

function candidateChips(d) {
  if (d.confidence === "high" || !d.candidates?.length) return "";
  return `<p class="supporting" style="margin:12px 0 4px">${esc(t("det.candidates"))}</p><div class="chip-row">${d.candidates.map((c) =>
    `<button class="chip" type="button" data-offset="${c.offset}" aria-pressed="false">${esc(fmtOffset(c.offset))} s · ${Math.round(c.probability * 100)} %</button>`).join("")}</div>`;
}

function detectedText(d) {
  let s = t("det.detected", { offset: fmtOffset(d.offset), confidence: t(`conf.${d.confidence}`), matched: d.matched, total: d.total });
  if (d.confidence === "low") s += " " + t("det.detect_unsure");
  return s;
}

async function detectOffset(m) {
  const btn = $("#detect");
  btn.disabled = true;
  btn.querySelector("span:last-child").textContent = t("det.detecting");
  const out = $("#detect-out");
  out.innerHTML = `<div class="progress slim"><div class="linear"></div><p class="body-medium muted"></p></div>`;
  try {
    let job = await api("/api/detect-offset", { method: "POST", body: JSON.stringify({ rating_key: String(m.rating_key), tmdb_id: parseInt($("#opt-tmdb").value, 10) || null, hint_seconds: offsetHint() }) });
    job = await pollJob(job, (j) => { const p = out.querySelector("p"); if (p && j.log.length) p.textContent = j.log.at(-1).msg; });
    if (job.status !== "done") throw new Error(job.error);
    const d = job.result;
    if (d.confidence !== "low") setOffset(d.offset);
    out.innerHTML = `<div class="result ${d.confidence === "low" ? "err" : "ok"}"><span class="ms">graphic_eq</span><div>${esc(detectedText(d))}</div></div>${candidateChips(d)}`;
    out.querySelectorAll(".chip").forEach((chip) => chip.addEventListener("click", () => {
      setOffset(chip.dataset.offset);
      $("#opt-auto").checked = false; // the user decided, don't detect again while creating
      out.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
    }));
  } catch (e) {
    out.innerHTML = `<div class="result err"><span class="ms">error</span><div>${esc(e.message)}</div></div>`;
  }
  btn.disabled = false;
  btn.querySelector("span:last-child").textContent = t("det.detect");
}

async function runJob(m, warningsOnly) {
  const buttons = ["#go-warnings", "#go-both"].map((s) => $(s));
  buttons.forEach((b) => (b.disabled = true));
  const box = $("#job");
  box.innerHTML = `<div class="progress"><div class="linear"></div><ul class="log"></ul><div class="out"></div></div>`;
  const body = {
    rating_key: String(m.rating_key),
    offset_seconds: parseFloat($("#opt-offset").value) || 0,
    tmdb_id: parseInt($("#opt-tmdb").value, 10) || null,
    warnings_only: warningsOnly,
    auto_offset: $("#opt-auto").checked,
    language: $("#opt-lang")?.value || null,
    hint_seconds: offsetHint(),
  };
  let job;
  try {
    job = await api("/api/jobs", { method: "POST", body: JSON.stringify(body) });
  } catch (e) {
    box.querySelector(".out").innerHTML = `<div class="result err"><span class="ms">error</span><div>${esc(e.message)}</div></div>`;
    buttons.forEach((b) => (b.disabled = false));
    return;
  }
  job = await pollJob(job, (j) => {
    box.querySelector(".log").innerHTML = j.log.map((l) => `<li><span class="ms">chevron_right</span>${esc(l.msg)}</li>`).join("");
  });
  const bar = box.querySelector(".linear");
  setTimeout(() => box.querySelector(".out").scrollIntoView({ behavior: "smooth", block: "nearest" }), 50);
  if (job.status === "done") {
    bar.classList.add("done");
    const r = job.result;
    if (r.detected && r.detected.confidence !== "low") setOffset(r.offset);
    box.querySelector(".out").innerHTML = `<div class="result ok"><span class="ms">task_alt</span><div><strong>${esc(t("det.done"))}</strong> ${esc(t("det.done_text", { n: r.jumpscares }))}
      ${r.offset ? esc(t("det.done_offset", { offset: fmtOffset(r.offset) })) : ""}<br><code>${esc(r.path)}</code></div></div>`;
    snack(t("det.snack_done", { title: m.title }));
    const mm = state.movies.find((x) => String(x.rating_key) === String(m.rating_key));
    if (mm) { mm.generated = true; renderGrid(); }
  } else {
    bar.classList.add("error");
    box.querySelector(".out").innerHTML = `<div class="result err"><span class="ms">error</span><div>${esc(job.error)}
      ${!warningsOnly ? `<div class="cta" style="margin-top:8px"><button class="btn tonal" id="warn-only"><span class="ms">warning</span>${esc(t("det.only_warnings"))}</button></div>` : ""}</div></div>`;
    $("#warn-only")?.addEventListener("click", () => runJob(m, true));
  }
  buttons.forEach((b) => (b.disabled = false));
}

/* ---------------------------------------------------------------- settings */
const form = $("#settings-form");

async function loadSettings() {
  try {
    state.settings = await api("/api/settings");
  } catch (e) { snack(e.message); return; }
  if (state.settings.ui_language && state.settings.ui_language !== LANG) setLang(state.settings.ui_language);
  setServer(state.settings.media_server);
  form.elements.language.innerHTML = langOptions(state.settings.language || "en");
  for (const [k, v] of Object.entries(state.settings)) {
    const el = form.elements[k];
    if (!el) continue;
    if (el.type === "checkbox") el.checked = !!v; else el.value = v ?? "";
  }
  showServer();
  updatePreview();
}

/* ---- media server: Plex or Jellyfin */
let quickRun = 0; // only the latest Quick Connect request may update the page

function showServer() {
  const jf = form.elements.media_server.value === "jellyfin";
  $("#server-plex").hidden = jf;
  $("#server-jellyfin").hidden = !jf;
  renderJellyfin();
}

function renderJellyfin(error = "") {
  quickRun++;
  const s = state.settings || {};
  const box = $("#jf-account");
  const err = error ? `<div class="result err" role="alert"><span class="ms">error</span><div>${esc(error)}</div></div>` : "";
  if (s.jellyfin_token) {
    box.innerHTML = `<div class="result ok account"><span class="ms">check_circle</span><div>${esc(s.jellyfin_user_name ? t("jf.signed_in", { user: s.jellyfin_user_name }) : t("jf.api_key"))}</div>
      <button type="button" class="btn text" id="jf-logout">${esc(t("jf.sign_out"))}</button></div>${err}`;
    $("#jf-logout").addEventListener("click", jellyfinLogout);
    return;
  }
  // no name attributes: these inputs are not settings and must not be saved
  box.innerHTML = `<button type="button" class="btn filled" id="jf-quick"><span class="ms">bolt</span>${esc(t("jf.quick"))}</button>
    <p class="supporting">${esc(t("jf.quick_help"))}</p>
    <p class="section-title jf-or">${esc(t("jf.or"))}</p>
    <div class="row">
      <div class="field"><input id="jf-user" placeholder=" " autocomplete="username"><label for="jf-user">${esc(t("jf.user"))}</label></div>
      <div class="field"><input id="jf-pass" type="password" placeholder=" " autocomplete="current-password"><label for="jf-pass">${esc(t("jf.password"))}</label>
        <p class="supporting">${esc(t("jf.password_help"))}</p></div>
    </div>
    <button type="button" class="btn tonal" id="jf-login">${esc(t("jf.sign_in"))}</button>${err}`;
  $("#jf-quick").addEventListener("click", jellyfinQuick);
  $("#jf-login").addEventListener("click", jellyfinLogin);
  for (const id of ["#jf-user", "#jf-pass"]) {
    $(id).addEventListener("keydown", (e) => {
      if (e.key !== "Enter") return;
      e.preventDefault(); // don't submit the settings form
      jellyfinLogin();
    });
  }
}

const jellyfinUrl = () => form.elements.jellyfin_url.value;

async function jellyfinDone() {
  // only take over the account, so unsaved changes elsewhere in the form survive
  state.settings = await api("/api/settings");
  form.elements.jellyfin_url.value = state.settings.jellyfin_url;
  renderJellyfin();
  loadLibraries();
}

async function jellyfinLogin() {
  const btn = $("#jf-login");
  if (btn.disabled) return;
  const username = $("#jf-user").value;
  btn.disabled = $("#jf-quick").disabled = true;
  try {
    await api("/api/jellyfin/login", { method: "POST", body: JSON.stringify({ url: jellyfinUrl(), username, password: $("#jf-pass").value }) });
    await jellyfinDone();
  } catch (e) {
    renderJellyfin(e.message);
    if ($("#jf-user")) $("#jf-user").value = username;
  }
}

async function jellyfinQuick() {
  $("#jf-quick").disabled = $("#jf-login").disabled = true;
  const run = ++quickRun;
  try {
    const q = await api("/api/jellyfin/quickconnect", { method: "POST", body: JSON.stringify({ url: jellyfinUrl() }) });
    if (run !== quickRun) return;
    $("#jf-account").innerHTML = `<p class="body-medium">${esc(t("jf.code"))}</p><p class="quick-code">${esc(q.code)}</p>
      <div class="progress slim"><div class="linear"></div><p class="body-medium muted" role="status">${esc(t("jf.waiting"))}</p></div>
      <button type="button" class="btn text" id="jf-cancel">${esc(t("jf.cancel"))}</button>`;
    $("#jf-cancel").addEventListener("click", () => renderJellyfin());
    while (run === quickRun) {
      await sleep(2000);
      if (run !== quickRun) return;
      const r = await api(`/api/jellyfin/quickconnect/${q.id}`, { method: "POST" });
      if (r.status === "done") return await jellyfinDone();
    }
  } catch (e) {
    if (run === quickRun) renderJellyfin(e.message);
  }
}

async function jellyfinLogout() {
  try {
    await api("/api/jellyfin/logout", { method: "POST" });
    await jellyfinDone();
    snack(t("jf.signed_out"));
  } catch (e) { snack(e.message); }
}

form.elements.media_server.addEventListener("change", (e) => {
  setServer(e.target.value);
  showServer();
  updatePreview();
});

function formData() {
  const out = {};
  for (const el of form.elements) {
    if (!el.name) continue;
    out[el.name] = el.type === "checkbox" ? el.checked : el.type === "number" ? Number(el.value) : el.value;
  }
  return out;
}

let previewN = 5;
function mix(a, b, f) {
  const p = (h) => [1, 3, 5].map((i) => parseInt((h || "#ff2d2d").slice(i, i + 2), 16));
  const [x, y] = [p(a), p(b)];
  return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * f).toString(16).padStart(2, "0")).join("");
}

function updatePreview() {
  const d = formData();
  const lead = Math.max(1, d.lead_seconds || 5);
  if (previewN > lead) previewN = lead;
  const n = previewN;
  const txt = (d.template || "").replaceAll("{n}", n).replaceAll("{SEVERITY}", "MAJOR").replaceAll("{Severity}", "Major").replaceAll("{severity}", "major")
    .replaceAll("{bar}", "●".repeat(n) + "○".repeat(Math.max(0, lead - n)));
  const color = d.gradient ? mix(d.color_start, d.color_end, lead === 1 ? 1 : (lead - n) / (lead - 1)) : d.color_major;
  const w = $("#style-preview .preview-warning");
  w.textContent = txt;
  w.style.color = color;
  $("#style-preview .preview-dialog").style.color = n <= (d.dialog_alert_seconds || 0) ? d.color_end : "#fff";
  $("#style-preview").classList.toggle("top", !!d.position_top);
  $("#colors-gradient").hidden = !d.gradient;
  $("#colors-fixed").hidden = !!d.gradient;
  const ext = d.output_format === "srt" ? ".srt" : ".ass";
  const lang = (d.language || "en").trim().toLowerCase();
  const flag = d.subtitle_flag ? `.${d.subtitle_flag}` : "";
  const ex = $("#filename-example");
  if (ex) ex.textContent = `${LANG === "de" ? "Der Film" : "The Movie"} (2020).${lang}${flag}${ext}`;
}
setInterval(() => {
  if ($("#view-settings").hidden || !state.settings) return;
  const lead = Math.max(1, Number(form.elements.lead_seconds.value) || 5);
  previewN = previewN <= 1 ? lead : previewN - 1;
  updatePreview();
}, 1000);
form.addEventListener("input", updatePreview);
form.elements.ui_language.addEventListener("change", (e) => {
  setLang(e.target.value);
  form.elements.language.innerHTML = langOptions(form.elements.language.value);
  renderJellyfin();
  updatePreview();
  renderGrid();
});

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    state.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify(formData()) });
    snack(t("set.saved"));
    loadLibraries();
  } catch (err) { snack(err.message); }
});

$("#test-btn").addEventListener("click", async () => {
  const out = $("#test-results");
  out.innerHTML = `<div class="progress"><div class="linear"></div></div>`;
  try {
    await api("/api/settings", { method: "PUT", body: JSON.stringify(formData()) });
    const r = await api("/api/settings/test", { method: "POST" });
    const names = { server: SERVER === "jellyfin" ? "Jellyfin" : "Plex", whenjumpscare: t("test.wjs"), wheresthejump: "wheresthejump.com", opensubtitles: t("test.os") };
    out.innerHTML = Object.entries(r).map(([k, v]) =>
      `<div class="result ${v.ok ? "ok" : "err"}"><span class="ms">${v.ok ? "check_circle" : "error"}</span><div><strong>${esc(names[k])}:</strong> ${esc(v.msg)}</div></div>`).join("");
  } catch (e) {
    out.innerHTML = `<div class="result err"><span class="ms">error</span><div>${esc(e.message)}</div></div>`;
  }
});

/* ---------------------------------------------------------------- start */
applyI18n();
api("/api/settings").then((s) => {
  state.settings = s;
  setServer(s.media_server);
  if (s.ui_language && s.ui_language !== LANG) { setLang(s.ui_language); renderGrid(); }
}).catch(() => {}).finally(loadLibraries);
showView(location.hash === "#settings" ? "settings" : "library");
window.addEventListener("hashchange", () => showView(location.hash === "#settings" ? "settings" : "library"));
api("/healthz").then((h) => { $("#app-version").textContent = `Plex Scares ${h.version}`; }).catch(() => {});
