/*
 * Temperature Curve Card
 * Bundled with the temperature_curve integration and auto-loaded by it.
 *
 * type: custom:temperature-curve-card
 * entity: sensor.living_room_curve_target_temperature   (required)
 * title: Living room          (optional, defaults to the sensor name)
 * time_step: 15               (optional, minutes, snapping for new/dragged points)
 * temp_step: 0.5              (optional, °C, snapping for new/dragged points)
 * y_min: 16                   (optional, fixed chart range)
 * y_max: 24                   (optional)
 * preset_entity: select.x     (optional, auto-detected from the same device)
 * offset_entity: number.x     (optional, auto-detected from the same device)
 */

const CARD_VERSION = "0.1.0";
const DOMAIN = "temperature_curve";
const DAY = 1440;
const MAX_POINTS = 48;
const W = 720;
const H = 260;
const PAD = { l: 34, r: 14, t: 14, b: 24 };
const PW = W - PAD.l - PAD.r;
const PH = H - PAD.t - PAD.b;

/* ---------- curve math: 1:1 port of curve.py (periodic PCHIP) ---------- */

const mod = (a) => ((a % DAY) + DAY) % DAY;

function pchipSlope(d0, d1, h0, h1) {
  if (d0 === 0 || d1 === 0 || d0 > 0 !== d1 > 0) return 0;
  const w1 = 2 * h1 + h0;
  const w2 = h1 + 2 * h0;
  return (w1 + w2) / (w1 / d0 + w2 / d1);
}

/** points: [{t, v}] sorted by t, unique t. Returns minute => value. */
function makeCurve(points) {
  const n = points.length;
  if (n === 0) return () => NaN;
  if (n === 1) return () => points[0].v;
  const xs = points.map((p) => p.t);
  const ys = points.map((p) => p.v);
  const h = [];
  const d = [];
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n;
    h.push(mod(xs[j] - xs[i]));
    d.push((ys[j] - ys[i]) / h[i]);
  }
  const m = [];
  for (let i = 0; i < n; i++) {
    const k = (i - 1 + n) % n;
    m.push(pchipSlope(d[k], d[i], h[k], h[i]));
  }
  return (minute) => {
    const t = mod(minute);
    let i = -1;
    for (let k = 0; k < n; k++) {
      if (xs[k] <= t) i = k;
      else break;
    }
    if (i < 0) i = n - 1;
    const j = (i + 1) % n;
    const hi = h[i];
    const s = mod(t - xs[i]) / hi;
    const s2 = s * s;
    const s3 = s2 * s;
    return (
      (2 * s3 - 3 * s2 + 1) * ys[i] +
      (s3 - 2 * s2 + s) * hi * m[i] +
      (-2 * s3 + 3 * s2) * ys[j] +
      (s3 - s2) * hi * m[j]
    );
  };
}

/* ---------- helpers ---------- */

const pad2 = (n) => String(n).padStart(2, "0");
const fmt = (t) => `${pad2(Math.floor(t / 60))}:${pad2(Math.round(t % 60))}`;
const parseTime = (s) => {
  const m = /^(\d{1,2}):(\d{2})/.exec(s || "");
  if (!m) return null;
  const h = Number(m[1]);
  const mi = Number(m[2]);
  return h > 23 || mi > 59 ? null : h * 60 + mi;
};
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);
const round2 = (v) => Math.round(v * 100) / 100;
const snap = (v, step) => round2(Math.round(v / step) * step);
const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px; }
  .header { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
  .title { font-size: 1.2em; font-weight: 500; color: var(--primary-text-color); line-height: 1.3; }
  .now { text-align: right; }
  .now-val { font-size: 1.8em; color: var(--primary-text-color); line-height: 1.1; }
  .now-sub { display: block; font-size: .85em; color: var(--secondary-text-color); }
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 12px; }
  select, input {
    font: inherit; color: var(--primary-text-color);
    background: var(--secondary-background-color, transparent);
    border: 1px solid var(--divider-color); border-radius: 6px; padding: 6px 8px;
  }
  select { flex: 1 1 140px; min-width: 0; }
  .saveas-name { flex: 1 1 140px; min-width: 0; }
  .ed-temp { width: 5.5em; }
  button {
    font: inherit; cursor: pointer; border: 1px solid var(--divider-color);
    background: transparent; color: var(--primary-text-color); border-radius: 6px; padding: 6px 10px;
  }
  button.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); border-color: var(--primary-color); }
  button.warn { color: var(--error-color); border-color: var(--error-color); }
  button:disabled { opacity: .4; cursor: default; }
  .hidden { display: none !important; }
  svg { width: 100%; height: auto; display: block; margin-top: 12px; touch-action: none; user-select: none; -webkit-user-select: none; }
  .grid { stroke: var(--divider-color); stroke-width: 1; }
  .axis { fill: var(--secondary-text-color); font-size: 11px; }
  .area { fill: var(--primary-color); opacity: .12; }
  .curve { fill: none; stroke: var(--primary-color); stroke-width: 2.5; stroke-linejoin: round; }
  .curve-offset { fill: none; stroke: var(--primary-color); stroke-width: 1.5; stroke-dasharray: 5 4; opacity: .7; }
  .nowline { stroke: var(--accent-color, #ff9800); stroke-width: 1.5; stroke-dasharray: 3 3; }
  .nowdot { fill: var(--accent-color, #ff9800); }
  .pt { fill: var(--card-background-color, #fff); stroke: var(--primary-color); stroke-width: 2.5; pointer-events: none; }
  .pt.sel { fill: var(--primary-color); }
  .hit { fill: transparent; cursor: grab; }
  .bg { fill: transparent; cursor: crosshair; }
  .sel-label { fill: var(--primary-text-color); font-size: 12px; font-weight: 500; pointer-events: none; }
  .hint { font-size: .85em; color: var(--secondary-text-color); margin-top: 6px; }
  .msg { font-size: .85em; margin-top: 8px; color: var(--error-color); }
  .spacer { flex: 1; }
  .dirty { color: var(--warning-color, #ff9800); font-size: .85em; }
  .offset-val { min-width: 4.5em; text-align: center; color: var(--primary-text-color); }
  .label { color: var(--secondary-text-color); }
`;

const SKELETON = `
  <ha-card>
    <div class="header">
      <div class="title"></div>
      <div class="now"><span class="now-val"></span><span class="now-sub"></span></div>
    </div>
    <div class="row presets">
      <select class="preset-select" aria-label="Preset"></select>
      <button data-act="saveas">Save as...</button>
      <button data-act="delpreset" class="warn">Delete</button>
    </div>
    <div class="row saveas hidden">
      <input class="saveas-name" type="text" maxlength="40" placeholder="Preset name">
      <button data-act="saveas-ok" class="primary">Save</button>
      <button data-act="saveas-cancel">Cancel</button>
    </div>
    <svg class="chart" viewBox="0 0 ${W} ${H}"></svg>
    <div class="hint">Tap the chart to add a point, drag a point to move it.</div>
    <div class="row editor hidden">
      <span class="label">Point</span>
      <input class="ed-time" type="time" step="60" aria-label="Time">
      <input class="ed-temp" type="number" inputmode="decimal" aria-label="Temperature">
      <span class="label">°C</span>
      <span class="spacer"></span>
      <button data-act="delpoint" class="warn">Remove point</button>
    </div>
    <div class="row footer">
      <span class="offset-wrap label">Offset</span>
      <button class="offset-wrap" data-act="offdec" aria-label="Decrease offset">-</button>
      <span class="offset-wrap offset-val"></span>
      <button class="offset-wrap" data-act="offinc" aria-label="Increase offset">+</button>
      <span class="spacer"></span>
      <span class="dirty hidden">Unsaved changes</span>
      <button data-act="discard" class="hidden">Discard</button>
      <button data-act="save" class="primary hidden">Save</button>
    </div>
    <div class="msg hidden"></div>
  </ha-card>
`;

class TemperatureCurveCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._points = [];
    this._dirty = false;
    this._sel = null;
    this._drag = null;
    this._down = null;
    this._confirmDelete = false;
    this._siblings = null;
  }

  static getStubConfig(hass) {
    const ents = hass?.entities || {};
    const id = Object.keys(ents).find((e) => e.startsWith("sensor.") && ents[e].platform === DOMAIN);
    return { entity: id || "" };
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error("Set 'entity' to the Target temperature sensor of a Temperature Curve device");
    }
    this._config = { time_step: 15, temp_step: 0.5, ...config };
    this._siblings = null;
    this._rendered = false;
    if (this._hass) this.hass = this._hass;
  }

  getCardSize() {
    return 7;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  connectedCallback() {
    // Moves the "now" marker; the sensor itself only notifies on value change.
    this._timer = setInterval(() => this._built && this._renderChart(), 60000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
  }

  set hass(hass) {
    const prev = this._hass;
    this._hass = hass;
    if (!this._config) return;
    if (!this._built) this._build();
    if (!this._siblings) this._resolveSiblings();
    const ids = [this._config.entity, this._siblings?.select, this._siblings?.number].filter(Boolean);
    const changed = !prev || !this._rendered || ids.some((id) => prev.states[id] !== hass.states[id]);
    if (!changed) return;
    if (!this._dirty && !this._drag) this._loadPoints();
    this._renderAll();
    this._rendered = true;
  }

  /* ---------- data ---------- */

  _resolveSiblings() {
    const reg = this._hass.entities || {};
    const own = reg[this._config.entity];
    if (!own) return; // registry not loaded yet, retry on next update
    const s = { select: this._config.preset_entity, number: this._config.offset_entity };
    if (own.device_id) {
      for (const [id, e] of Object.entries(reg)) {
        if (e.device_id !== own.device_id || e.platform !== DOMAIN) continue;
        if (!s.select && id.startsWith("select.")) s.select = id;
        if (!s.number && id.startsWith("number.")) s.number = id;
      }
    }
    this._siblings = s;
  }

  get _state() {
    return this._hass?.states[this._config.entity];
  }

  get _attrs() {
    return this._state?.attributes || {};
  }

  _loadPoints() {
    this._points = (this._attrs.points || [])
      .map((p) => ({ t: parseTime(p.time), v: Number(p.temperature) }))
      .filter((p) => p.t !== null && Number.isFinite(p.v))
      .sort((a, b) => a.t - b.t);
    if (this._sel !== null && this._sel >= this._points.length) this._sel = null;
  }

  _clampTemp(v) {
    const a = this._attrs;
    return clamp(v, a.min_temp ?? -50, a.max_temp ?? 100);
  }

  _payload() {
    return this._points.map((p) => ({ time: fmt(p.t), temperature: p.v }));
  }

  _range() {
    if (this._drag?.range) return this._drag.range;
    const c = this._config;
    const vals = this._points.map((p) => p.v);
    const cur = Number(this._state?.state);
    if (Number.isFinite(cur)) vals.push(cur);
    if (!vals.length) vals.push(20);
    let lo = Math.floor(Math.min(...vals) - 1);
    let hi = Math.ceil(Math.max(...vals) + 1);
    if (hi - lo < 4) {
      const mid = (hi + lo) / 2;
      lo = Math.floor(mid - 2);
      hi = Math.ceil(mid + 2);
    }
    if (c.y_min != null) lo = Number(c.y_min);
    if (c.y_max != null) hi = Number(c.y_max);
    return [lo, hi];
  }

  _nowMinute() {
    try {
      const parts = new Intl.DateTimeFormat("en-GB", {
        timeZone: this._hass?.config?.time_zone,
        hour: "2-digit",
        minute: "2-digit",
        hourCycle: "h23",
      }).formatToParts(new Date());
      const get = (type) => Number(parts.find((p) => p.type === type).value);
      return get("hour") * 60 + get("minute");
    } catch (_e) {
      const d = new Date();
      return d.getHours() * 60 + d.getMinutes();
    }
  }

  /* ---------- DOM ---------- */

  _build() {
    const r = this.shadowRoot;
    r.innerHTML = `<style>${STYLE}</style>${SKELETON}`;
    const q = (s) => r.querySelector(s);
    this._el = {
      title: q(".title"),
      nowVal: q(".now-val"),
      nowSub: q(".now-sub"),
      presets: q(".presets"),
      presetSelect: q(".preset-select"),
      saveasBtn: q('[data-act="saveas"]'),
      delPresetBtn: q('[data-act="delpreset"]'),
      saveasRow: q(".saveas"),
      saveasName: q(".saveas-name"),
      saveasOk: q('[data-act="saveas-ok"]'),
      editor: q(".editor"),
      edTime: q(".ed-time"),
      edTemp: q(".ed-temp"),
      delPointBtn: q('[data-act="delpoint"]'),
      offsetWrap: r.querySelectorAll(".offset-wrap"),
      offsetVal: q(".offset-val"),
      dirty: q(".dirty"),
      discard: q('[data-act="discard"]'),
      save: q('[data-act="save"]'),
      msg: q(".msg"),
    };
    this._svg = q("svg");

    r.addEventListener("click", (e) => {
      const btn = e.target.closest?.("button[data-act]");
      if (btn && !btn.disabled) this._action(btn.dataset.act);
    });
    this._el.presetSelect.addEventListener("change", () => this._selectPreset());
    this._el.edTime.addEventListener("change", () => this._editTime());
    this._el.edTemp.addEventListener("change", () => this._editTemp());
    this._el.saveasName.addEventListener("input", () => this._renderSaveAs());
    this._el.saveasName.addEventListener("keydown", (e) => {
      if (e.key === "Enter") this._action("saveas-ok");
      if (e.key === "Escape") this._action("saveas-cancel");
    });
    this._svg.addEventListener("pointerdown", (e) => this._onDown(e));
    this._svg.addEventListener("pointermove", (e) => this._onMove(e));
    this._svg.addEventListener("pointerup", (e) => this._onUp(e));
    this._svg.addEventListener("pointercancel", (e) => this._onUp(e, true));
    this._built = true;
  }

  _renderAll() {
    this._renderHeader();
    this._renderPresets();
    this._renderChart();
    this._renderEditor();
    this._renderFooter();
  }

  _renderHeader() {
    const st = this._state;
    const a = this._attrs;
    this._el.title.textContent = this._config.title ?? a.friendly_name ?? this._config.entity;
    if (!st) {
      this._el.nowVal.textContent = "";
      this._el.nowSub.textContent = "";
      this._error(`Entity not found: ${this._config.entity}`);
      return;
    }
    const v = Number(st.state);
    this._el.nowVal.textContent = Number.isFinite(v) ? `${v.toFixed(1)} °C` : st.state;
    this._el.nowSub.textContent =
      a.next_point_time != null ? `next ${Number(a.next_point_temperature).toFixed(1)} °C at ${a.next_point_time}` : "";
  }

  _renderPresets() {
    const id = this._siblings?.select;
    const sel = id && this._hass.states[id];
    this._el.presets.classList.toggle("hidden", !sel);
    if (!sel) return;
    const opts = sel.attributes.options || [];
    const select = this._el.presetSelect;
    const key = opts.join("\u0000");
    if (select.dataset.key !== key) {
      select.replaceChildren(
        ...opts.map((o) => {
          const el = document.createElement("option");
          el.value = o;
          el.textContent = o;
          return el;
        })
      );
      select.dataset.key = key;
    }
    select.value = sel.state;
    select.disabled = this._dirty;
    select.title = this._dirty ? "Save or discard your changes first" : "";
    this._el.delPresetBtn.disabled = opts.length <= 1;
    this._el.delPresetBtn.textContent = this._confirmDelete ? `Delete "${sel.state}"?` : "Delete";
  }

  _renderSaveAs() {
    const name = this._el.saveasName.value.trim();
    const opts = this._hass.states[this._siblings?.select]?.attributes?.options || [];
    this._el.saveasOk.disabled = !name;
    this._el.saveasOk.textContent = opts.includes(name) ? "Overwrite" : "Save";
  }

  _renderChart() {
    if (!this._svg || !this._hass) return;
    const [lo, hi] = this._range();
    const x = (t) => PAD.l + (t / DAY) * PW;
    const y = (v) => PAD.t + ((hi - v) / (hi - lo)) * PH;
    const a = this._attrs;
    const offset = Number(a.offset) || 0;
    const ev = makeCurve(this._points);
    const out = [];

    out.push(`<defs><clipPath id="plot"><rect x="${PAD.l}" y="${PAD.t}" width="${PW}" height="${PH}"/></clipPath></defs>`);
    out.push(`<rect class="bg" x="${PAD.l}" y="${PAD.t}" width="${PW}" height="${PH}"/>`);

    // grid
    for (let hr = 0; hr <= 24; hr += 3) {
      const gx = x(hr * 60);
      const anchor = hr === 0 ? "start" : hr === 24 ? "end" : "middle";
      out.push(`<line class="grid" x1="${gx}" y1="${PAD.t}" x2="${gx}" y2="${PAD.t + PH}"/>`);
      out.push(`<text class="axis" x="${gx}" y="${H - 6}" text-anchor="${anchor}">${pad2(hr)}</text>`);
    }
    const span = hi - lo;
    const stepY = span > 12 ? 4 : span > 6 ? 2 : 1;
    for (let v = Math.ceil(lo / stepY) * stepY; v <= hi; v += stepY) {
      const gy = y(v);
      out.push(`<line class="grid" x1="${PAD.l}" y1="${gy}" x2="${PAD.l + PW}" y2="${gy}"/>`);
      out.push(`<text class="axis" x="${PAD.l - 6}" y="${gy}" dy="0.35em" text-anchor="end">${v}</text>`);
    }

    if (this._points.length) {
      // curve, sampled every 5 min
      const pathFor = (shift) => {
        let d = "";
        for (let t = 0; t <= DAY; t += 5) {
          const v = shift ? this._clampTemp(ev(t) + shift) : ev(t);
          d += `${t === 0 ? "M" : "L"}${x(t).toFixed(1)},${y(v).toFixed(1)}`;
        }
        return d;
      };
      const base = pathFor(0);
      out.push(`<g clip-path="url(#plot)">`);
      out.push(`<path class="area" d="${base}L${x(DAY)},${y(lo)}L${x(0)},${y(lo)}Z"/>`);
      out.push(`<path class="curve" d="${base}"/>`);
      if (offset) out.push(`<path class="curve-offset" d="${pathFor(offset)}"/>`);
      out.push(`</g>`);

      // now marker (on the effective curve, curve + offset)
      const nowT = this._nowMinute();
      const nowV = this._clampTemp(ev(nowT) + offset);
      out.push(`<line class="nowline" x1="${x(nowT)}" y1="${PAD.t}" x2="${x(nowT)}" y2="${PAD.t + PH}"/>`);
      out.push(`<circle class="nowdot" cx="${x(nowT)}" cy="${clamp(y(nowV), PAD.t, PAD.t + PH)}" r="4"/>`);

      // points: visible dot + larger invisible hit target for touch
      this._points.forEach((p, i) => {
        const sel = i === this._sel;
        out.push(`<circle class="pt${sel ? " sel" : ""}" cx="${x(p.t)}" cy="${y(p.v)}" r="${sel ? 7 : 5.5}"/>`);
        out.push(`<circle class="hit" data-idx="${i}" cx="${x(p.t)}" cy="${y(p.v)}" r="16"/>`);
      });

      if (this._sel !== null && this._points[this._sel]) {
        const p = this._points[this._sel];
        const lx = clamp(x(p.t), PAD.l + 40, PAD.l + PW - 40);
        const ly = y(p.v) - 14 < PAD.t + 10 ? y(p.v) + 24 : y(p.v) - 14;
        out.push(`<text class="sel-label" x="${lx}" y="${ly}" text-anchor="middle">${esc(fmt(p.t))}  ${p.v.toFixed(1)}°</text>`);
      }
    }
    this._svg.innerHTML = out.join("");
  }

  _renderEditor() {
    const p = this._sel !== null ? this._points[this._sel] : null;
    this._el.editor.classList.toggle("hidden", !p);
    if (!p) return;
    const active = this.shadowRoot.activeElement;
    const a = this._attrs;
    if (active !== this._el.edTime) this._el.edTime.value = fmt(p.t);
    if (active !== this._el.edTemp) this._el.edTemp.value = String(p.v);
    this._el.edTemp.step = String(this._config.temp_step);
    if (a.min_temp != null) this._el.edTemp.min = String(a.min_temp);
    if (a.max_temp != null) this._el.edTemp.max = String(a.max_temp);
    this._el.delPointBtn.disabled = this._points.length <= 1;
  }

  _renderFooter() {
    const id = this._siblings?.number;
    const num = id && this._hass.states[id];
    this._el.offsetWrap.forEach((el) => el.classList.toggle("hidden", !num));
    if (num) {
      const v = Number(num.state);
      this._el.offsetVal.textContent = Number.isFinite(v) ? `${v > 0 ? "+" : ""}${v.toFixed(1)} °C` : num.state;
    }
    for (const el of [this._el.dirty, this._el.discard, this._el.save]) {
      el.classList.toggle("hidden", !this._dirty);
    }
  }

  _error(msg) {
    this._el.msg.textContent = msg || "";
    this._el.msg.classList.toggle("hidden", !msg);
  }

  _setDirty() {
    if (this._dirty) return;
    this._dirty = true;
    this._renderPresets();
    this._renderFooter();
  }

  /* ---------- pointer interaction ---------- */

  _svgPoint(e) {
    const pt = this._svg.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    return pt.matrixTransform(this._svg.getScreenCTM().inverse());
  }

  _fromSvg(p, [lo, hi]) {
    const t = ((p.x - PAD.l) / PW) * DAY;
    const v = hi - ((p.y - PAD.t) / PH) * (hi - lo);
    return { t, v };
  }

  _onDown(e) {
    if (e.button !== undefined && e.button !== 0) return;
    const p = this._svgPoint(e);
    const idx = e.target?.dataset?.idx;
    this._svg.setPointerCapture(e.pointerId);
    if (idx !== undefined) {
      this._sel = Number(idx);
      this._drag = { idx: Number(idx), range: this._range(), moved: false, start: p };
      this._renderChart();
      this._renderEditor();
    } else {
      this._down = { start: p };
    }
    e.preventDefault();
  }

  _onMove(e) {
    if (!this._drag) return;
    const p = this._svgPoint(e);
    const d = this._drag;
    if (!d.moved && Math.hypot(p.x - d.start.x, p.y - d.start.y) < 4) return;
    d.moved = true;
    const { t, v } = this._fromSvg(p, d.range);
    const pts = this._points;
    const i = d.idx;
    const step = Number(this._config.time_step);
    const minT = i > 0 ? pts[i - 1].t + step : 0;
    const maxT = i < pts.length - 1 ? pts[i + 1].t - step : DAY - step;
    const nt = minT <= maxT ? clamp(snap(t, step), minT, maxT) : pts[i].t;
    const nv = this._clampTemp(clamp(snap(v, Number(this._config.temp_step)), d.range[0], d.range[1]));
    if (nt === pts[i].t && nv === pts[i].v) return;
    pts[i] = { t: nt, v: nv };
    this._setDirty();
    this._renderChart();
    this._renderEditor();
  }

  _onUp(e, cancelled = false) {
    try {
      this._svg.releasePointerCapture(e.pointerId);
    } catch (_e) {
      /* already released */
    }
    if (this._drag) {
      this._drag = null;
      this._renderChart(); // recompute y range after the drag
      return;
    }
    if (this._down && !cancelled) {
      const p = this._svgPoint(e);
      const s = this._down.start;
      this._down = null;
      if (Math.hypot(p.x - s.x, p.y - s.y) <= 6) this._addPoint(s);
    }
    this._down = null;
  }

  _addPoint(svgPt) {
    const step = Number(this._config.time_step);
    const { t, v } = this._fromSvg(svgPt, this._range());
    const nt = clamp(snap(t, step), 0, DAY - step);
    const existing = this._points.findIndex((p) => p.t === nt);
    if (existing >= 0) {
      this._sel = existing;
    } else {
      if (this._points.length >= MAX_POINTS) {
        this._error(`Max ${MAX_POINTS} points per preset`);
        return;
      }
      const np = { t: nt, v: this._clampTemp(snap(v, Number(this._config.temp_step))) };
      this._points.push(np);
      this._points.sort((a, b) => a.t - b.t);
      this._sel = this._points.indexOf(np);
      this._setDirty();
    }
    this._error(null);
    this._renderChart();
    this._renderEditor();
  }

  /* ---------- editor ---------- */

  _editTime() {
    const p = this._points[this._sel];
    if (!p) return;
    const t = parseTime(this._el.edTime.value);
    if (t === null) return this._renderEditor();
    if (this._points.some((q, k) => k !== this._sel && q.t === t)) {
      this._error(`There is already a point at ${fmt(t)}`);
      this._el.edTime.value = fmt(p.t);
      return;
    }
    p.t = t;
    this._points.sort((a, b) => a.t - b.t);
    this._sel = this._points.indexOf(p);
    this._error(null);
    this._setDirty();
    this._renderChart();
  }

  _editTemp() {
    const p = this._points[this._sel];
    if (!p) return;
    const v = parseFloat(String(this._el.edTemp.value).replace(",", "."));
    if (!Number.isFinite(v)) return this._renderEditor();
    p.v = this._clampTemp(round2(v));
    this._el.edTemp.value = String(p.v);
    this._setDirty();
    this._renderChart();
  }

  /* ---------- actions ---------- */

  async _call(domain, service, data) {
    try {
      await this._hass.callService(domain, service, data);
      this._error(null);
      return true;
    } catch (err) {
      this._error(err?.message || String(err));
      return false;
    }
  }

  async _selectPreset() {
    const option = this._el.presetSelect.value;
    this._sel = null;
    await this._call("select", "select_option", { entity_id: this._siblings.select, option });
  }

  async _action(act) {
    const entity_id = this._config.entity;
    switch (act) {
      case "save":
        if (await this._call(DOMAIN, "set_points", { entity_id, points: this._payload() })) {
          this._dirty = false;
          this._renderAll();
        }
        break;
      case "discard":
        this._dirty = false;
        this._sel = null;
        this._loadPoints();
        this._error(null);
        this._renderAll();
        break;
      case "saveas":
        this._el.saveasRow.classList.remove("hidden");
        this._el.saveasName.value = "";
        this._renderSaveAs();
        this._el.saveasName.focus();
        break;
      case "saveas-cancel":
        this._el.saveasRow.classList.add("hidden");
        break;
      case "saveas-ok": {
        const name = this._el.saveasName.value.trim();
        if (!name) return;
        const ok = await this._call(DOMAIN, "save_preset", {
          entity_id,
          name,
          points: this._payload(),
          activate: true,
        });
        if (ok) {
          this._dirty = false;
          this._el.saveasRow.classList.add("hidden");
          this._renderAll();
        }
        break;
      }
      case "delpreset": {
        if (!this._confirmDelete) {
          this._confirmDelete = true;
          this._renderPresets();
          clearTimeout(this._confirmTimer);
          this._confirmTimer = setTimeout(() => {
            this._confirmDelete = false;
            this._renderPresets();
          }, 3000);
          return;
        }
        clearTimeout(this._confirmTimer);
        this._confirmDelete = false;
        const name = this._hass.states[this._siblings.select]?.state;
        this._sel = null;
        await this._call(DOMAIN, "delete_preset", { entity_id, name });
        this._renderPresets();
        break;
      }
      case "delpoint":
        if (this._sel === null || this._points.length <= 1) return;
        this._points.splice(this._sel, 1);
        this._sel = null;
        this._setDirty();
        this._renderChart();
        this._renderEditor();
        break;
      case "offdec":
      case "offinc": {
        const num = this._hass.states[this._siblings.number];
        if (!num) return;
        const step = Number(num.attributes.step) || 0.5;
        const value = clamp(
          round2((Number(num.state) || 0) + (act === "offinc" ? step : -step)),
          Number(num.attributes.min ?? -5),
          Number(num.attributes.max ?? 5)
        );
        await this._call("number", "set_value", { entity_id: this._siblings.number, value });
        break;
      }
      default:
        break;
    }
  }
}

if (!customElements.get("temperature-curve-card")) {
  customElements.define("temperature-curve-card", TemperatureCurveCard);
}
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "temperature-curve-card")) {
  window.customCards.push({
    type: "temperature-curve-card",
    name: "Temperature Curve",
    description: "Edit a 24h target temperature curve and its presets.",
    preview: false,
  });
}
console.info(`%c TEMPERATURE-CURVE-CARD %c v${CARD_VERSION} `, "color:#fff;background:#03a9f4", "");
