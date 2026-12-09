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

function bar(count, most) {
  const div = document.createElement("div");
  div.className = "bar";
  div.style.width = `${(100 * count) / most}%`;
  return div;
}

function show(data) {
  const now = data.now;
  if (!now) return;
  const book = data.lessons;
  $("when").textContent = `Fort ${now.fort} · day ${now.day}${now.playing ? "" : " · between forts"}`;
  for (const key of ["alive", "drink", "food"]) $(key).textContent = now[key] ?? "–";
  $("dead").textContent = now.fallen.length;
  $("thought").hidden = !now.thought;
  $("thought").textContent = `“${now.thought}”`;
  fill("news", now.news.map((line) => item(line)), "Still thinking about its first move.");
  fill("dwarf-list", now.dwarves.map((d) => {
    const li = item(d.title ? `${d.name}, ${d.title}` : d.name, [d.job === d.title ? "" : d.job, d.doing].filter(Boolean).join(" · "));
    if (d.needs) {
      const mark = document.createElement("em");
      mark.textContent = d.needs;
      li.append(mark);
    }
    return li;
  }), "No dwarves to show right now.");
  $("version").textContent = `Version ${now.version}. It wrote every line of this itself.`;
  fill("step-list", book.steps.map((line, i) => item(`${i + 1}. ${line}`)), "Blank.");
  fill("rule-list", book.rules.map((line) => item(line)), "Blank.");
  fill("fallen-list", [...now.fallen].reverse().map((d) => item(d.name, `${d.cause}, day ${d.day}`)),
       "Nobody has died. Yet.");
  const most = Math.max(1, ...data.forts.map((f) => f.days));
  fill("fort-list", [...data.forts].reverse().map((f) => {
    const li = item(`Fort ${f.number}: ${f.days} days, ${f.dead} dead`);
    li.append(bar(f.days, most));
    return li;
  }), "None. This is the first.");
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
