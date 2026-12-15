// Live mode: the page talks to patchnotes/server.py, which asks OpenSearch.
// Replay mode (GitHub Pages, no server): the page plays recording.json, real answers saved from a live run.
"use strict";

const GAMES = ["OpenTTD", "Warzone 2100", "FreeOrion", "OpenRCT2", "OpenLoco"];
const CATEGORIES = ["fix", "feature", "change", "removal"];
const $ = (id) => document.getElementById(id);
let live = false, recording = null, stepIndex = 0, playing = true, timer = null, typing = null;

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
// Highlights come back as text with <mark> tags. Everything else in them is escaped.
function safeMarked(html) {
  return html.split(/(<mark>|<\/mark>)/).map((p) => (p === "<mark>" || p === "</mark>" ? p : esc(p))).join("");
}

function buildFilters() {
  $("games").innerHTML = GAMES.map((g) =>
    `<label><span><input type="checkbox" name="game" value="${esc(g)}"> ${esc(g)}</span><span class="count" data-game="${esc(g)}"></span></label>`).join("");
  $("categories").innerHTML = CATEGORIES.map((c) =>
    `<label><span><input type="checkbox" name="category" value="${c}"> ${c}</span><span class="count" data-cat="${c}"></span></label>`).join("");
}

function readForm() {
  const pick = (name) => [...document.querySelectorAll(`input[name=${name}]:checked`)].map((i) => i.value);
  return {
    q: $("q").value, game: pick("game"), category: pick("category"),
    from: $("from").value, to: $("to").value, fuzzy: $("fuzzy").checked, sort: $("sort").value,
  };
}

function writeForm(req) {
  $("q").value = req.q || "";
  document.querySelectorAll("input[name=game]").forEach((i) => (i.checked = (req.game || []).includes(i.value)));
  document.querySelectorAll("input[name=category]").forEach((i) => (i.checked = (req.category || []).includes(i.value)));
  $("from").value = req.from || ""; $("to").value = req.to || "";
  $("fuzzy").checked = req.fuzzy !== false; $("sort").value = req.sort || "relevance";
}

function render(res) {
  const t = res.total === 1 ? "1 entry" : `${res.total.toLocaleString("en")} entries`;
  $("summary").textContent = `${t} · ${res.took_ms} ms inside the search engine`;
  const dym = $("dym");
  if (res.did_you_mean) { dym.hidden = false; dym.innerHTML = `Did you mean <b>${esc(res.did_you_mean)}</b>?`; }
  else dym.hidden = true;

  const years = res.facets.years || {};
  const max = Math.max(1, ...Object.values(years));
  $("years").innerHTML = Object.entries(years).map(([y, n]) =>
    `<div style="height:${Math.round((n / max) * 100)}%" title="${y}: ${n}">${Number(y) % 4 === 0 ? `<span>${y}</span>` : ""}</div>`).join("");

  document.querySelectorAll("[data-game]").forEach((el) => (el.textContent = res.facets.games[el.dataset.game] || ""));
  document.querySelectorAll("[data-cat]").forEach((el) => (el.textContent = res.facets.categories[el.dataset.cat] || ""));

  $("hits").innerHTML = res.hits.map((h) => `
    <li>
      <div class="meta"><span class="cat ${esc(h.category)}">${esc(h.category)}</span>
        <span>${esc(h.game)} ${esc(h.version)}</span><span>${esc(h.date || "no date")}</span>
        ${h.section ? `<span>${esc(h.section)}</span>` : ""}</div>
      <div class="text">${h.html ? safeMarked(h.html) : esc(h.text)}</div>
    </li>`).join("");
}

// ---------- live ----------
let pending = null;
async function liveSearch() {
  const f = readForm();
  const p = new URLSearchParams({ q: f.q, fuzzy: f.fuzzy ? "1" : "0", sort: f.sort });
  if (f.game.length) p.set("game", f.game.join(","));
  if (f.category.length) p.set("category", f.category.join(","));
  if (f.from) p.set("from", f.from);
  if (f.to) p.set("to", f.to);
  const r = await fetch(`/api/search?${p}`);
  if (r.ok) render(await r.json());
}
function scheduleLive() { clearTimeout(pending); pending = setTimeout(liveSearch, 150); }

// ---------- replay ----------
function showStep(i, animate) {
  clearTimeout(typing);
  stepIndex = (i + recording.steps.length) % recording.steps.length;
  const step = recording.steps[stepIndex];
  document.querySelectorAll("#steps li").forEach((li, k) => li.classList.toggle("on", k === stepIndex));
  writeForm({ ...step.request, q: "" });
  const full = step.request.q || "";
  if (!animate || !full) { $("q").value = full; render(step.response); return; }
  let n = 0;
  const type = () => {
    $("q").value = full.slice(0, ++n);
    if (n < full.length) typing = setTimeout(type, 70);
    else render(step.response);
  };
  type();
}
function schedule() {
  clearTimeout(timer);
  if (playing) timer = setTimeout(() => { showStep(stepIndex + 1, true); schedule(); }, 6000);
}

async function start() {
  buildFilters();
  try {
    const r = await fetch("/api/health");
    if (r.ok) { const h = await r.json(); live = h.live; if (live) $("mode").textContent = `Live: ${h.engine}, ${h.documents.toLocaleString("en")} entries.`; }
  } catch (e) { live = false; }

  if (live) {
    ["q", "from", "to"].forEach((id) => $(id).addEventListener("input", scheduleLive));
    ["fuzzy", "sort"].forEach((id) => $(id).addEventListener("change", scheduleLive));
    document.querySelector(".filters").addEventListener("change", scheduleLive);
    liveSearch();
    return;
  }

  recording = await (await fetch("recording.json")).json();
  $("mode").textContent = `Recording of a real run on ${recording.engine}, ${recording.recorded_at}, `
    + `${recording.documents.toLocaleString("en")} entries. The live search runs on your computer with one command.`;
  document.querySelectorAll("input, select").forEach((el) => (el.disabled = true));
  $("replay").hidden = false;
  $("steps").innerHTML = recording.steps.map((s, i) => `<li data-i="${i}">${esc(s.label)}</li>`).join("");
  $("steps").addEventListener("click", (e) => { const li = e.target.closest("li"); if (li) { showStep(Number(li.dataset.i), true); schedule(); } });
  $("prev").onclick = () => { showStep(stepIndex - 1, false); schedule(); };
  $("next").onclick = () => { showStep(stepIndex + 1, false); schedule(); };
  $("play").onclick = () => { playing = !playing; $("play").textContent = playing ? "Pause" : "Play"; schedule(); };
  showStep(0, true);
  schedule();
}
start();
