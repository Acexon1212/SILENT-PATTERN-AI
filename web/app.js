import { createClient } from "https://esm.sh/@supabase/supabase-js@2.120.0";

const SUPABASE_URL = "https://ddnwyshgthkfebirzxop.supabase.co";
const PATTERN_API_URL = "https://silent-pattern-ai-api.onrender.com";
const SUPABASE_PUBLISHABLE_KEY = "sb_publishable_Ww61TCF49IMpi5DIg4HqMw_olukHCn8";
const supabase = createClient(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, {
  auth: {
    autoRefreshToken: true,
    detectSessionInUrl: true,
    flowType: "pkce",
    persistSession: true,
    storageKey: "silent-pattern-auth",
  },
});

const pages = ["overview", "scanner", "explorer", "replay", "research", "settings"];
const labels = { overview: "Overview", scanner: "Pattern scanner", explorer: "Pattern explorer", replay: "Replay lab", research: "Research lab", settings: "Connection details" };
const navButtons = [...document.querySelectorAll("[data-page]")];
function showPage(name) {
  if (!pages.includes(name)) name = "overview";
  document.querySelectorAll(".page").forEach(node => node.classList.toggle("active", node.id === "page-" + name));
  navButtons.forEach(button => button.classList.toggle("active", button.dataset.page === name));
  document.getElementById("breadcrumb-current").textContent = labels[name];
  if (location.hash !== "#" + name) history.replaceState(null, "", "#" + name);
  window.scrollTo({ top: 0, behavior: "smooth" });
}
navButtons.forEach(button => button.addEventListener("click", () => showPage(button.dataset.page)));
window.addEventListener("hashchange", () => showPage(location.hash.slice(1)));
showPage(location.hash.slice(1) || "overview");

const byId = id => document.getElementById(id);
const setText = (id, value) => { const node = byId(id); if (node) node.textContent = value; };
const authForm = byId("core-auth-form");
const authMessage = byId("auth-message");
const connectButton = byId("connect-core-button");
const disconnectButton = byId("disconnect-core-button");
const authBadge = byId("connection-badge");
const instrumentFilter = byId("instrument-filter");
const timeframeFilter = byId("timeframe-filter");
const tradingStyleFilter = byId("trading-style-filter");
const STYLE_FRAMES = {
  CLASSIC_INTRADAY: { bias: "1h", structure: "15m", entry: "5m", pivot: "15m" },
  FAST_SCALPING: { bias: "15m", structure: "5m", entry: "1m", pivot: "15m" },
  SLOWER_INTRADAY: { bias: "1d", structure: "4h", entry: "30m", pivot: "4h" },
};
let currentUserId = null;
let archiveChannel = null;
let activeSeries = null;
let seriesIndex = [];
let coreCatalogue = [];
let coreCatalogueFetchedAt = 0;

async function fetchCoreCatalogue() {
  if (coreCatalogue.length && Date.now() - coreCatalogueFetchedAt < 10 * 60_000) return coreCatalogue;
  const response = await fetch("https://biquote.io/api/symbols?quotedWithinDays=7", {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) throw new Error("CORE market catalogue returned HTTP " + response.status + ".");
  const payload = await response.json();
  const rows = Array.isArray(payload) ? payload
    : Array.isArray(payload?.items) ? payload.items
    : Array.isArray(payload?.symbols) ? payload.symbols : [];
  const unique = new Map();
  for (const raw of rows) {
    if (!raw || typeof raw !== "object") continue;
    const symbol = String(raw.symbol ?? raw.name ?? "").trim().toUpperCase();
    if (!/^[A-Z0-9._/-]{3,24}$/.test(symbol)) continue;
    unique.set(symbol, {
      symbol,
      name: String(raw.description ?? raw.name ?? symbol),
      type: String(raw.type ?? "Other"),
      provider: String(raw.exchange ?? "BiQuote"),
    });
  }
  coreCatalogue = [...unique.values()].sort((a, b) => a.symbol.localeCompare(b.symbol));
  coreCatalogueFetchedAt = Date.now();
  return coreCatalogue;
}
let latestCandles = [];
let latestPatterns = [];
let activeScan = null;
let realtimeReady = false;
let automaticRefreshInFlight = false;

function setConnectionState(state, detail = "") {
  if (authBadge) {
    authBadge.textContent = state;
    authBadge.className = "status-tag " + (state === "CONNECTED" ? "connected" : state === "ARCHIVE ONLY" ? "pending" : "pending");
  }
  setText("sidebar-core-status", state === "CONNECTED" ? "Archive connected" : state);
  setText("system-status", state === "CONNECTED" ? "CORE CONNECTED" : state === "ARCHIVE ONLY" ? "ARCHIVE ONLY" : state);
  setText("overview-health-badge", state === "CONNECTED" ? "CONNECTED" : state);
  setText("overview-source-state", state === "CONNECTED" || state === "ARCHIVE ONLY" ? "SILENT CORE · Supabase" : state);
  setText("overview-stream-state", state === "CONNECTED" ? "Private Realtime subscribed" : "Not confirmed");
  if (detail && authMessage) authMessage.textContent = detail;
}

function formatTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit", timeZone: "Africa/Lagos" }).format(date) + " WAT";
}

function safeNumber(value) {
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

async function fetchSeriesIndex() {
  const pageSize = 1000;
  const rows = [];
  for (let offset = 0; ; offset += pageSize) {
    const { data, error } = await supabase
      .from("market_candles")
      .select("symbol,timeframe,closed_at,provider,feed")
      .order("closed_at", { ascending: false })
      .range(offset, offset + pageSize - 1);
    if (error) throw error;
    rows.push(...(data || []));
    if (!data || data.length < pageSize) break;
  }
  const seen = new Set();
  seriesIndex = [];
  for (const row of rows) {
    if (!row || typeof row.symbol !== "string" || typeof row.timeframe !== "string") continue;
    const key = row.symbol + "|" + row.timeframe;
    if (seen.has(key)) continue;
    seen.add(key);
    seriesIndex.push({ symbol: row.symbol, timeframe: row.timeframe, latest: row.closed_at, provider: row.provider, feed: row.feed });
  }
  try {
    await fetchCoreCatalogue();
  } catch (error) {
    console.warn("CORE market catalogue unavailable; retaining archived instruments only.", error);
    coreCatalogue = [];
  }
  renderSeriesChoices();
  setText("archive-read-label", seriesIndex.length + " ARCHIVED SERIES · " + coreCatalogue.length + " CORE CATALOGUE MARKETS");
  return seriesIndex;
}

function renderSeriesChoices() {
  const archivedSymbols = new Set(seriesIndex.map(item => item.symbol));
  const symbols = [...new Set([
    ...coreCatalogue.map(item => item.symbol),
    ...seriesIndex.map(item => item.symbol),
  ])].sort();
  if (instrumentFilter) {
    const previous = instrumentFilter.value;
    instrumentFilter.replaceChildren(...symbols.map(symbol => {
      const option = document.createElement("option");
      option.value = symbol;
      option.textContent = symbol + (archivedSymbols.has(symbol) ? " · HISTORY READY" : " · WAIT_DATA");
      option.dataset.archiveReady = archivedSymbols.has(symbol) ? "true" : "false";
      return option;
    }));
    if (symbols.includes(previous)) instrumentFilter.value = previous;
    else if (symbols.length) instrumentFilter.value = symbols[0];
    else {
      const option = document.createElement("option");
      option.value = "";
      option.textContent = "CORE catalogue unavailable";
      instrumentFilter.appendChild(option);
    }
  }
  const availableTimeframes = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"];
  if (timeframeFilter) {
    const current = timeframeFilter.value;
    const choices = ["all", ...availableTimeframes];
    timeframeFilter.replaceChildren(...choices.map(value => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value === "all" ? "All supported" : value;
      return option;
    }));
    timeframeFilter.disabled = false;
    timeframeFilter.value = choices.includes(current) ? current : availableTimeframes[0];
  }
  const selected = instrumentFilter?.value || "";
  const readyFrames = new Set(seriesIndex.filter(item => item.symbol === selected).map(item => item.timeframe));
  setText("archive-read-label", readyFrames.size
    ? readyFrames.size + " ARCHIVED TIMEFRAMES"
    : "WAIT_DATA · NO ARCHIVED HISTORY");
}

async function loadCandles(symbol, timeframe) {
  if (!currentUserId) throw new Error("Sign in before reading the archive.");
  const { data, error } = await supabase
    .from("market_candles")
    .select("idempotency_key,provider,feed,symbol,timeframe,opened_at,closed_at,observed_at,open,high,low,close,volume,tick_volume,volume_source,close_evidence")
    .eq("symbol", symbol)
    .eq("timeframe", timeframe)
    .eq("close_evidence", "PROVIDER_ISOPEN_FALSE")
    .order("opened_at", { ascending: false })
    .limit(500);
  if (error) throw error;
  const rows = (data || []).filter(row =>
    row.symbol === symbol && row.timeframe === timeframe &&
    row.close_evidence === "PROVIDER_ISOPEN_FALSE" &&
    [row.open, row.high, row.low, row.close].every(value => safeNumber(value) !== null)
  );
  rows.sort((a, b) => Date.parse(a.opened_at) - Date.parse(b.opened_at));
  latestCandles = rows;
  latestPatterns = [];
  activeScan = null;
  activeSeries = { symbol, timeframe };
  renderCandles(rows, symbol, timeframe);
  setText("last-candle-label", rows.length ? formatTime(rows[rows.length - 1].closed_at) : "No candles");
  setText("overview-last-candle", rows.length ? formatTime(rows[rows.length - 1].closed_at) : "No candles");
  setText("chart-title", symbol + " · " + timeframe + " · " + rows.length + " CLOSED BARS");
  const latestRow = rows[rows.length - 1];
  setText("explorer-source", latestRow ? latestRow.provider + " / " + latestRow.feed : "—");
  setText("explorer-observed", latestRow ? formatTime(latestRow.observed_at) : "—");
  setText("explorer-archive", latestRow ? latestRow.close_evidence : "—");
  if (instrumentFilter) instrumentFilter.value = symbol;
  if (timeframeFilter) timeframeFilter.value = timeframe;
  setText("archive-read-label", rows.length + " VERIFIED CANDLES");
  setText("scanner-count", "SCANNING · " + rows.length + " BARS");
  const chartStatus = document.querySelector("#page-explorer .chart-panel .status-tag");
  if (chartStatus) {
    chartStatus.textContent = rows.length ? "ARCHIVE DATA LOADED" : "NO HISTORY";
    chartStatus.className = "status-tag " + (rows.length ? "connected" : "pending");
  }
  const chartEmpty = document.querySelector(".chart-empty-content");
  if (chartEmpty) {
    chartEmpty.querySelector("strong").textContent = rows.length ? "Closed-candle archive loaded" : "No candles in this series";
    chartEmpty.querySelector("small").textContent = rows.length ? "OHLC history is ready for pattern overlays." : "Choose another available instrument or timeframe.";
    chartEmpty.style.display = rows.length ? "none" : "flex";
  }
  if (rows.length) {
    try { await runPatternScan(); }
    catch (error) {
      renderPatternMeter(null);
      setText("scanner-empty-eyebrow", "SCAN UNAVAILABLE");
      setText("scanner-empty-title", "Detector service unavailable.");
      setText("scanner-empty-copy", error?.message || "The API may be waking from its free-tier sleep.");
      if (authMessage) authMessage.textContent = "Archive connected; pattern scan unavailable: " + (error?.message || "Unknown error");
    }
  } else {
    renderPatternMeter(null);
    setText("scanner-empty-eyebrow", "WAIT_DATA");
    setText("scanner-empty-title", "No archived CORE history for " + symbol + " " + timeframe + ".");
    setText("scanner-empty-copy", "This instrument is in the CORE catalogue, but SILENT CORE has not yet supplied verified closed candles for this timeframe. No pattern scan or trade plan was generated.");
  }
  return rows;
}

function renderCandles(rows, symbol, timeframe) {
  const chart = document.querySelector(".chart-empty");
  if (!chart) return;
  let svg = chart.querySelector("#archive-candle-svg");
  if (!svg) {
    svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.id = "archive-candle-svg";
    svg.setAttribute("viewBox", "0 0 1000 500");
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Verified closed-candle price history");
    svg.style.cssText = "position:absolute;inset:0;width:100%;height:100%;padding:18px 12px 28px";
    chart.appendChild(svg);
  }
  if (!rows.length) { svg.replaceChildren(); return; }
  const visible = rows.slice(-100);
  const highs = visible.map(row => Number(row.high));
  const lows = visible.map(row => Number(row.low));
  const max = Math.max(...highs), min = Math.min(...lows);
  const span = max - min || Math.max(Math.abs(max) * 0.001, 0.000001);
  const y = price => 450 - ((price - min) / span) * 410;
  const step = 980 / visible.length;
  const bodyWidth = Math.max(2, Math.min(8, step * 0.58));
  const ns = "http://www.w3.org/2000/svg";
  const nodes = [];
  for (let i = 0; i < visible.length; i++) {
    const row = visible[i];
    const open = Number(row.open), close = Number(row.close), high = Number(row.high), low = Number(row.low);
    const x = 10 + i * step + step / 2;
    const rising = close >= open;
    const color = rising ? "#62d6a3" : "#ed7d89";
    const wick = document.createElementNS(ns, "line");
    wick.setAttribute("x1", x); wick.setAttribute("x2", x);
    wick.setAttribute("y1", y(high)); wick.setAttribute("y2", y(low));
    wick.setAttribute("stroke", color); wick.setAttribute("stroke-width", "1.5");
    const body = document.createElementNS(ns, "rect");
    body.setAttribute("x", x - bodyWidth / 2);
    body.setAttribute("y", Math.min(y(open), y(close)));
    body.setAttribute("width", bodyWidth);
    body.setAttribute("height", Math.max(1.5, Math.abs(y(open) - y(close))));
    body.setAttribute("fill", color); body.setAttribute("rx", "1");
    nodes.push(wick, body);
  }
  for (const pattern of latestPatterns) {
    const stamp = pattern.formed_at || pattern.confirmed_at;
    const start = visible.findIndex(row => Date.parse(row.opened_at) >= Date.parse(stamp));
    if (start >= 0 && Number.isFinite(Number(pattern.lower)) && Number.isFinite(Number(pattern.upper))) {
      const top = y(Math.max(Number(pattern.upper), Number(pattern.lower)));
      const bottom = y(Math.min(Number(pattern.upper), Number(pattern.lower)));
      const zone = document.createElementNS(ns, "rect");
      zone.setAttribute("x", 10 + start * step);
      zone.setAttribute("y", top);
      zone.setAttribute("width", Math.max(3, 990 - (10 + start * step)));
      zone.setAttribute("height", Math.max(2, bottom - top));
      zone.setAttribute("fill", pattern.direction === "BULLISH" ? "#62d6a3" : "#ed7d89");
      zone.setAttribute("fill-opacity", "0.10");
      zone.setAttribute("stroke", pattern.direction === "BULLISH" ? "#62d6a3" : "#ed7d89");
      zone.setAttribute("stroke-opacity", "0.8");
      zone.setAttribute("stroke-dasharray", pattern.type === "STRUCTURE_BREAK" ? "5 4" : "2 3");
      nodes.push(zone);
    }
    if (Array.isArray(pattern.points) && pattern.points.length >= 5) {
      const coords = pattern.points.map(point => {
        const index = visible.findIndex(row => Date.parse(row.opened_at) >= Date.parse(point.time));
        return index < 0 ? null : (10 + index * step + step / 2) + "," + y(Number(point.price));
      }).filter(Boolean);
      if (coords.length >= 2) {
        const line = document.createElementNS(ns, "polyline");
        line.setAttribute("points", coords.join(" "));
        line.setAttribute("fill", "none");
        line.setAttribute("stroke", pattern.direction === "BULLISH" ? "#62d6a3" : "#ed7d89");
        line.setAttribute("stroke-width", "2.5");
        line.setAttribute("stroke-linejoin", "round");
        nodes.push(line);
      }
    }
  }
  svg.replaceChildren(...nodes);
  const axis = chart.querySelector(".axis-labels");
  if (axis) {
    axis.firstElementChild.textContent = "HIGH " + max.toPrecision(7) + " / LOW " + min.toPrecision(7);
    axis.lastElementChild.textContent = formatTime(visible[visible.length - 1].closed_at);
  }
}

function renderPatternMeter(result) {
  const meter = byId("pattern-direction-meter");
  const positionNode = byId("pattern-meter-label");
  const reasonNode = byId("pattern-meter-reason");
  const statusNode = byId("pattern-meter-status");
  const supplied = result?.directional_meter || {};
  const fresh = result?.status === "ANALYZED" && Number(result?.candle_count) >= 20;
  const score = fresh && Number.isFinite(Number(supplied.score)) ? Number(supplied.score) : 0;
  const position = fresh ? (supplied.position || "WAIT / UNASSESSED") : "WAIT / UNASSESSED";
  const displayPosition = ({
    "STRONG BUY": "STRONG BULLISH EVIDENCE",
    "BUY": "BULLISH EVIDENCE",
    "STRONG SELL": "STRONG BEARISH EVIDENCE",
    "SELL": "BEARISH EVIDENCE",
    "NEUTRAL": "BALANCED EVIDENCE",
    "WAIT / UNASSESSED": "WAIT / UNASSESSED",
  })[position] || position;
  const classes = {
    "STRONG SELL": "meter-reading-strong-sell", "SELL": "meter-reading-sell",
    "NEUTRAL": "meter-reading-neutral", "BUY": "meter-reading-buy",
    "STRONG BUY": "meter-reading-strong-buy", "WAIT / UNASSESSED": "meter-reading-wait",
  };
  if (meter) {
    meter.className = "direction-meter " + (classes[position] || classes["WAIT / UNASSESSED"]);
    meter.style.setProperty("--meter-position", ((score + 100) / 200 * 100) + "%");
    meter.setAttribute("aria-label", position + ", score " + score);
    meter.dataset.evidenceState = supplied.evidence_state || "NO_EVIDENCE";
  }
  if (positionNode) positionNode.textContent = displayPosition + (fresh && Math.abs(score) > 0 ? " · " + score.toFixed(0) : "");
  if (reasonNode) {
    const gate = result?.pattern_signal || {};
    const evidenceReason = supplied.reason || "Waiting for fresh closed-candle pattern or pivot-zone evidence.";
    const validationReason = "Strategy signal gate: " + (gate.position || "WAIT") +
      " · " + Number(gate.qualified_patterns?.length || 0) + " validated families" +
      " · " + Number(gate.ignored_unvalidated_count || 0) +
      " provisional/unvalidated detector findings excluded from qualified trade signals. Any Entry/TP/SL levels shown below remain provisional until validated.";
    reasonNode.textContent = evidenceReason + " " + validationReason;
  }
  if (statusNode) {
    const state = fresh ? (supplied.evidence_state || "NO EVIDENCE") : "WAIT";
    statusNode.textContent = state;
    statusNode.className = "status-tag " + (fresh && state !== "NO_EVIDENCE" ? "connected" : "pending");
  }
}

function renderPatternTradePlan(pattern) {
  const plan = pattern?.trade_plan || ((!pattern || activeScan?.trade_plan?.status !== "CONDITIONAL") ? activeScan?.trade_plan : null);
  const valid = Boolean(plan &&
    ["CONDITIONAL", "PROVISIONAL"].includes(plan.status) &&
    [plan.entry, plan.tp1, plan.tp2, plan.sl].every(value => Number.isFinite(Number(value))));
  const qualified = valid && plan.status === "CONDITIONAL";
  setText("pattern-plan-status", qualified
    ? "CONDITIONAL · " + (plan.direction || "DIRECTION")
    : valid ? "PROVISIONAL · NOT VALIDATED · " + (plan.direction || "DIRECTION")
      : "WAIT / UNASSESSED");
  setText("pattern-plan-entry", valid ? formatPrice(plan.entry) : "—");
  setText("pattern-plan-tp1", valid ? formatPrice(plan.tp1) : "—");
  setText("pattern-plan-tp2", valid ? formatPrice(plan.tp2) : "—");
  setText("pattern-plan-sl", valid ? formatPrice(plan.sl) : "—");
  const pivotScore = activeScan?.pivot_score;
  const scoreNote = pivotScore
    ? " Pivot confluence " + Number(pivotScore.score).toFixed(0) + "/100 (" +
      (pivotScore.state || "UNASSESSED") + "); heuristic evidence, not a probability or backtest."
    : "";
  setText("pattern-plan-note", (valid
    ? "Entry from latest confirmed close; buffered SL and targets from confirmed structure / pivot levels. " +
      "R:R TP1 " + plan.risk_reward_1 + ":1 · TP2 " + plan.risk_reward_2 +
      ":1. MTF " + Object.values(plan.timeframes || {}).join(" / ") + ". Operative pivots: " +
      (plan.pivot_primary_period || activeScan?.pivot_primary_timeframe || "—") +
      ". Pivot families: " + (plan.pivot_families || []).join(", ") +
      ". Daily/weekly levels are context and target references. " +
      (qualified
        ? "Backtest-qualified conditional research levels; not orders."
        : "PROVISIONAL RESEARCH LEVELS ONLY: no qualifying strategy-backtest record has authorized this pattern. Do not treat these levels as a qualified trade signal or order.")
    : (plan?.reason || "No valid confirmed multi-timeframe, pivot and structural geometry. Entry, TP1, TP2 and SL remain unavailable.")) + scoreNote);

  const mtfNode = byId("pattern-mtf-status");
  if (mtfNode) {
    mtfNode.replaceChildren();
    const frames = activeScan?.timeframes || {};
    const states = activeScan?.timeframe_status || {};
    for (const [role, frame] of Object.entries(frames)) {
      const item = document.createElement("span");
      const state = states[frame];
      item.className = "plan-context-item " + (state?.available && !state?.stale ? "ready" : "waiting");
      item.textContent = role.toUpperCase() + " · " + frame + " · " +
        (state?.stale ? "STALE" : state?.available ? "READY" : "MISSING");
      mtfNode.appendChild(item);
    }
    if (!Object.keys(frames).length) mtfNode.textContent = "Run a scan to inspect timeframe alignment.";
    if (plan?.mtf) {
      const alignment = document.createElement("small");
      alignment.textContent = "Bias: " + (plan.mtf.bias || "—") +
        " · Structure: " + (plan.mtf.structure || "—") +
        (plan.premium_discount ? " · " + plan.premium_discount.location : "");
      mtfNode.appendChild(alignment);
    }
  }
  const pivotNode = byId("pattern-pivot-levels");
  if (pivotNode) {
    pivotNode.replaceChildren();
    const levels = activeScan?.pivot_levels || [];
    const keys = [...new Set(levels.map(level => (level.period || "UNSPECIFIED") + "|" + level.family))];
    const levelOrder = ["P", "S1", "R1", "S2", "R2", "S3", "R3", "S4", "R4"];
    keys.sort((a, b) => {
      const order = period => period.startsWith("INTRADAY_") ? 0 : period === "DAILY" ? 1 : 2;
      return order(a.split("|")[0]) - order(b.split("|")[0]) || a.localeCompare(b);
    });
    for (const key of keys) {
      const [period, family] = key.split("|");
      const group = document.createElement("div");
      group.className = "pivot-family";
      const name = document.createElement("strong");
      name.textContent = period.replace("INTRADAY_", "") + " · " + family;
      const values = document.createElement("span");
      values.textContent = levels.filter(level => (level.period || "UNSPECIFIED") === period &&
        level.family === family)
        .sort((a, b) => levelOrder.indexOf(a.level) - levelOrder.indexOf(b.level))
        .map(level => level.level + " " + formatPrice(level.price)).join(" · ");
      group.append(name, values);
      pivotNode.appendChild(group);
    }
    if (!levels.length) {
      pivotNode.textContent = "No completed style-matched pivot source is available. Macro daily/weekly pivots cannot substitute for the selected execution-style pivot.";
    }
  }
  const pivotScoreNode = byId("pattern-pivot-score");
  if (pivotScoreNode) {
    const score = activeScan?.pivot_score;
    pivotScoreNode.replaceChildren();
    const value = document.createElement("strong");
    value.textContent = score && Number.isFinite(Number(score.score))
      ? Number(score.score).toFixed(0) + " / 100 · " + (score.state || "UNASSESSED")
      : "WAIT / UNASSESSED";
    const detail = document.createElement("span");
    detail.textContent = score?.components
      ? Object.entries(score.components).map(([key, points]) =>
          key.replaceAll("_", " ") + " " + Number(points).toFixed(0)
        ).join(" · ") + " — " + (score.methodology || "Evidence score only.")
      : (score?.reason || "Waiting for verified style-specific pivots, patterns and structure.");
    pivotScoreNode.append(value, detail);
  }

  const contextNode = byId("pattern-market-context");
  if (contextNode) {
    contextNode.replaceChildren();
    const context = activeScan?.market_context;
    if (context && context.status !== "WAIT") {
      const rows = [
        ["ADX", context.adx == null ? "—" : context.adx + " · " + (context.trend_strength_context_only || "CONTEXT")],
        ["DMI", (context.dmi_bias || "—") + " · +DI " + (context.plus_di ?? "—") + " / −DI " + (context.minus_di ?? "—")],
      ];
      const flow = context.flow || {};
      if (flow.poc != null) rows.push(["POC", formatPrice(flow.poc) + " · candle-volume proxy"]);
      if (flow.cvd_proxy_percent != null) rows.push(["CVD PROXY", Number(flow.cvd_proxy_percent).toFixed(1) + "% · not true order flow"]);
      if (flow.anchored_vwap != null) rows.push(["ANCHORED VWAP", formatPrice(flow.anchored_vwap)]);
      for (const [label, value] of rows) {
        const row = document.createElement("div");
        row.className = "market-context-row";
        const key = document.createElement("span");
        key.textContent = label;
        const val = document.createElement("strong");
        val.textContent = value;
        row.append(key, val);
        contextNode.appendChild(row);
      }
      const note = document.createElement("small");
      note.textContent = (context.limitations || []).join(" ");
      contextNode.appendChild(note);
    } else {
      contextNode.textContent = context?.reason || "Volume fields unavailable or candle history too short.";
    }
  }
}

function formatPrice(value) {
  const number = safeNumber(value);
  return number === null ? "—" : number.toLocaleString("en-US", { maximumSignificantDigits: 9 });
}

function renderPatternRows() {
  const body = byId("scanner-rows");
  if (!body) return;
  const family = document.querySelector("[data-family].selected")?.dataset.family || "all";
  const state = byId("state-filter")?.value || "all";
  const visible = latestPatterns.filter(pattern => {
    const type = pattern.type || "";
    const group = type === "CANDLESTICK" ? "candlestick" : type === "HARMONIC" ? "harmonic" :
      ["FAIR_VALUE_GAP", "ORDER_BLOCK", "STRUCTURE_BREAK"].includes(type) ? "smc" : "all";
    return (family === "all" || family === group) && (state === "all" || state === pattern.status);
  });
  body.replaceChildren();
  if (!visible.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.className = "table-empty";
    cell.textContent = latestPatterns.length ? "No detections match the selected filters." : "No patterns detected in the latest closed-candle scan.";
    row.appendChild(cell);
    body.appendChild(row);
  } else {
    for (const pattern of visible) {
      const row = document.createElement("tr");
      const values = [activeSeries?.symbol || "—", pattern.name || pattern.type,
        activeSeries?.timeframe || "—", pattern.status || "UNVERIFIED",
        pattern.trade_plan ? "CONDITIONAL PLAN" : "WAIT / NO PLAN", formatTime(pattern.confirmed_at)];
      values.forEach(value => {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
      });
      row.addEventListener("click", () => {
        const panel = document.querySelector(".detail-panel");
        if (panel) {
          const heading = panel.querySelector("h3");
          const summary = panel.querySelector("p");
          if (heading) heading.textContent = pattern.name || pattern.type;
          if (summary) summary.textContent = (pattern.evidence || pattern.limitations || []).join(" ") ||
            (pattern.status || "UNVERIFIED") + " · Native detector output from confirmed archive candles.";
          const values = panel.querySelectorAll(".detail-row strong");
          if (values[0]) values[0].textContent = formatTime(pattern.formed_at);
          if (values[1]) values[1].textContent = formatTime(pattern.confirmed_at);
          if (values[2]) values[2].textContent = formatTime(pattern.confirmed_at);
          if (values[3]) values[3].textContent = pattern.status === "INVALIDATED" ? "Invalidated" : "Not supplied by this detector";
          if (values[4]) values[4].textContent = pattern.detector_id || "Native detector";
        }
        setText("chart-title", (activeSeries?.symbol || "") + " · " + (pattern.name || pattern.type));
        setText("explorer-source", pattern.detector_id || "Native detector");
        setText("explorer-observed", formatTime(pattern.confirmed_at));
        setText("explorer-archive", pattern.status || "UNVERIFIED");
        renderPatternTradePlan(pattern);
        showPage("explorer");
      });
      body.appendChild(row);
    }
  }
  setText("scanner-count", visible.length + " DETECTIONS · " + latestPatterns.length + " TOTAL");
}

async function runPatternScan() {
  if (!currentUserId || !activeSeries) { renderPatternMeter(null); return; }
  setText("scanner-empty-eyebrow", "RUNNING NATIVE DETECTORS");
  setText("scanner-empty-title", "Scanning confirmed candles…");
  setText("scanner-empty-copy", "Checking the authenticated SILENT CORE archive with closed-candle detector implementations.");
  const { data, error } = await supabase.auth.getSession();
  if (error) throw error;
  if (!data.session?.access_token) throw new Error("Your Supabase session expired. Sign in again.");
  const response = await fetch(PATTERN_API_URL + "/v1/scan", {
    method: "POST",
    headers: { "Authorization": "Bearer " + data.session.access_token, "Content-Type": "application/json" },
    body: JSON.stringify({ symbol: activeSeries.symbol, timeframe: activeSeries.timeframe, trading_style: tradingStyleFilter?.value || "CLASSIC_INTRADAY", limit: 500 }),
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.detail || "Pattern scan request failed (" + response.status + ").");
  activeScan = result;
  latestPatterns = Array.isArray(result.patterns) ? result.patterns : [];
  renderPatternMeter(result);
  renderPatternTradePlan(latestPatterns.find(item => item.trade_plan) || null);
  const stale = result.status === "STALE_DATA";
  setText("scanner-empty-eyebrow", stale ? "STALE ARCHIVE" : "NATIVE DETECTOR RESULT");
  setText("scanner-empty-title", stale ? "Historical findings only." :
    result.status === "WAIT_DATA" ? "Data not suitable for scanning." :
    latestPatterns.length ? latestPatterns.length + " patterns detected." : "No qualifying pattern found.");
  setText("scanner-empty-copy", stale
    ? "The latest archived observation is stale. Findings are historical context, not live confirmations."
    : result.status === "WAIT_DATA" ? (result.reasons || ["The archive does not meet scan requirements."]).join(" ")
    : "Scanned " + result.candle_count + " provider-confirmed closed candles from " +
      (result.provider || "unknown provider") + ". No unclosed candles were used.");
  const empty = document.querySelector("#page-scanner .empty-state");
  if (empty) empty.style.display = latestPatterns.length ? "none" : "";
  renderPatternRows();
  if (latestCandles.length && activeSeries) renderCandles(latestCandles, activeSeries.symbol, activeSeries.timeframe);
  return result;
}

async function chooseSeries() {
  if (!seriesIndex.length && !coreCatalogue.length) return;
  const symbol = (instrumentFilter?.value || coreCatalogue[0]?.symbol || seriesIndex[0]?.symbol || "").trim().toUpperCase();
  if (!symbol) return;
  const selectedStyle = tradingStyleFilter?.value || "CLASSIC_INTRADAY";
  const timeframe = STYLE_FRAMES[selectedStyle]?.entry || "5m";
  return loadCandles(symbol, timeframe);
}

async function refreshActiveScan(trigger = "automatic") {
  if (!currentUserId || !activeSeries || automaticRefreshInFlight || document.visibilityState === "hidden") return;
  automaticRefreshInFlight = true;
  const selected = { ...activeSeries };
  try {
    await fetchSeriesIndex();
    if (!currentUserId || !activeSeries || activeSeries.symbol !== selected.symbol || activeSeries.timeframe !== selected.timeframe) return;
    await loadCandles(selected.symbol, selected.timeframe);
    setText("last-candle-label", "Auto-updated · " + formatTime(latestCandles.at(-1)?.closed_at));
  } catch (error) {
    console.error("Automatic pattern scan refresh failed (" + trigger + ")", error);
    setText("last-candle-label", "Auto-check failed · retrying");
  } finally {
    automaticRefreshInFlight = false;
  }
}

async function connectArchive(session) {
  const user = session?.user;
  if (!user?.id) throw new Error("Supabase session has no authenticated user.");
  if (currentUserId === user.id && archiveChannel) return;
  if (archiveChannel) {
    await supabase.removeChannel(archiveChannel);
    archiveChannel = null;
  }
  currentUserId = user.id;
  realtimeReady = false;
  setConnectionState("CONNECTING", "Signed in. Checking your SILENT CORE candle archive…");
  setText("auth-user-label", user.email || "Authenticated");
  connectButton.hidden = true;
  disconnectButton.hidden = false;
  const series = await fetchSeriesIndex();
  setText("overview-archive-state", series.length ? series.length + " archived series found" : "No candles for this account");
  if (series.length) await chooseSeries();
  else {
    setText("chart-title", "No CORE candles found for this account");
    setText("archive-read-label", "0 SERIES FOUND");
  }
  const topic = "user:" + user.id + ":market-candles";
  archiveChannel = supabase.channel(topic, {
    config: { private: true, broadcast: { ack: true, self: false } },
  });
  archiveChannel
    .on("broadcast", { event: "candles_archived" }, async message => {
      const payload = message?.payload || {};
      if (typeof payload.symbol !== "string" || typeof payload.timeframe !== "string") return;
      setText("last-candle-label", "Broadcast received · refreshing…");
      try {
        await fetchSeriesIndex();
        // Any new timeframe for the selected symbol can change its MTF alignment.
        if (activeSeries && activeSeries.symbol === payload.symbol) {
          await refreshActiveScan("CORE Realtime " + payload.timeframe);
        }
        setText("last-candle-label", formatTime(payload.latestClosedAt));
      } catch (error) {
        setText("last-candle-label", "Refresh failed");
        console.error("CORE archive refresh failed", error);
      }
    })
    .subscribe(status => {
      if (status === "SUBSCRIBED") {
        realtimeReady = true;
        setText("realtime-label", "PRIVATE CHANNEL SUBSCRIBED");
        setConnectionState("CONNECTED", "Authenticated archive read is active. Private Realtime subscription is confirmed.");
      } else if (status === "CHANNEL_ERROR" || status === "TIMED_OUT" || status === "CLOSED") {
        realtimeReady = false;
        setText("realtime-label", "CHANNEL " + status);
        setConnectionState("ARCHIVE ONLY", "Historical archive reads are available, but private Realtime delivery is not currently confirmed.");
      }
    });
  setText("realtime-label", "SUBSCRIBING…");
  setText("sidebar-core-status", "Archive loaded");
  if (!series.length) setConnectionState("ARCHIVE ONLY", "Authentication succeeded, but no owner-scoped CORE candles were found yet.");
  const scannerEyebrow = byId("scanner-empty-eyebrow");
  const scannerTitle = byId("scanner-empty-title");
  const scannerCopy = byId("scanner-empty-copy");
  if (scannerEyebrow) scannerEyebrow.textContent = series.length ? "CLOSED CANDLE ARCHIVE CONNECTED" : "NO ARCHIVE HISTORY";
  if (scannerTitle) scannerTitle.textContent = series.length ? "Market data is ready. Detection engine is next." : "No CORE candles found yet.";
  if (scannerCopy) scannerCopy.textContent = series.length
    ? "Authenticated closed candles are available. Select a trading style to run its required multi-timeframe pattern and pivot analysis."
    : "Authentication succeeded, but this account has no archived SILENT CORE candle series yet.";
}

async function disconnectArchive() {
  if (archiveChannel) await supabase.removeChannel(archiveChannel);
  archiveChannel = null;
  currentUserId = null;
  activeSeries = null;
  latestCandles = [];
  seriesIndex = [];
  realtimeReady = false;
  await supabase.auth.signOut();
  setConnectionState("SIGNED OUT", "Sign in with the same account used by SILENT CORE to read its private candle archive.");
  setText("auth-user-label", "Not signed in");
  setText("archive-read-label", "Not checked");
  setText("realtime-label", "Not checked");
  setText("last-candle-label", "—");
  connectButton.hidden = false;
  disconnectButton.hidden = true;
}

authForm?.addEventListener("submit", async event => {
  event.preventDefault();
  const email = byId("core-email").value.trim();
  const password = byId("core-password").value;
  if (!email || !password) return;
  connectButton.disabled = true;
  connectButton.textContent = "Connecting…";
  authMessage.textContent = "Authenticating with Supabase…";
  try {
    const { data, error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) throw error;
    if (!data.session) throw new Error("Authentication returned no active session.");
    await connectArchive(data.session);
    byId("core-password").value = "";
  } catch (error) {
    console.error("CORE archive sign-in failed", error);
    authMessage.textContent = "Connection failed: " + (error?.message || "Check the account and try again.");
    setConnectionState("SIGN-IN FAILED");
  } finally {
    connectButton.disabled = false;
    connectButton.textContent = "Connect to SILENT CORE";
  }
});
disconnectButton?.addEventListener("click", () => disconnectArchive().catch(error => {
  authMessage.textContent = "Sign-out error: " + (error?.message || "Unknown error");
}));

const familyButtons = [...document.querySelectorAll("[data-family]")];
familyButtons.forEach(button => button.addEventListener("click", () => {
  familyButtons.forEach(item => item.classList.toggle("selected", item === button));
  renderPatternRows();
}));
[instrumentFilter].filter(Boolean).forEach(control => {
  control.addEventListener("change", () => chooseSeries().catch(error => {
    authMessage.textContent = "Could not load selected series: " + (error?.message || "Unknown error");
  }));
});

tradingStyleFilter?.addEventListener("change", () => chooseSeries().catch(error => {
  if (authMessage) authMessage.textContent = "Could not apply trading style: " + (error?.message || "Unknown error");
}));

// Realtime is primary; this 60-second visible-page poll is a fallback if a broadcast is missed.
window.setInterval(() => {
  if (document.visibilityState === "visible" && currentUserId && activeSeries) {
    refreshActiveScan("60-second fallback poll");
  }
}, 60_000);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && currentUserId && activeSeries) {
    refreshActiveScan("tab became visible");
  }
});

byId("scan-now-button")?.addEventListener("click", () => runPatternScan().catch(error => {
  setText("scanner-empty-eyebrow", "SCAN UNAVAILABLE");
  setText("scanner-empty-title", "Detector service unavailable.");
  setText("scanner-empty-copy", error?.message || "Try again after the API service wakes.");
  if (authMessage) authMessage.textContent = "Pattern scan: " + (error?.message || "Unknown error");
}));
byId("state-filter")?.addEventListener("change", renderPatternRows);

let installPrompt = null;
const installButton = byId("install-button");
window.addEventListener("beforeinstallprompt", event => {
  event.preventDefault(); installPrompt = event; installButton.hidden = false;
});
installButton?.addEventListener("click", async () => {
  if (!installPrompt) return;
  installPrompt.prompt();
  await installPrompt.userChoice;
  installPrompt = null; installButton.hidden = true;
});
if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
  window.addEventListener("load", () => navigator.serviceWorker.register("./sw.js").catch(() => {}));
}

(async () => {
  const { data, error } = await supabase.auth.getSession();
  if (error) {
    setConnectionState("AUTH ERROR", error.message);
    return;
  }
  if (data.session) {
    try { await connectArchive(data.session); }
    catch (failure) {
      console.error("CORE archive startup failed", failure);
      setConnectionState("ARCHIVE ERROR", failure?.message || "Could not load archive.");
    }
  }
  supabase.auth.onAuthStateChange((event, session) => {
    if (event === "SIGNED_OUT") {
      currentUserId = null;
      if (archiveChannel) supabase.removeChannel(archiveChannel);
      archiveChannel = null;
      setConnectionState("SIGNED OUT");
      setText("auth-user-label", "Not signed in");
      setText("archive-read-label", "Not checked");
      setText("realtime-label", "Not checked");
      connectButton.hidden = false;
      disconnectButton.hidden = true;
    } else if (event === "TOKEN_REFRESHED" && session && currentUserId === session.user.id) {
      setText("auth-user-label", session.user.email || "Authenticated · refreshed");
    }
  });
})();