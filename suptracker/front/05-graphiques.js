// ---- SVG primitives --------------------------------------------------------
// R4 (owner, 2026-11-12): colour carries a meaning only for the zones (--zone-*), the bac routes (--voie-*) and the accent. Every other
// series is drawn with the neutral data ramp (--c1 darkest .. --c6 lightest, hue-biased like the page's neutrals) and, on a line chart,
// told apart by its dash pattern too (the legend draws the same dash): never a zone's colour on a chart that is not about zones.
const COLORS = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)", "var(--c6)"];
const DASHES = ["", "6 4", "2 3", "8 3 2 3", "4 2", "1 3"];
const seriesDash = (s, i) => (s.dash !== undefined ? s.dash : s.color ? "" : DASHES[i % DASHES.length]);   // own colour: solid, unless it says
// every chart has an accessible name: its series and its years (role="img" alone is announced as an unnamed image)
const chartName = (names, years) => `Graphique : ${names.filter(Boolean).join(", ")}${years && years.length ? ` (${years[0]}–${years[years.length - 1]})` : ""}`;

// step 10 (audit 9, 2): the values a chart draws, in a folded table (a phone has no hover, a screen reader no picture)
function chartTable(names, years, cell) {
  if (!years.length || !names.length) return "";
  return `<details class="chart-vals"><summary>Voir les chiffres<span class="sr-only"> : ${esc(names.join(", "))}</span></summary><div class="scroll"><table>
    <tr><th scope="col">Année</th>${names.map((n) => `<th scope="col">${esc(n)}</th>`).join("")}</tr>
    ${years.map((yr, i) => `<tr><th scope="row">${esc(yr)}</th>${names.map((_, k) => `<td>${cell(k, i)}</td>`).join("")}</tr>`).join("")}</table></div></details>`;
}
const PHONE_CHART = () => typeof narrow === "function" && narrow();   // a phone draws taller charts (bigger text once scaled)
function lineChart(years, series, { yMax = 100, unit = "%", h = PHONE_CHART() ? 230 : 180, band = null, ranges = [], cut = -1 } = {}) {
  const W = 440, H = h, L = unit === "%" ? 48 : 36, R = 10, T = 10, B = 24;
  const P = 24;  // keep end points clear of the y-axis labels and the right edge
  const x = (i) => L + P + (years.length === 1 ? (W - L - R - 2 * P) / 2 : i * (W - L - R - 2 * P) / (years.length - 1));
  const max = yMax ?? Math.max(1, ...series.flatMap((s) => s.values.filter((v) => v != null)), ...ranges.map((r) => r.hi));
  const y = (v) => T + (H - T - B) * (1 - v / max);
  let g = "", tags = "";                                     // tags: the student's word at the end of their line, drawn last
  for (let k = 0; k <= 4; k++) {
    const v = max * k / 4;
    g += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 4}" y="${y(v) + 4}" text-anchor="end">${fmt(v)}${unit === "%" ? " %" : ""}</text>`;
  }
  years.forEach((yr, i) => { g += `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${yr}</text>`; });
  // sprint A3: a change of calculation between years[cut - 1] and years[cut]: a dotted upright there; a series flagged `cut`
  // is not joined across it (two indicators, not one curve)
  if (cut > 0 && cut < years.length) {
    const cx = (x(cut - 1) + x(cut)) / 2;
    g += `<line class="evo-cut" x1="${cx}" x2="${cx}" y1="${T}" y2="${H - B}"><title>Calcul changé à partir de ${esc(years[cut])}</title></line>`;
  }
  // a context band under the lines ({name, values: [{lo, hi} | null per year]}): one shape per run of years with both bounds
  if (band) {
    const runs = [];
    let cur = [];
    band.values.forEach((b, i) => { if (b && b.lo != null && b.hi != null) cur.push([i, b]); else { if (cur.length) runs.push(cur); cur = []; } });
    if (cur.length) runs.push(cur);
    runs.forEach((rn) => {
      const tip = `<title>${esc(band.name)} : ${rn.map(([i, b]) => `${years[i]} ${fmt(b.lo, 0)}–${fmt(b.hi, 0)}${unit === "%" ? " %" : ""}`).join(", ")}</title>`;
      g += rn.length === 1 ? `<rect class="evo-band" x="${x(rn[0][0]) - 7}" y="${y(rn[0][1].hi)}" width="14" height="${Math.max(1, y(rn[0][1].lo) - y(rn[0][1].hi))}">${tip}</rect>`
        : `<polygon class="evo-band" points="${rn.map(([i, b]) => `${x(i)},${y(b.hi)}`).concat(rn.slice().reverse().map(([i, b]) => `${x(i)},${y(b.lo)}`)).join(" ")}">${tip}</polygon>`;
    });
  }
  // a range for a year (a forecast): a dashed box from lo to hi
  ranges.forEach((r) => {
    g += `<rect class="evo-range" x="${x(r.i) - 9}" y="${y(r.hi)}" width="18" height="${Math.max(2, y(r.lo) - y(r.hi))}"><title>${esc(r.name)} : ${fmt(r.lo, 0)}–${fmt(r.hi, 0)}${unit === "%" ? " %" : ""}</title></rect>`;
  });
  series.forEach((s, si) => {
    const c = s.color || COLORS[si % COLORS.length];
    const lastI = s.values.reduce((k, v, i) => (v == null ? k : i), -1);
    if (s.tag && lastI >= 0) {
      // the word runs leftwards from the last point: keep it clear of every other line over that stretch (its points and segments)
      const step = lastI > 0 ? x(lastI) - x(lastI - 1) : 1;
      const yAt = (o, back) => { const a = o.values[lastI], b = lastI > 0 ? o.values[lastI - 1] : null, t = Math.min(1, back / step);
        return a == null ? null : y(b == null ? a : a + (b - a) * t); };
      const py = y(s.values[lastI]), others = series.filter((o) => o !== s).flatMap((o) => [0, 25, 50].map((bk) => yAt(o, bk))).filter((v) => v != null);
      const free = (ty) => ty - 11 > 0 && ty < H - B && others.every((oy) => Math.abs(oy - (ty - 5)) > 11);   // inside the svg, clear of other lines
      const ty = [py - 10, py + 20, py - 26, py + 34].find(free);
      tags += ty !== undefined ? `<text class="mine-lbl" x="${x(lastI) + 8}" y="${ty}" text-anchor="end">${esc(s.tag)}</text>`
        : `<text class="mine-lbl" x="${x(lastI) - 9}" y="${py - 7}" text-anchor="end">${esc(s.tag)}</text>`;
    }
    let d = "", pen = false;
    s.values.forEach((v, i) => {
      if (v == null) { pen = false; return; }          // gaps stay gaps: no interpolation over missing years
      if (s.cut && i === cut) pen = false;             // sprint A3: never a segment across a change of calculation
      d += `${pen ? "L" : "M"}${x(i)},${y(v)}`; pen = true;
    });
    const dash = seriesDash(s, si), sw = s.mine ? 3.5 : 2;          // the student's own curve is drawn heavier (s.mine)
    g += `<path d="${d}" fill="none" stroke="${c}" stroke-width="${sw}"${dash ? ` stroke-dasharray="${dash}"` : ""}/>`;
    s.values.forEach((v, i) => {
      if (v == null) return;
      const hollow = s.hollow?.[i], fill = hollow ? "var(--surface)" : c;
      const tip = `<title>${esc(s.name)} ${years[i]} : ${fmt(v, 1)}${unit === "%" ? " %" : ""}${hollow ? " (effectif < seuil)" : ""}${s.notes?.[i] ? ` · ${esc(s.notes[i])}` : ""}</title>`;
      // a published point of a series that mixes published and estimated years is a square (markKey says so under the chart)
      g += s.marks?.[i] === "pub" ? `<rect class="mk-pub" x="${x(i) - 6}" y="${y(v) - 6}" width="12" height="12" fill="${fill}" stroke="${c}" stroke-width="2">${tip}</rect>`
        : s.marks?.[i] === "est" ? `<path class="mk-est" d="M${x(i)},${y(v) - 8}L${x(i) + 8},${y(v)}L${x(i)},${y(v) + 8}L${x(i) - 8},${y(v)}Z" fill="${fill}" stroke="${c}" stroke-width="2">${tip}</path>`
        : `<circle cx="${x(i)}" cy="${y(v)}" r="${s.mine ? 5 : 4}" fill="${fill}" stroke="${c}" stroke-width="2">${tip}</circle>`;
    });
  });
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(chartName(series.map((x) => x.name), years))}">${g}${tags}</svg>`
    + chartTable([...series.map((x) => x.name), ...(band ? [band.name] : []), ...(ranges.length ? [ranges[0].name] : [])], years, (k, i) => {
      const u = unit === "%" ? " %" : "", span = (b) => (b && b.lo != null && b.hi != null ? `${fmt(b.lo, 0)}–${fmt(b.hi, 0)}${u}` : "—");
      const s = series[k];
      if (!s) return span(band && k === series.length ? band.values[i] : ranges.find((r) => r.i === i));
      if (s.values[i] == null) return "—";
      return `${fmt(s.values[i], 1)}${u}${s.hollow?.[i] ? ' <span class="small">(effectif sous le seuil)</span>' : ""}${s.marks?.[i] === "est" ? ' <span class="small">(estimation)</span>' : ""}`;
    });
}

function stackedBars(years, keys, rows, { normalize = true, h = PHONE_CHART() ? 240 : 190 } = {}) {
  const W = 440, H = h, L = normalize ? 48 : 36, R = 10, T = 10, B = 24;
  const n = years.length, slot = (W - L - R) / n, bw = Math.min(46, slot * 0.6);
  const totals = rows.map((r) => r ? keys.reduce((a, k) => a + (r[k.key] || 0), 0) : 0);
  const max = normalize ? 100 : Math.max(1, ...totals);
  const y = (v) => T + (H - T - B) * (1 - v / max);
  let g = "";
  for (let k = 0; k <= 4; k++) { const v = max * k / 4; g += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 4}" y="${y(v) + 4}" text-anchor="end">${fmt(v)}${normalize ? " %" : ""}</text>`; }
  rows.forEach((r, i) => {
    const cx = L + slot * i + slot / 2;
    g += `<text x="${cx}" y="${H - 6}" text-anchor="middle">${years[i]}</text>`;
    if (!r || !totals[i]) { g += `<text x="${cx}" y="${y(max / 2)}" text-anchor="middle">n.d.</text>`; return; }
    let acc = 0;
    keys.map((k, ki) => [k, ki]).reverse().forEach(([k, ki]) => {          // the first key on top: the legend reads top to bottom
      const raw = r[k.key] || 0, v = normalize ? 100 * raw / totals[i] : raw;
      if (v <= 0) return;
      const y0 = y(acc + v), hgt = y(acc) - y(acc + v);
      g += `<rect x="${cx - bw / 2}" y="${y0}" width="${bw}" height="${Math.max(hgt - 1, 0.5)}" fill="${k.color || COLORS[ki]}" stroke="var(--edge)" stroke-width="1"><title>${esc(k.name)} ${years[i]} : ${fmt(raw)}${normalize ? ` (${fmt(v, 1)} %)` : ""}</title></rect>`;
      if (normalize && v >= 12) {
        const my = (y0 + y(acc)) / 2;
        g += `<rect class="seg-chip" x="${cx - 19}" y="${my - 9}" width="38" height="18"/><text class="seg-lbl" x="${cx}" y="${my + 4.5}" text-anchor="middle">${fmt(v, 0)} %</text>`;
      }
      acc += v;
    });
    if (r.low_n_flag) g += `<text x="${cx}" y="${y(acc) - 4}" text-anchor="middle">${LOW_N_TXT()}</text>`;
  });
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(chartName(keys.map((k) => k.name), years))}${normalize ? ", parts en %" : ""}">${g}</svg>`
    + chartTable(keys.map((k) => k.name), years, (k, i) => {
      const v = rows[i] && totals[i] ? rows[i][keys[k].key] || 0 : null;
      return v == null ? "—" : normalize ? `${fmt(100 * v / totals[i], 1)} %` : fmt(v);
    });
}

const legend = (items) => `<div class="legend">${items.map((k, i) => `<span><i style="background:${k.color || COLORS[i]}"></i>${esc(k.name)}</span>`).join("")}</div>`;
// the legend of a line chart: the same colour AND the same dash as the line
const lineLegend = (items) => `<div class="legend">${items.map((k, i) => `<span${k.mine ? ' class="lg-mine"' : ""}><svg class="lg-line" viewBox="0 0 22 8" aria-hidden="true"><line x1="1" y1="4" x2="21" y2="4" stroke="${k.color || COLORS[i]}" stroke-width="2.5"${seriesDash(k, i) ? ` stroke-dasharray="${seriesDash(k, i)}"` : ""}/></svg>${esc(k.name)}</span>`).join("")}</div>`;

// the key of a line whose years mix the formation's own report (square) and an estimation (diamond): words + the two marks
// audit 8 (second pass): never the raw « n<10 »: the words of the rule
const LOW_N_TXT = () => `moins de ${META.low_n_threshold} admis`;
const markKey = (c) => `<p class="muted small mk-key"><svg viewBox="0 0 12 12" aria-hidden="true"><rect x="1.5" y="1.5" width="9" height="9" fill="${c}" stroke="${c}" stroke-width="2"/></svg> carré : chiffre publié par le rapport public de la formation cette année-là · <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M6,1L11,6L6,11L1,6Z" fill="${c}" stroke="${c}" stroke-width="1.5"/></svg> losange : estimation</p>`;

function benchBar(p) {
  if (!p.n_peers) return `<span class="muted small">pas de pairs</span>`;
  const sx = (v) => 4 + 292 * Math.max(0, Math.min(100, v)) / 100;
  let s = `<rect x="${sx(p.p10)}" y="8" width="${sx(p.p90) - sx(p.p10)}" height="6" fill="var(--range)"/>`
    + `<rect x="${sx(p.p25)}" y="5" width="${Math.max(1, sx(p.p75) - sx(p.p25))}" height="12" fill="var(--box)"/>`
    + `<line x1="${sx(p.p50)}" x2="${sx(p.p50)}" y1="3" y2="19" stroke="var(--ink)" stroke-width="1.5"/>`;
  if (p.value != null) s += `<circle cx="${sx(p.value)}" cy="11" r="5" fill="${p.in_reference ? "var(--ink)" : "var(--surface)"}" stroke="var(--ink)" stroke-width="2"/>`;
  return `<svg viewBox="0 0 300 22" preserveAspectRatio="none" role="img"><title>p10 ${fmt(p.p10, 1)} · p25 ${fmt(p.p25, 1)} · médiane ${fmt(p.p50, 1)} · p75 ${fmt(p.p75, 1)} · p90 ${fmt(p.p90, 1)} (n=${p.n_peers})</title>${s}</svg>`;
}

const lineageBadge = (c) => c === "inferred_uai_track_match"
  ? `<span class="badge inferred" title="Code formation modifié : lien inféré">inféré</span>`
  : `<span class="badge exact" title="Même établissement et même code Parcoursup">exact</span>`;

