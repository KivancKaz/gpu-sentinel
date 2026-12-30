// Data is kept in memory. Elapsed time, not sample index, determines position.
const series = {
  load: ["GPU", "%", "--lime"],
  vram_pct: ["VRAM", "%", "--vram"],
  temp_c: ["GPU °C", " °C", "--temp"],
  power_w: ["GPU W", " W", "--power"],
  cpu: ["CPU", "%", "--cpu"],
  ram_pct: ["RAM", "%", "--ram"],
};
let field = "load",
  period = 120,
  cursor = null;
const graph = $("chart");
const themeColor = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
for (const [key, [title, , color]] of Object.entries(series)) {
  const button = document.createElement("button");
  button.textContent = title;
  button.dataset.field = key;
  button.style.setProperty("--ink", "var(" + color + ")");
  button.onclick = () => {
    field = key;
    cursor = null;
    chart();
  };
  $("series").append(button);
}
for (const b of $("period").children)
  b.onclick = () => {
    period = Number(b.value);
    cursor = null;
    chart();
  };
function canvasContext(el) {
  const w = el.clientWidth,
    h = el.clientHeight,
    d = Math.min(3, window.devicePixelRatio || 1);
  if (!w || !h) return;
  el.width = Math.round(w * d);
  el.height = Math.round(h * d);
  const ctx = el.getContext("2d");
  ctx.scale(d, d);
  return { w, h, ctx };
}
function trace(ctx, points, color, bottom, mini) {
  if (!points.length) return;
  const fill = ctx.createLinearGradient(0, 0, 0, bottom);
  fill.addColorStop(0, color + "55");
  fill.addColorStop(1, color + "00");
  ctx.beginPath();
  ctx.moveTo(...points[0]);
  for (const [x, y] of points.slice(1)) ctx.lineTo(x, y);
  ctx.lineWidth = mini ? 1.5 : 2.2;
  ctx.strokeStyle = color;
  ctx.lineJoin = "round";
  ctx.stroke();
  const [lastX, lastY] = points.at(-1);
  ctx.lineTo(lastX, bottom);
  ctx.lineTo(points[0][0], bottom);
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.beginPath();
  ctx.arc(lastX, lastY, mini ? 1.8 : 3.2, 0, Math.PI * 2);
  ctx.fillStyle = color;
  ctx.fill();
}
function paint(ctx, rows, key, x, y, bottom, mini = false) {
  let points = [],
    prev = null;
  for (const r of rows) {
    const stamp = Date.parse(r.time);
    if (!valid(r[key]) || (prev !== null && stamp - prev > 8000)) {
      trace(ctx, points, themeColor(series[key][2]), bottom, mini);
      points = [];
    }
    if (valid(r[key])) points.push([x(stamp), y(r[key])]);
    prev = stamp;
  }
  trace(ctx, points, themeColor(series[key][2]), bottom, mini);
}
function chart() {
  updateLab();
  const surface = canvasContext(graph);
  if (!surface) return;
  const { w, h, ctx } = surface;
  const [title, unit, colorKey] = series[field];
  const color = themeColor(colorKey);
  const end = Date.parse(historyRows.at(-1)?.time) || Date.now(),
    start = end - period * 1000;
  const rows = historyRows.filter(
    (r) => Date.parse(r.time) > start && Date.parse(r.time) <= end,
  );
  const values = rows.map((r) => r[field]).filter(valid);
  const limit =
    field === "load"
      ? +$("max").value
      : field === "temp_c"
        ? +$("hot").value
        : field === "vram_pct" && card()?.total
          ? 100 * (1 - $("min").value / card().total)
          : null;
  const top =
    field === "power_w"
      ? Math.max(100, Math.ceil(Math.max(...values) / 100) * 100)
      : field === "temp_c"
        ? Math.max(100, Math.ceil(Math.max(...values) / 20) * 20)
        : 100;
  const x = (stamp) => 43 + ((w - 51) * (stamp - start)) / (end - start),
    base = h - 23;
  const y = (n) => base - ((base - 12) * n) / top;
  const label = (n) =>
    fmt(n, unit, field === "vram_pct" || field === "power_w" ? 1 : 0);
  const timeText = (stamp) =>
    new Date(stamp).toLocaleTimeString(lang, {
      hourCycle: "h23",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  const latest = rows.at(-1)?.[field];
  put("load", label(latest));
  $("load").style.color = color;
  graph.setAttribute("aria-label", title + " " + label(latest));
  put("range", rows.length + " / " + period / 2);
  put(
    "peak",
    values.length
      ? "↓ " +
          label(Math.min(...values)) +
          "   ·   Ø " +
          label(values.reduce((a, b) => a + b, 0) / values.length) +
          "   ·   ↑ " +
          label(Math.max(...values))
      : "—",
  );
  for (const b of $("series").children)
    b.setAttribute("aria-pressed", b.dataset.field === field);
  for (const b of $("period").children)
    b.setAttribute("aria-pressed", Number(b.value) === period);
  ctx.font = "11px ui-monospace,monospace";
  ctx.fillStyle = themeColor("--dim");
  ctx.strokeStyle = themeColor("--line");
  ctx.setLineDash([3, 4]);
  for (let i = 0; i <= 4; i++) {
    const n = (i * top) / 4;
    ctx.fillText(String(n), 2, y(n) + 4);
    ctx.beginPath();
    ctx.moveTo(42, y(n));
    ctx.lineTo(w - 6, y(n));
    ctx.stroke();
  }
  const count = w < 450 ? 2 : 4;
  for (let i = 0; i <= count; i++) {
    const stamp = start + ((end - start) * i) / count;
    ctx.textAlign = i === 0 ? "left" : i === count ? "right" : "center";
    ctx.fillText(timeText(stamp), x(stamp), h - 3);
  }
  ctx.setLineDash([]);
  if (valid(limit) && limit >= 0 && limit <= top) {
    ctx.strokeStyle = themeColor("--warn") + "aa";
    ctx.setLineDash([6, 5]);
    ctx.beginPath();
    ctx.moveTo(43, y(limit));
    ctx.lineTo(w - 6, y(limit));
    ctx.stroke();
    ctx.setLineDash([]);
  }
  put("lineLabel", valid(limit) && limit >= 0 ? t(4) + " " + label(limit) : "");
  if (!values.length) {
    ctx.textAlign = "center";
    ctx.fillText(t(8), w / 2, h / 2);
  }
  paint(ctx, rows, field, x, y, base);
  $("point").hidden = true;
  if (cursor !== null && rows.length) {
    const nearest = rows.reduce((a, b) =>
      Math.abs(Date.parse(a.time) - cursor) <=
      Math.abs(Date.parse(b.time) - cursor)
        ? a
        : b,
    );
    const xx = x(Date.parse(nearest.time));
    ctx.strokeStyle = themeColor("--dim") + "88";
    ctx.beginPath();
    ctx.moveTo(xx, 7);
    ctx.lineTo(xx, base);
    ctx.stroke();
    put(
      "point",
      timeText(nearest.time) +
        " · " +
        label(nearest[field]) +
        (field === "load" ? " · " + fmt(nearest.temp_c, " °C") : ""),
    );
    $("point").hidden = false;
    $("point").style.left =
      Math.max(0, Math.min(w - $("point").offsetWidth, xx - 70)) + "px";
  }
  ["vram_pct", "temp_c", "cpu", "ram_pct"].forEach((k, i) => {
    const mini = canvasContext($("spark" + i));
    if (!mini) return;
    paint(
      mini.ctx,
      rows,
      k,
      (stamp) => 3 + ((mini.w - 6) * (stamp - start)) / (end - start),
      (v) => mini.h - 3 - ((mini.h - 6) * Math.min(100, v)) / 100,
      mini.h,
      true,
    );
  });
}
graph.onpointermove = graph.onpointerdown = (e) => {
  const end = Date.parse(historyRows.at(-1)?.time);
  if (!valid(end)) return;
  cursor =
    end -
    period *
      1000 *
      (1 -
        Math.min(
          1,
          Math.max(
            0,
            (e.clientX - graph.getBoundingClientRect().left - 43) /
              (graph.clientWidth - 51),
          ),
        ));
  chart();
};
graph.onpointerleave = graph.onblur = () => {
  cursor = null;
  chart();
};
graph.onkeydown = (e) => {
  if (e.key === "Escape") {
    cursor = null;
    chart();
    return;
  }
  if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
  e.preventDefault();
  const stamps = historyRows
    .map((r) => Date.parse(r.time))
    .filter((x) => x > Date.parse(historyRows.at(-1)?.time) - period * 1000);
  if (!stamps.length) return;
  cursor =
    e.key === "ArrowLeft"
      ? (stamps.filter((x) => x < (cursor ?? Infinity)).at(-1) ?? stamps[0])
      : (stamps.find((x) => x > (cursor ?? 0)) ?? stamps.at(-1));
  chart();
};

// Replay only the three visible thresholds. Do not infer time beyond a sample.
function windowReplay(samples, limits, seconds, grace) {
  const runs = [];
  let start = null, end = null;
  function finish() {
    if (start !== null) {
      const available = (end - start) / 1000 - grace;
      if (available > 0) runs.push(available);
    }
    start = end = null;
  }
  for (const row of samples) {
    const at = Date.parse(row.time);
    if (![at, row.load, row.free_mib, row.temp_c].every(Number.isFinite) ||
        row.load > limits.max_load || row.free_mib < limits.min_free ||
        row.temp_c >= limits.max_temp) {
      finish();
      continue;
    }
    if (end !== null && (at <= end || at - end > 8000)) finish();
    if (start === null) start = at;
    end = at;
  }
  finish();
  const slots = size => runs.reduce((n, time) => n + Math.floor(time / size), 0);
  return {
    windows: runs.length,
    longest: Math.floor(Math.max(0, ...runs)),
    whole: slots(seconds),
    split: Math.floor(slots(seconds / 2) / 2),
  };
}

function updateLab() {
  const tr = lang === "tr";
  const duration = +$("labDuration").value;
  const r = windowReplay(historyRows, profile(), duration, +$("labDelay").value);
  put("labTitle", tr ? "Boşluk deneyi" : "Idle window lab");
  put("labCount", historyRows.length + (tr ? " ölçüm" : " samples"));
  put("durationLabel", tr ? "İş (sn)" : "Job (s)");
  put("delayLabel", tr ? "Bekleme (sn)" : "Grace (s)");
  put("labStats", tr ? r.windows + " uygun aralık · en uzun " + r.longest + " sn"
    : r.windows + " usable windows · longest " + r.longest + " s");
  put("labCompare", tr ? "Tek parça: " + r.whole + " iş · İki yarım: " + r.split + " iş"
    : "Whole: " + r.whole + " jobs · Two halves: " + r.split + " jobs");
  put("labNote", tr ? "Geçmiş üç sensör eşiğine göre incelenir. İki yarım farklı aralıklarda çalışabilir. Ek yük, süreç kuralları ve gece modu hariç. İş başlatılmaz."
    : "Past samples using the three sliders. Halves can run in separate windows. Ignores overhead, app rules and night mode. No jobs are launched.");
}
$("labDuration").onchange = $("labDelay").onchange = updateLab;
