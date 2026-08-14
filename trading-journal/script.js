// ---------- STORAGE ----------
const STORAGE_KEY = "zellalog_trades";

function getTrades() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || [];
  } catch {
    return [];
  }
}

function saveTrades(trades) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(trades));
}

function addTrade(trade) {
  const trades = getTrades();
  trade.id = Date.now().toString();
  // derived fields
  const entry = parseFloat(trade.entry);
  const exit = parseFloat(trade.exit);
  const stop = parseFloat(trade.stop);
  const size = parseFloat(trade.size);
  const isLong = trade.side === "Long";

  const risk = Math.abs(entry - stop);
  const reward = Math.abs(exit - entry);
  trade.rr = risk > 0 ? +(reward / risk).toFixed(2) : 0;

  const priceDiff = isLong ? (exit - entry) : (entry - exit);
  trade.pnl = +(priceDiff * size).toFixed(2);
  trade.win = trade.pnl > 0;

  trades.push(trade);
  saveTrades(trades);
}

function deleteTrade(id) {
  const trades = getTrades().filter(t => t.id !== id);
  saveTrades(trades);
}

// ---------- NAVIGATION ----------
document.querySelectorAll(".nav-item").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-item").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    document.querySelectorAll(".view").forEach(v => v.classList.add("hidden"));
    document.getElementById("view-" + btn.dataset.view).classList.remove("hidden");
    renderAll();
  });
});

// ---------- MODAL ----------
const modal = document.getElementById("tradeModal");
document.querySelector(".btn-new-trade").addEventListener("click", () => {
  document.getElementById("tradeForm").reset();
  document.querySelector('input[name="date"]').value = new Date().toISOString().slice(0, 10);
  modal.classList.remove("hidden");
});
document.getElementById("modalClose").addEventListener("click", () => modal.classList.add("hidden"));
document.getElementById("cancelTrade").addEventListener("click", () => modal.classList.add("hidden"));
modal.addEventListener("click", e => { if (e.target === modal) modal.classList.add("hidden"); });

document.getElementById("tradeForm").addEventListener("submit", e => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const trade = Object.fromEntries(fd.entries());
  addTrade(trade);
  modal.classList.add("hidden");
  renderAll();
});

// ---------- RENDER: DASHBOARD ----------
function renderDashboard() {
  const trades = getTrades();
  const total = trades.length;
  const wins = trades.filter(t => t.win).length;
  const netPnl = trades.reduce((s, t) => s + t.pnl, 0);
  const avgRR = total ? trades.reduce((s, t) => s + t.rr, 0) / total : 0;
  const winRate = total ? (wins / total) * 100 : 0;

  document.getElementById("stat-pnl").textContent = formatMoney(netPnl);
  document.getElementById("stat-pnl").className = "stat-value " + (netPnl >= 0 ? "pnl-pos" : "pnl-neg");
  document.getElementById("stat-winrate").textContent = winRate.toFixed(1) + "%";
  document.getElementById("stat-rr").textContent = avgRR.toFixed(2);
  document.getElementById("stat-total").textContent = total;

  drawEquityCurve(trades);
  renderFlags(trades);
}

function formatMoney(n) {
  const sign = n < 0 ? "-" : "";
  return sign + "$" + Math.abs(n).toFixed(2);
}

function drawEquityCurve(trades) {
  const canvas = document.getElementById("equityChart");
  const ctx = canvas.getContext("2d");
  canvas.width = canvas.clientWidth;
  canvas.height = 220;
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  if (trades.length === 0) {
    ctx.fillStyle = "#8b93a7";
    ctx.font = "13px sans-serif";
    ctx.fillText("No trades yet.", 16, 30);
    return;
  }

  const sorted = [...trades].sort((a, b) => new Date(a.date) - new Date(b.date));
  let running = 0;
  const points = sorted.map(t => { running += t.pnl; return running; });

  const padding = 20;
  const w = canvas.width - padding * 2;
  const h = canvas.height - padding * 2;
  const min = Math.min(0, ...points);
  const max = Math.max(0, ...points);
  const range = (max - min) || 1;

  ctx.strokeStyle = "#232a3b";
  ctx.lineWidth = 1;
  ctx.beginPath();
  const zeroY = padding + h - ((0 - min) / range) * h;
  ctx.moveTo(padding, zeroY);
  ctx.lineTo(padding + w, zeroY);
  ctx.stroke();

  ctx.strokeStyle = points[points.length - 1] >= 0 ? "#2fd583" : "#f4554f";
  ctx.lineWidth = 2;
  ctx.beginPath();
  points.forEach((p, i) => {
    const x = padding + (i / (points.length - 1 || 1)) * w;
    const y = padding + h - ((p - min) / range) * h;
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  });
  ctx.stroke();
}

// ---------- DISCIPLINE FLAGS ----------
function renderFlags(trades) {
  const container = document.getElementById("flagsList");
  const flags = [];

  // group by date
  const byDate = {};
  trades.forEach(t => {
    byDate[t.date] = byDate[t.date] || [];
    byDate[t.date].push(t);
  });

  Object.entries(byDate).forEach(([date, dayTrades]) => {
    if (dayTrades.length >= 3) {
      flags.push({
        type: "warn",
        text: `${date}: ${dayTrades.length} trades in one day — check for revenge trading.`
      });
    }
  });

  // inconsistent sizing: flag trades where size deviates >50% from avg
  const sizes = trades.map(t => parseFloat(t.size)).filter(n => !isNaN(n));
  if (sizes.length >= 3) {
    const avgSize = sizes.reduce((a, b) => a + b, 0) / sizes.length;
    trades.forEach(t => {
      const size = parseFloat(t.size);
      if (avgSize > 0 && Math.abs(size - avgSize) / avgSize > 0.5) {
        flags.push({
          type: "flag",
          text: `${t.date} ${t.symbol}: size ${size} is ${(Math.abs(size - avgSize) / avgSize * 100).toFixed(0)}% off your average (${avgSize.toFixed(2)}).`
        });
      }
    });
  }

  if (flags.length === 0) {
    container.innerHTML = '<p class="empty-note">No flags yet. Log a few trades first.</p>';
    return;
  }

  container.innerHTML = flags
    .slice(0, 12)
    .map(f => `<div class="flag-item ${f.type === 'warn' ? 'warn' : ''}">${f.text}</div>`)
    .join("");
}

// ---------- RENDER: TRADE LOG ----------
function renderLog() {
  const trades = getTrades().sort((a, b) => new Date(b.date) - new Date(a.date));
  const body = document.getElementById("tradeTableBody");
  const emptyNote = document.getElementById("logEmptyNote");

  if (trades.length === 0) {
    body.innerHTML = "";
    emptyNote.style.display = "block";
    return;
  }
  emptyNote.style.display = "none";

  body.innerHTML = trades.map(t => `
    <tr>
      <td>${t.date}</td>
      <td>${t.symbol}</td>
      <td class="${t.side === 'Long' ? 'side-long' : 'side-short'}">${t.side}</td>
      <td>${t.entry}</td>
      <td>${t.exit}</td>
      <td>${t.size}</td>
      <td>${t.rr}</td>
      <td class="${t.pnl >= 0 ? 'pnl-pos' : 'pnl-neg'}">${formatMoney(t.pnl)}</td>
      <td>${t.setup || "—"}</td>
      <td>${"★".repeat(t.rating || 0)}${"☆".repeat(5 - (t.rating || 0))}</td>
      <td><button class="delete-btn" data-id="${t.id}">✕</button></td>
    </tr>
  `).join("");

  body.querySelectorAll(".delete-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      deleteTrade(btn.dataset.id);
      renderAll();
    });
  });
}

// ---------- RENDER: CALENDAR ----------
let calMonth = new Date().getMonth();
let calYear = new Date().getFullYear();

document.getElementById("calPrev").addEventListener("click", () => {
  calMonth--; if (calMonth < 0) { calMonth = 11; calYear--; }
  renderCalendar();
});
document.getElementById("calNext").addEventListener("click", () => {
  calMonth++; if (calMonth > 11) { calMonth = 0; calYear++; }
  renderCalendar();
});

function renderCalendar() {
  const trades = getTrades();
  const grid = document.getElementById("calendarGrid");
  const label = document.getElementById("calLabel");
  const monthNames = ["January","February","March","April","May","June","July","August","September","October","November","December"];
  label.textContent = `${monthNames[calMonth]} ${calYear}`;

  const byDate = {};
  trades.forEach(t => {
    byDate[t.date] = byDate[t.date] || [];
    byDate[t.date].push(t);
  });

  const firstDay = new Date(calYear, calMonth, 1).getDay();
  const daysInMonth = new Date(calYear, calMonth + 1, 0).getDate();

  let html = "";
  for (let i = 0; i < firstDay; i++) html += `<div class="cal-day empty"></div>`;

  for (let d = 1; d <= daysInMonth; d++) {
    const dateStr = `${calYear}-${String(calMonth + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
    const dayTrades = byDate[dateStr] || [];
    const dayPnl = dayTrades.reduce((s, t) => s + t.pnl, 0);
    let cls = "cal-day";
    if (dayTrades.length > 0) cls += dayPnl >= 0 ? " win" : " loss";
    if (dayTrades.length >= 3) cls += " flagged";

    html += `<div class="${cls}">
      <div class="day-num">${d}</div>
      ${dayTrades.length ? `<div class="day-pnl ${dayPnl >= 0 ? 'pnl-pos' : 'pnl-neg'}">${formatMoney(dayPnl)}</div><div style="color:var(--text-dim);font-size:11px;">${dayTrades.length} trade${dayTrades.length > 1 ? "s" : ""}</div>` : ""}
    </div>`;
  }

  grid.innerHTML = html;
}

// ---------- RENDER: TAG ANALYSIS ----------
function renderTags() {
  const trades = getTrades();
  const body = document.getElementById("tagTableBody");
  const emptyNote = document.getElementById("tagEmptyNote");

  const byTag = {};
  trades.forEach(t => {
    const tag = t.setup && t.setup.trim() ? t.setup.trim() : "Untagged";
    byTag[tag] = byTag[tag] || [];
    byTag[tag].push(t);
  });

  const tags = Object.keys(byTag);
  if (tags.length === 0) {
    body.innerHTML = "";
    emptyNote.style.display = "block";
    return;
  }
  emptyNote.style.display = "none";

  body.innerHTML = tags.map(tag => {
    const list = byTag[tag];
    const wins = list.filter(t => t.win).length;
    const winRate = (wins / list.length) * 100;
    const netPnl = list.reduce((s, t) => s + t.pnl, 0);
    const avgRR = list.reduce((s, t) => s + t.rr, 0) / list.length;
    return `<tr>
      <td>${tag}</td>
      <td>${list.length}</td>
      <td>${winRate.toFixed(1)}%</td>
      <td class="${netPnl >= 0 ? 'pnl-pos' : 'pnl-neg'}">${formatMoney(netPnl)}</td>
      <td>${avgRR.toFixed(2)}</td>
    </tr>`;
  }).join("");
}

// ---------- RENDER ALL ----------
function renderAll() {
  renderDashboard();
  renderLog();
  renderCalendar();
  renderTags();
}

renderAll();
window.addEventListener("resize", () => drawEquityCurve(getTrades()));
