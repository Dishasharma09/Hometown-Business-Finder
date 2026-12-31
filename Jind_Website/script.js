const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const pct = (a, b) => b ? Math.round(100 * a / b) : 0;
let rows = [], shown = 25, exports_ = {}, map, layer;

$("#cat").innerHTML = '<option value="">All categories</option>' +
  [...new Set(DATA.map(d => d.category))].sort().map(c => `<option>${esc(c)}</option>`).join("");
$("#day").textContent = DATA[0].fetched_on;
$("#lead").textContent = `${DATA.length} Google Maps listings, checked for a website of their own. ` +
  `${DATA.filter(d => d.has_website === "No").length} have none.`;

if (window.L) {
  map = L.map("mapbox").setView([29.3162, 76.3141], 13);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {attribution: "© OpenStreetMap contributors"}).addTo(map);
  layer = L.layerGroup().addTo(map);
} else $("#mapbox").textContent = "The map could not load. Check your internet connection.";

function bars(groups) {
  return groups.map(([name, list]) => {
    const p = pct(list.filter(d => d.has_website === "No").length, list.length);
    return `<div class="bar"><span>${esc(name)}</span><span><em style="width:${p}%"></em></span><span>${p}% of ${list.length}</span></div>`;
  }).join("");
}
function table(el, list) {
  $(el).innerHTML = "<tr><th>#<th>Name<th>Category<th>Address<th>Location<th>Phone<th>Website<th>Rating<th>Score</tr>" +
    list.map((d, i) => {
      const num = String(d.phone || "").replace(/\D/g, "").replace(/^(91|0)(?=\d{10}$)/, "");
      const msg = encodeURIComponent(`Hello ${d.name}, I could not find a website on your Google listing. May I share a sample website idea?`);
      const wa = /^[6-9]\d{9}$/.test(num) && d.has_website === "No" ? `<br><a href="https://wa.me/91${num}?text=${msg}" target="_blank" rel="noopener">WhatsApp</a>` : "";
      return `<tr><td>${i + 1}<td>${esc(d.name)}<td>${esc(d.category)}<td>${esc(d.address)}
        <td><a href="https://www.google.com/maps?q=${+d.latitude},${+d.longitude}" target="_blank" rel="noopener">Open map</a>
        <td>${esc(d.phone || "Not listed")}${wa}<td class="tag ${d.has_website === "No" ? "no" : ""}">${esc(d.has_website)}<td>${d.rating ?? "-"} (${d.reviews})<td>${Math.round(d.lead_score)}</tr>`;
    }).join("");
}
function render() {
  const q = $("#q").value.toLowerCase(), cat = $("#cat").value, web = $("#web").value, min = +$("#rate").value, ph = $("#ph").checked;
  rows = DATA.filter(d => (!q || `${d.name} ${d.address}`.toLowerCase().includes(q)) && (!cat || d.category === cat) &&
    (!web || d.has_website === web) && (!min || d.rating >= min) && (!ph || d.phone)).sort((a, b) => b.lead_score - a.lead_score);
  const no = rows.filter(d => d.has_website === "No"), top = no.filter(d => d.phone).slice(0, 20);
  $("#stats").innerHTML = [["Organisations", rows.length], ["Without website", no.length, "hot"], ["Website gap", pct(no.length, rows.length) + "%", "hot"],
    ["With phone", rows.filter(d => d.phone).length]].map(([l, v, c]) => `<div class="${c || ""}"><strong>${v}</strong>${l}</div>`).join("");

  const byCat = Object.entries(Object.groupBy ? Object.groupBy(rows, d => d.category) : rows.reduce((o, d) => ((o[d.category] ||= []).push(d), o), {}))
    .sort((a, b) => pct(b[1].filter(d => d.has_website === "No").length, b[1].length) - pct(a[1].filter(d => d.has_website === "No").length, a[1].length));
  const pop = [["0 to 10", 0, 10], ["11 to 50", 11, 50], ["51 to 200", 51, 200], ["Over 200", 201, 1e9]]
    .map(([n, a, b]) => [n, rows.filter(d => d.reviews >= a && d.reviews <= b)]).filter(g => g[1].length);
  $("#gap").innerHTML = bars(byCat);
  $("#pop").innerHTML = bars(pop);

  const solid = byCat.filter(g => g[1].length >= 5);
  const median = list => { const a = list.map(d => d.reviews).sort((x, y) => x - y), m = a.length >> 1; return a.length ? (a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2) : null; };
  const notes = [`${no.length} of ${rows.length} organisations have no website of their own.`];
  if (solid.length > 1) notes.push(`Biggest gap: ${solid[0][0]}. Smallest gap: ${solid.at(-1)[0]}.`);
  const withSite = median(rows.filter(d => d.has_website === "Yes")), without = median(no);
  if (withSite !== null && without !== null) notes.push(`Median reviews are ${withSite} with a website and ${without} without. This is a link in the data, not proof of cause.`);
  notes.push(`${no.filter(d => d.rating >= 4.5 && d.reviews >= 50).length} businesses are rated 4.5 or higher with 50+ reviews but have no website.`);
  $("#notes").innerHTML = notes.map(n => `<li>${esc(n)}</li>`).join("");

  table("#top", top);
  table("#dir", rows.slice(0, shown));
  $("#more").hidden = shown >= rows.length;
  exports_ = {top, dir: rows, gap: byCat.map(([category, l]) => ({category, businesses: l.length, without_website: l.filter(d => d.has_website === "No").length}))};

  if (layer) {
    layer.clearLayers();
    rows.forEach(d => L.circleMarker([d.latitude, d.longitude], {radius: 6, weight: 1, fillOpacity: .85, color: "#fff",
      fillColor: d.has_website === "No" ? "#d9363e" : "#138a72"}).bindPopup(`<b>${esc(d.name)}</b><br>${esc(d.category)}<br>Website: ${esc(d.has_website)}`).addTo(layer));
  }
}
function download(name, list) {
  if (!list.length) return alert("Nothing to download for these filters.");
  const cell = v => { let s = String(v ?? ""); if (/^[=+\-@]/.test(s)) s = "'" + s; return `"${s.replace(/"/g, '""')}"`; };
  const keys = Object.keys(list[0]);
  const csv = [keys.join(","), ...list.map(r => keys.map(k => cell(r[k])).join(","))].join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + csv], {type: "text/csv"}));
  a.download = `jind_${name}.csv`;
  a.click();
}
document.querySelectorAll(".filters input, .filters select").forEach(e => e.addEventListener("input", () => { shown = 25; render(); }));
document.querySelectorAll("[data-dl]").forEach(b => b.onclick = () => download(b.dataset.dl, exports_[b.dataset.dl]));
$("#reset").onclick = () => { $("#q").value = $("#cat").value = $("#web").value = ""; $("#rate").value = 0; $("#ph").checked = false; shown = 25; render(); };
$("#more").onclick = () => { shown += 25; render(); };
$("#theme").onclick = () => $("#theme").textContent = document.body.classList.toggle("dark") ? "Light mode" : "Dark mode";
render();
