/** 제주 지도. OpenStreetMap 자료로 미리 만든 해안선과 도로를 인터넷 없이 직접 그린다. */
import { MARK } from './day.js';
import { decodeLine, h, hhmm, s } from './util.js';

const K = Math.cos((33.38 * Math.PI) / 180); // 경도 1도의 가로 길이 비율
const world = (lng, lat) => [(lng - 126.55) * K * 1000, (33.38 - lat) * 1000];
const SPOTS = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]; // 이름을 놓아 볼 자리
const pathOf = (pts, close) => `M${pts.map((p) => p.map((n) => n.toFixed(2)).join(' ')).join('L')}${close ? 'Z' : ''}`;
const still = matchMedia('(prefers-reduced-motion: reduce)');
const pen = document.createElement('canvas').getContext('2d');
const FONT = '"Nanum Gothic", "Noto Sans KR", "Noto Sans SC", "Malgun Gothic", "Microsoft YaHei", sans-serif';
const R = 14; // 번호 동그라미의 반지름
const INSET = [112, 68]; // 섬 전체를 보이는 작은 그림의 크기

export class IslandMap {
  constructor(root, app) {
    Object.assign(this, { root, app, view: null, size: [0, 0], stops: [], out: [], hover: null, path: [] });
    const { map, places } = app.boot, islands = map.islands.map((i) => pathOf(i.pts.map((p) => world(...p)), true));
    this.land = s('g', { class: 'land' }, islands.map((d) => s('path', { d })));
    this.roads = s('g', { class: 'roads' }, [2, 1].map((c) => s('path', { class: `road${c}`, d: map.roads.filter((r) => r.c === c).map((r) => pathOf(r.pts.map((p) => world(...p)))).join('') })));
    this.route = s('g', { class: 'route' });
    this.dots = s('g', { class: 'dots' });
    this.names = s('g', { class: 'names' });
    this.marks = s('g', { class: 'marks' });
    this.svg = s('svg', { class: 'sea' }, this.land, this.roads, this.route, this.dots, this.names, this.marks);
    this.fits = h('div', { class: 'map-tools' });
    this.zooms = h('div', { class: 'map-tools zoom' });
    this.island = boxOf(map.islands.filter((i) => i.km2 > 0.5).flatMap((i) => i.pts.map((p) => world(...p))));
    const [x0, y0, x1, y1] = this.island;
    this.here = s('rect');
    this.inset = s('svg', { class: 'inset', width: INSET[0], height: INSET[1], viewBox: `${x0 - 25} ${y0 - 25} ${x1 - x0 + 50} ${y1 - y0 + 50}`, 'aria-hidden': 'true' }, islands.map((d) => s('path', { d })), this.here);
    root.replaceChildren(this.svg, this.fits, this.zooms, this.inset, h('a', { class: 'osm', href: 'https://www.openstreetmap.org/copyright', target: '_blank', rel: 'noreferrer' }, map.attribution));
    this.points = places.map((p) => ({ id: p.id, at: world(p.lng, p.lat), el: s('circle', { r: 3, 'data-id': p.id }) }));
    this.dots.append(...this.points.map((p) => p.el));
    this.fixed = [...map.towns.map((x) => ({ ...x, kind: x.major ? 'city' : 'town' })), { ...map.peak, kind: 'peak' }].map((x) => ({ ...x, at: world(x.lng, x.lat) }));
    this.listen();
    this.setLang();
    new ResizeObserver(() => this.resize()).observe(root);
  }

  setLang() {
    const { t } = this.app, button = (text, on, name) => h('button', { type: 'button', 'aria-label': name, onclick: on }, text);
    this.svg.setAttribute('role', 'img');
    this.svg.setAttribute('tabindex', '0');
    this.svg.setAttribute('aria-label', t.map);
    this.fits.replaceChildren(button(t.fit, () => this.fit()), button(t.whole, () => this.fly(this.island)));
    this.zooms.replaceChildren(button('+', () => this.zoom(1.5), t.zoomIn), button('−', () => this.zoom(1 / 1.5), t.zoomOut));
    this.render();
  }

  // 일정 ------------------------------------------------------------------
  setPlan(plan) {
    const { app } = this;
    const at = (id) => this.place(id);
    Object.assign(this, { stops: [], path: [], all: [], out: [], hover: null });
    if (plan) {
      const nodes = [plan.start.id, ...plan.stops.map((x) => x.id), ...(plan.finish.id ? [plan.finish.id] : [])], both = plan.finish.id === plan.start.id;
      this.path = nodes.slice(1).map((id, i) => {
        const line = plan.lines[i], a = nodes[i];
        const pts = line ? decodeLine(line.line).map(([lat, lng]) => world(lng, lat)) : [at(a), at(id)];
        this.all.push(...pts, at(a), at(id));
        return { pts, back: both && i === plan.stops.length, past: plan.stops[i] && plan.stops[i].status !== 'todo', guess: !line };
      });
      this.stops = plan.stops.map((x, i) => ({ id: x.id, n: i + 1, at: at(x.id), status: x.status, time: hhmm(x.start), fresh: x.change?.kind === 'new' }));
      this.stops.push({ id: plan.start.id, at: at(plan.start.id), end: both ? 'bothMark' : 'startMark' });
      this.out = plan.excluded.filter((x) => x.code === 'rain').map((x) => ({ id: x.id, at: at(x.id) }));
      if (plan.finish.id && !both) this.stops.push({ id: plan.finish.id, at: at(plan.finish.id), end: 'endMark' });
    }
    this.route.replaceChildren(...this.path.map((l) => s('path', { class: 'casing', d: pathOf(l.pts) })), ...this.path.map((l) => s('path', { class: ['way', l.back && 'back', l.past && 'past', l.guess && 'guess'].filter(Boolean).join(' '), d: pathOf(l.pts) })));
    this.fit();
  }

  /** 바꿀 만한 곳을 글자로 짚고, 지금 가는 곳과 함께 보이게 맞춘다. */
  setPicks(id, ids) {
    const at = (x) => this.points.find((p) => p.id === x)?.at ?? this.place(x);
    this.stops = this.stops.filter((x) => !x.pick);
    if (!ids.length) { this.render(); return; }
    this.stops.push(...ids.map((x, i) => ({ id: x, n: MARK[i], at: at(x), pick: true })));
    this.fly(boxOf([id, ...ids].map(at)));
  }

  place(id) { const n = this.app.boot.byId[id]; return world(n.lng, n.lat); }

  fit() { this.fly(this.all?.length ? boxOf(this.all) : this.island); }

  // 보는 자리 --------------------------------------------------------------
  resize() {
    const { width, height } = this.root.getBoundingClientRect();
    if (!width || !height) return;
    const first = !this.view;
    this.size = [width, height];
    this.svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    if (first || !this.moved) this.view = this.aim(this.target ?? this.island);
    this.render();
  }

  /** 네모난 범위가 다 보이는 자리. 위와 아래에는 단추와 풀이가 있어 여백을 더 둔다. */
  aim([x0, y0, x1, y1]) {
    const [w, hgt] = this.size, side = Math.min(84, w * 0.2), top = Math.min(92, hgt * 0.3), low = Math.min(92, hgt * 0.26);
    const k = Math.min((w - 2 * side) / Math.max(x1 - x0, 12), (hgt - top - low) / Math.max(y1 - y0, 12), 9);
    return { x: (x0 + x1) / 2, y: (y0 + y1) / 2 - (top - low) / 2 / k, k };
  }

  fly(box) {
    this.target = box;
    this.moved = false;
    if (!this.size[0]) return;
    this.glide(this.aim(box));
  }

  glide(to) {
    cancelAnimationFrame(this.frame);
    const from = this.view, t0 = performance.now(), long = 420;
    if (!from || still.matches || document.hidden) { this.view = to; this.render(); return; }
    const step = (now) => {
      const p = Math.min(1, (now - t0) / long), e = 1 - (1 - p) ** 3;
      this.view = { x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e, k: from.k * (to.k / from.k) ** e };
      this.render();
      if (p < 1) this.frame = requestAnimationFrame(step);
    };
    this.frame = requestAnimationFrame(step);
  }

  zoom(by, px = this.size[0] / 2, py = this.size[1] / 2, smooth = true) {
    const { x, y, k } = this.view, next = Math.max(0.35, Math.min(24, k * by));
    const dx = px - this.size[0] / 2, dy = py - this.size[1] / 2;
    const to = { x: x + dx / k - dx / next, y: y + dy / k - dy / next, k: next };
    this.moved = true;
    if (smooth) this.glide(to);
    else { cancelAnimationFrame(this.frame); this.view = to; this.render(); }
  }

  /** 끌어서 옮기고 두 손가락으로 키운다. 바퀴는 화면을 내리는 데 쓰니 Ctrl을 누르고 굴릴 때만 키운다. */
  listen() {
    const { svg } = this, fingers = new Map();
    let drag = null;
    svg.addEventListener('wheel', (e) => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); const r = svg.getBoundingClientRect(); this.zoom(Math.exp(-e.deltaY * 0.003), e.clientX - r.left, e.clientY - r.top, false); }, { passive: false });
    svg.addEventListener('pointerdown', (e) => { fingers.set(e.pointerId, [e.clientX, e.clientY]); drag = { far: false }; });
    svg.addEventListener('pointermove', (e) => {
      if (e.pointerType === 'mouse' && !e.buttons) fingers.clear(); // 지도 밖에서 단추를 놓은 때
      const old = fingers.get(e.pointerId);
      if (!old) { this.point(e.target.closest?.('[data-id]')?.dataset.id ?? null); return; }
      const dx = e.clientX - old[0], dy = e.clientY - old[1];
      if (!drag.far && Math.hypot(dx, dy) < 4) return;
      if (!drag.far) { drag.far = true; svg.setPointerCapture(e.pointerId); }
      if (fingers.size === 2) {
        const other = [...fingers].find(([id]) => id !== e.pointerId)[1], r = svg.getBoundingClientRect();
        const was = Math.hypot(old[0] - other[0], old[1] - other[1]), is = Math.hypot(e.clientX - other[0], e.clientY - other[1]);
        this.zoom(is / Math.max(1, was), (e.clientX + other[0]) / 2 - r.left, (e.clientY + other[1]) / 2 - r.top, false);
      } else {
        cancelAnimationFrame(this.frame);
        this.view = { ...this.view, x: this.view.x - dx / this.view.k, y: this.view.y - dy / this.view.k };
        this.moved = true;
        this.render();
      }
      fingers.set(e.pointerId, [e.clientX, e.clientY]);
    });
    const up = (e) => {
      const tap = fingers.delete(e.pointerId) && drag && !drag.far && e.type === 'pointerup';
      const id = tap && e.target.closest?.('[data-id]')?.dataset.id;
      if (id && !this.app.boot.hubIds.has(id)) this.app.pick(id);
    };
    svg.addEventListener('keydown', (e) => {
      const go = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (go) { const { x, y, k } = this.view; this.moved = true; this.glide({ x: x + go[0] * 80 / k, y: y + go[1] * 80 / k, k }); } else if (e.key === '+' || e.key === '=') this.zoom(1.5); else if (e.key === '-') this.zoom(1 / 1.5); else return;
      e.preventDefault();
    });
    svg.addEventListener('pointerup', up);
    svg.addEventListener('pointercancel', up);
    svg.addEventListener('pointerleave', () => this.point(null));
  }

  /** 가리킨 곳의 이름을 띄운다. 시간표에서 가리켜도 부른다. */
  point(id) { if (id !== this.hover) { this.hover = id; this.render(); } }

  // 그리기 ----------------------------------------------------------------
  render() {
    if (!this.view) return;
    const { x, y, k } = this.view, [w, hgt] = this.size, { app } = this;
    const to = ([a, b]) => [w / 2 + (a - x) * k, hgt / 2 + (b - y) * k];
    const move = `translate(${w / 2 - x * k} ${hgt / 2 - y * k}) scale(${k})`;
    for (const g of [this.land, this.roads, this.route]) g.setAttribute('transform', move);

    const inPlan = new Set(this.stops.map((p) => p.id));
    for (const p of this.points) {
      const [cx, cy] = to(p.at);
      p.el.setAttribute('cx', cx); p.el.setAttribute('cy', cy);
      p.el.setAttribute('class', inPlan.has(p.id) ? 'off' : app.picked === p.id ? 'picked' : '');
    }

    const marks = [], labels = [], shown = (id) => app.picked === id || this.hover === id;
    for (const { st, x: cx, y: cy, from } of spread(this.stops.map((st) => ({ st, from: to(st.at) })))) {
      if (Math.hypot(cx - from[0], cy - from[1]) > 4) marks.unshift(s('path', { class: 'lead', d: `M${from[0]} ${from[1]}L${cx} ${cy}` }), s('circle', { class: 'foot', cx: from[0], cy: from[1], r: 3 }));
      const kind = ['mark', st.end && 'edge', st.pick && 'pick', st.status && st.status !== 'todo' && 'past', shown(st.id) && 'picked'].filter(Boolean).join(' ');
      marks.push(s('g', { class: kind, transform: `translate(${cx} ${cy})`, 'data-id': st.id }, st.n ? [s('circle', { r: R }), s('text', { y: 6 }, st.n)] : s('rect', { x: -8, y: -8, width: 16, height: 16 })));
      labels.push({ id: st.id, x: cx, y: cy, r: st.n ? R : 9, kind: st.end ? 'edge' : 'stop', lead: st.n && w >= 560 ? st.time : '', text: st.end ? app.t.list([app.name(st.id), app.t[st.end]]) : app.name(st.id), tail: st.fresh ? app.t.isNew : '', size: 15 });
    }
    const other = [this.hover, app.picked].find((id) => id && !inPlan.has(id) && app.boot.byId[id]);
    const extra = other && this.points.find((p) => p.id === other);
    if (extra) { const [cx, cy] = to(extra.at); labels.push({ x: cx, y: cy, r: 5, kind: 'other', text: app.name(other), size: 15 }); }
    for (const x of this.out) { const [cx, cy] = to(x.at); if (x.id !== other && cx > 0 && cy > 0 && cx < w && cy < hgt) labels.push({ x: cx, y: cy, r: 5, kind: 'out', text: app.t.rainedOut(app.name(x.id)), minor: true, size: 14 }); }
    for (const f of this.fixed) {
      const [cx, cy] = to(f.at);
      if (cx < 0 || cy < 0 || cx > w || cy > hgt || (f.kind === 'town' && k < 0.75)) continue;
      if (f.kind === 'peak') marks.unshift(s('path', { class: 'peak', d: `M${cx - 6} ${cy + 4}L${cx} ${cy - 5}L${cx + 6} ${cy + 4}Z` }));
      labels.push({ x: cx, y: cy, r: f.kind === 'peak' ? 5 : 0, kind: f.kind, text: f[app.lang], minor: true, size: 14 });
    }
    this.marks.replaceChildren(...marks);

    // 섬 전체 그림에서 지금 보는 자리. 섬이 다 보일 때에는 감춘다
    const wholeView = k < 2.2, [x0, y0, x1, y1] = this.island;
    this.inset.toggleAttribute('hidden', wholeView || w < 560 || hgt < 360);
    const bx = Math.max(x0 - 20, x - w / 2 / k), by = Math.max(y0 - 20, y - hgt / 2 / k);
    for (const [name, v] of Object.entries({ x: bx, y: by, width: Math.max(20, Math.min(x1 + 20, x + w / 2 / k) - bx), height: Math.max(20, Math.min(y1 + 20, y + hgt / 2 / k) - by) })) this.here.setAttribute(name, v);

    const blocked = [this.fits, this.zooms].map((el) => [el.offsetLeft, el.offsetTop, el.offsetWidth, el.offsetHeight]);
    if (!wholeView && w >= 560 && hgt >= 360) blocked.push([w - INSET[0] - 12, hgt - INSET[1] - 34, INSET[0] + 12, INSET[1] + 34]);
    blocked.push([w - 230, hgt - 24, 230, 24]);
    const lines = this.path.flatMap((l) => trail(l.pts.map(to), 9)).filter(([a, b]) => a > 0 && b > 0 && a < w && b < hgt);
    let named = place(labels, [w, hgt], blocked, lines);
    const asked = labels.find((l) => l.kind === 'stop' && l.id === (this.hover ?? app.picked));
    if (asked && !named.some((l) => l.id === asked.id)) named = place([asked, ...labels.filter((l) => l !== asked)], [w, hgt], blocked, lines); // 자리가 없어 뺀 이름도 가리키면 보인다
    this.names.replaceChildren(...named.map((l) => s('text', { class: l.kind, x: l.box[0], y: l.box[1] + 15, 'font-size': l.size }, l.lead && s('tspan', { class: 'at' }, `${l.lead} `), s('tspan', null, l.text), l.tail && s('tspan', { class: 'fresh' }, ` ${l.tail}`))));
  }
}

function boxOf(pts) {
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

/** 꺾은선 위의 점을 같은 간격으로 뽑는다. 이름표가 길을 가리는지 셀 때 쓴다. */
function trail(pts, gap) {
  const out = [];
  let left = 0;
  for (let i = 1; i < pts.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], len = Math.hypot(bx - ax, by - ay);
    if (!len || len > 4000) continue;
    for (; left < len; left += gap) out.push([ax + (bx - ax) * left / len, ay + (by - ay) * left / len]);
    left -= len;
  }
  return out;
}

/** 겹치는 표시를 서로 밀어낸다. 출발과 도착 표시는 제자리에 두고 번호만 옮긴다. */
function spread(items) {
  const list = items.map((m) => ({ ...m, x: m.from[0], y: m.from[1], r: m.st.n ? R + 1.5 : 10 }));
  for (let turn = 0; turn < 40; turn++) {
    let moved = false;
    list.forEach((a, i) => list.slice(i + 1).forEach((b, j) => {
      const need = a.r + b.r, far = Math.hypot(b.x - a.x, b.y - a.y);
      if (far >= need - 0.1 || !(a.st.n || b.st.n)) return;
      const turnTo = far > 0.5 ? Math.atan2(b.y - a.y, b.x - a.x) : (i + j + 1) * 2.4; // 같은 자리면 서로 다른 쪽으로
      const push = (need - far) / (a.st.n && b.st.n ? 2 : 1);
      if (a.st.n) { a.x -= Math.cos(turnTo) * push; a.y -= Math.sin(turnTo) * push; }
      if (b.st.n) { b.x += Math.cos(turnTo) * push; b.y += Math.sin(turnTo) * push; }
      moved = true;
    }));
    if (!moved) break;
  }
  return list;
}

const overlap = (a, b) => Math.max(0, Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]));
const width = (text, weight, size) => { if (!text) return 0; pen.font = `${weight} ${size}px ${FONT}`; return pen.measureText(text).width; };

/** 이름표를 서로 겹치지 않고 길도 되도록 가리지 않는 자리에 놓는다. 앞에 있는 것이 먼저 고르고, 덜 중요한 이름은 겹치면 뺀다. */
function place(labels, [w, hgt], blocked, lines) {
  const taken = [...blocked, ...labels.filter((l) => !l.minor).map((l) => [l.x - l.r, l.y - l.r, l.r * 2, l.r * 2])];
  const out = [], pins = labels.filter((l) => l.kind === 'stop');
  for (const l of labels) {
    const tw = width(l.text, l.minor ? 400 : 700, l.size) + (l.lead ? width(`${l.lead} `, 400, l.size) : 0) + (l.tail ? width(` ${l.tail}`, 400, l.size) : 0) + 3, th = 19, gap = l.r + 5;
    let best = null;
    (l.minor && !l.r ? [[0, 0]] : SPOTS).forEach(([sx, sy], i) => {
      let left = sx ? (sx > 0 ? l.x + gap * (sy ? 0.6 : 1) : l.x - gap * (sy ? 0.6 : 1) - tw) : l.x - tw / 2;
      const top = sy ? (sy > 0 ? l.y + gap * (sx ? 0.5 : 1) : l.y - gap * (sx ? 0.5 : 1) - th) : l.y - th / 2;
      if (!sx && !l.minor) left = Math.max(5, Math.min(w - tw - 5, left)); // 위나 아래에 놓을 때는 지도 안쪽으로 당긴다
      const box = [left, top, tw, th];
      const beyond = Math.max(0, 4 - box[0]) + Math.max(0, box[0] + tw + 4 - w) + Math.max(0, 4 - box[1]) + Math.max(0, box[1] + th + 4 - hgt);
      const near = l.kind === 'stop' && pins.some((o) => o !== l && Math.hypot(left + tw / 2 - o.x, top + th / 2 - o.y) < Math.hypot(left + tw / 2 - l.x, top + th / 2 - l.y) && Math.hypot(Math.max(left - o.x, 0, o.x - left - tw), Math.max(top - o.y, 0, o.y - top - th)) < o.r + 6) ? 300 : 0; // 다른 번호 곁에 놓으면 그곳의 이름으로 읽힌다
      const cost = near + i * 3 + beyond * 40 + taken.reduce((n, b) => n + overlap(box, b), 0) + (l.minor ? 0 : 12 * lines.filter(([a, b]) => a > box[0] - 2 && a < box[0] + tw + 2 && b > box[1] && b < box[1] + th).length);
      if (!best || cost < best.cost) best = { cost, box, hit: near + beyond * 40 + taken.reduce((n, b) => n + overlap(box, b), 0) };
    });
    if (l.minor && (best.cost > 40 || taken.some((b) => overlap([l.x - 26, l.y - 18, 52, 36], b)))) continue;
    if (l.kind === 'edge' && best.hit > 90 || l.kind === 'stop' && out.length && best.hit > 160) continue; // 겹쳐서 못 읽느니 뺀다. 이름은 같은 번호로 시간표에 있다
    taken.push(best.box);
    out.push({ ...l, box: best.box });
  }
  return out;
}
