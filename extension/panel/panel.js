// Read-only panel. Everything from the data file is set as text, never as HTML,
// so a dwarf's name can't inject anything.
// Local previews read the file beside the page; on Twitch it reads the public relay.
const DATA_URL = location.protocol === "file:" ? "data.json" : "https://df-agent-production.up.railway.app/data.json";
const $ = (id) => document.getElementById(id);

function item(text, note) {
  const li = document.createElement("li");
  li.textContent = text;
  if (note) {
    const small = document.createElement("small");
    small.textContent = note;
    li.append(small);
  }
  return li;
}

function fill(id, items, empty) {
  $(id).replaceChildren(...(items.length ? items : [item(empty)]));
}

function bar(count, most, lost) {
  const div = document.createElement("div");
  div.className = lost ? "bar lost" : "bar";
  div.style.width = `${(100 * count) / most}%`;
  return div;
}

function show(data) {
  const now = data.now;
  if (now) {
    $("when").textContent = `Fort ${now.fort} · ${now.when}${now.playing ? "" : " (ended)"}`;
    for (const key of ["alive", "dead", "drink", "food"]) $(key).textContent = now[key];
    fill("news", now.news.map((line) => item(line)), "All is quiet.");
    fill("fallen-list", now.fallen.map((d) => item(d.name, `died of ${d.cause}`)), "Nobody has died. Yet.");
  }
  fill("lesson-list", data.lessons.map((l) => item(l.text, `learned from fort ${l.fort}, ${l.deaths} dead`)),
       "The notebook is still blank.");
  const most = Math.max(1, ...data.forts.map((f) => Math.max(f.alive, f.dead)));
  fill("fort-list", data.forts.map((f) => {
    const li = item(`Fort ${f.number}${f.playing ? " (playing)" : ""}: ${f.alive} alive, ${f.dead} dead`);
    li.append(bar(f.alive, most), bar(f.dead, most, true));
    return li;
  }), "No forts yet.");
}

for (const button of document.querySelectorAll("nav button")) {
  button.addEventListener("click", () => {
    for (const other of document.querySelectorAll("nav button")) other.classList.toggle("on", other === button);
    for (const section of document.querySelectorAll("main section")) section.hidden = section.id !== button.dataset.tab;
  });
}

async function refresh() {
  try {
    show(await (await fetch(DATA_URL, { cache: "no-store" })).json());
  } catch (error) {
    console.warn("no data yet", error);
  }
}

if (location.hash) document.querySelector(`[data-tab="${location.hash.slice(1)}"]`)?.click();
refresh();
setInterval(refresh, 30000);
