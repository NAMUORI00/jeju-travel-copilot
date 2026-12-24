/** 안내판. 버스 노선도처럼 하루를 한 줄로 그려, 언제 어디에 있고 언제 마치는지 한눈에 보인다. */
import { icon } from './icons.js';
import { h, hhmm, jejuNow } from './util.js';

const RAIN = 0.5, WIND = 14; // 서버가 야외를 막는 기준과 같다
const pen = document.createElement('canvas').getContext('2d');
/** 글의 폭. 글자를 크게 볼 때는 그만큼 넓게 잰다. */
const wide = (text, px, bold) => { pen.font = `${bold ? 700 : 400} ${px * (parseFloat(getComputedStyle(document.documentElement).fontSize) / 16)}px "Noto Sans KR", "Noto Sans SC", "Malgun Gothic", sans-serif`; return pen.measureText(text).width; };
let watcher = null;

/** 비나 강풍. 여행자가 말한 날씨에는 숫자를 붙이지 않는다. */
const sky = (t, rain, wind, said) => (rain >= RAIN ? (said ? t.wx.rain : t.rain(Math.round(rain * 10) / 10)) : wind >= WIND ? (said ? t.wx.wind : t.wind(Math.round(wind))) : '');
export const wxText = ({ t, cond }, { rain, wind, temp }) => t.list([sky(t, rain, wind, cond.sky.from === 'said'), temp != null && t.temp(temp)].filter(Boolean));

export function drawBoard(root, app) {
  const { t, plan } = app;
  watcher?.disconnect();
  if (!plan) { root.replaceChildren(app.busy ? progress(app) : empty(app)); return; }
  const bad = plan.checks.filter((c) => !c.ok).length;
  root.replaceChildren(
    h('div', { class: 'b-head' }, h('h2', { class: 'jeju' }, t.board.title(app.cond.regions)), h('ul', { class: 'b-facts' }, t.board.facts(plan, app.name).map((x) => h('li', null, x))),
      h('p', { class: 'b-sum' }, t.totals.cost, ' ', h('b', null, t.cash(plan.totals.cost))),
      h('button', { type: 'button', class: `b-check${bad ? ' bad' : ''}`, onclick: () => document.querySelector('#checks').scrollIntoView({ behavior: 'smooth', block: 'start' }) }, icon(bad ? 'alert' : 'check', 20), bad ? t.board.bad(plan.checks.length, bad) : t.board.ok(plan.checks.length))),
    rail(app, plan, (r) => { watcher = r; }), h('p', { class: 'b-wx' }, dayWeather(app, plan)));
}

/** 첫 화면의 견본. 사진을 함께 보인다. */
export function sampleBoard(app, plan) {
  const { t } = app;
  return h('section', { class: 'board sample' },
    h('div', { class: 'b-head' }, h('h2', { class: 'jeju' }, t.first.sample), h('p', { class: 'b-sum' }, t.first.sampleOf(app.boot.examples[app.lang][0][0]))),
    rail(app, plan, null, true),
    h('ol', { class: 'thumbs' }, plan.stops.map((s, i) => h('li', null, photo(app, s.id), h('span', null, h('i', { class: 'no' }, i + 1), hhmm(s.start)), h('strong', null, app.name(s.id))))));
}

const photo = (app, id) => { const p = app.photo(id); return p ? h('img', { src: p.small, alt: app.name(id), loading: 'lazy', referrerpolicy: 'no-referrer' }) : h('div', { class: 'no-photo' }); };

// 일정이 없을 때 -------------------------------------------------------------

const STEPS = ['read', 'search', 'plan', 'check', 'say'];

function progress(app) {
  const { t, turns } = app, turn = turns.at(-1);
  return h('div', { class: 'wait' }, h('h2', { class: 'jeju' }, t.board.making),
    h('ol', null, STEPS.map((k) => {
      const done = turn.steps[k], now = turn.doing === k;
      return h('li', { class: done ? 'done' : now ? 'now' : '' }, h('i', { class: 'dot' }, done ? icon('check', 22) : ''), h('b', null, t.step[k]), h('span', null, done || now ? stepText(app, turn, k) : ''));
    })));
}

function stepText(app, turn, k) {
  const { t } = app, c = turn.cond;
  if (k !== 'read') return t.stepNote[k](app.boot.places.length);
  return c ? t.list([t.wx[c.sky.id], t.party(c.adults, c.children), c.regions.length ? t.list(c.regions.map((r) => t.region[r])) : t.island, t.until(hhmm(c.end))]) : t.stepNote.read();
}

const empty = (app) => h('div', { class: 'none' }, h('h2', { class: 'jeju' }, app.planCode ? app.t.board.failed : app.t.board.empty), h('p', null, app.planCode ? app.t.noPlan[app.planCode] : app.t.board.emptyNote));

// 노선도 -------------------------------------------------------------------

/** 하루를 구간으로 나눈다. min은 글이 겹치지 않을 가장 좁은 폭이다. */
function segments(plan, small, first) {
  const { start, stops, finish, deadline } = plan, out = [];
  const add = (kind, a, b, more = {}) => out.push({ kind, a, b, ...more, min: more.min ?? (small ? { leg: 24, stop: 36, back: 28, gap: 14 } : { leg: 64, stop: 88, back: 76, gap: 24 })[kind] });
  let at = start.t;
  stops.forEach((s, i) => {
    add('leg', at, s.start, { leg: s.leg, past: s.status !== 'todo', ...(i ? {} : { min: first }) });
    add('stop', s.start, s.end, { s, n: i + 1, past: s.status === 'done' });
    at = s.end;
  });
  if (finish.id) { add('back', at, finish.t, { leg: finish }); at = finish.t; }
  if (deadline > at) add('gap', at, deadline);
  return out;
}

/** 구간마다 폭을 준다. 시간에 비례하되 가장 좁은 폭은 지키고, 마치고 남는 시간은 길게 늘이지 않는다. */
function share(segs, room) {
  const long = (s) => (s.kind === 'gap' ? Math.min(s.b - s.a, 45) : s.b - s.a), least = segs.reduce((n, s) => n + s.min, 0);
  if (least >= room) { for (const s of segs) s.w = s.min * room / least; return; }
  let lo = 0, hi = 50;
  for (let i = 0; i < 40; i++) { const k = (lo + hi) / 2; if (segs.reduce((n, s) => n + Math.max(s.min, long(s) * k), 0) > room) hi = k; else lo = k; }
  for (const s of segs) s.w = Math.max(s.min, long(s) * lo);
}

function rail(app, plan, keep, sample) {
  const box = h('div', { class: 'rail', role: 'img', 'aria-label': app.t.list(plan.stops.map((s) => `${hhmm(s.start)} ${app.name(s.id)}`)) });
  let last = 0;
  const watch = new ResizeObserver(() => {
    const w = box.clientWidth;
    if (!w || w === last) return;
    last = w;
    box.replaceChildren(...lay(app, plan, w, sample));
    box.style.height = `${Math.max(...[...box.querySelectorAll('.lab')].map((x) => x.offsetTop + x.offsetHeight))}px`; // 긴 이름이 두 줄이 되면 그만큼 높인다
  });
  watch.observe(box);
  keep?.(watch);
  return box;
}

function lay(app, plan, width, sample) {
  const { t, cond } = app, small = width < 600, inset = small ? 10 : 11, line = 5;
  const { start, finish, deadline } = plan, from = t.leave(app.name(start.id));
  const segs = segments(plan, small, small ? 40 : Math.max(64, wide(from, 18, true) + 14 - inset));
  share(segs, width - inset - line);
  let x = inset;
  for (const s of segs) { s.x = x; x += s.w; }
  const end = x, last = segs.at(-1);
  const at = (time) => { // 시각이 놓인 가로 자리
    const s = segs.find((g) => time >= g.a && time < g.b) ?? (time < segs[0].a ? segs[0] : last);
    return s.x + (s.b > s.a ? Math.max(0, Math.min(1, (time - s.a) / (s.b - s.a))) * s.w : 0);
  };
  const px = (n) => `${n.toFixed(1)}px`, pos = (left, w) => `left:${px(left)}${w == null ? '' : `;width:${px(w)}`}`;
  const stops = segs.filter((s) => s.kind === 'stop'), back = segs.find((s) => s.kind === 'back'), out = [];

  // 선과 이동시간
  for (const s of segs) {
    if (s.kind === 'stop') continue;
    out.push(h('i', { class: `way ${s.kind}${s.past ? ' past' : ''}`, style: s.kind === 'gap' ? pos(s.x + (back ? inset + 3 : 3), Math.max(0, s.w - (back ? inset + 6 : 6))) : pos(s.x, s.w) }));
    if (s.leg?.min) out.push(h('span', { class: 'leg', style: `left:${px(s.x + s.w / 2)}` }, !small && icon('car', 17), t.shortSpan(s.leg.min)));
  }
  // 출발과 도착
  const note = (cls, place, time, text) => h('p', { class: `lab ${cls}`, style: place }, h('span', { class: 'tm' }, hhmm(time)), small ? '' : h('strong', null, text));
  out.push(h('i', { class: 'term', style: pos(inset) }), note('from', pos(0, segs[0].x + segs[0].w - 4), start.t, from));
  let edge = end;
  if (back) {
    const to = t.arrive(app.name(finish.id)), need = small ? wide('00:00', 14) : Math.min(back.w + 90, wide(to, 18, true) + 10);
    edge = Math.min(back.x + back.w - inset, width - need);
    out.push(h('i', { class: 'term', style: pos(back.x + back.w) }), note('to', pos(edge, width - edge), finish.t, to));
  }
  // 마치기로 한 시각: 넘지 않을 굵은 세로줄
  const limit = t.until(hhmm(deadline)), limitW = wide(limit, small ? 14 : 16, true) + 10;
  out.push(h('i', { class: 'stop-line', style: pos(end) }), h('p', { class: 'hour end', style: `right:${px(width - end + 6)}` }, limit));

  // 머무는 곳
  stops.forEach((s, i) => {
    const span = t.span(s.s.end - s.s.start), next = stops[i + 1]?.x ?? edge, fresh = s.s.change?.kind === 'new';
    out.push(h('span', { class: `cap${s.past ? ' past' : ''}`, style: pos(s.x, s.w) }, h('i', { class: 'no' }, s.n), !small && wide(span, 17, true) < s.w - 48 ? span : ''));
    out.push(h('div', { class: 'lab', style: pos(s.x, Math.max(s.w, next - s.x - 8)) },
      sample && !small ? h('span', { class: 'ph', style: `width:${px(s.w)}` }, photo(app, s.s.id)) : '',
      h('span', { class: 'tm' }, small ? hhmm(s.s.start) : t.range(hhmm(s.s.start), hhmm(s.s.end)), fresh && !small ? [' ', h('em', null, t.isNew)] : ''), small ? '' : h('strong', null, app.name(s.s.id))));
  });

  // 시간마다 날씨. 지금과 해 지는 시각, 마치는 시각이 있으면 그 자리를 비켜 준다
  const w = sample ? null : cond.sky, now = jejuNow(), stopAt = finish.id ? finish.t : stops.at(-1)?.s.end ?? deadline, marks = [];
  if (!sample && plan.day === now.day && now.t > start.t && now.t < deadline) marks.push({ x: at(now.t), cls: 'now', text: `${t.clock} ${hhmm(now.t)}` });
  if (plan.sunset > start.t && plan.sunset < stopAt) marks.push({ x: at(plan.sunset), cls: 'dusk', text: t.sunsetAt(hhmm(plan.sunset)) });
  for (const m of marks) m.w = wide(m.text, small ? 14 : 15, true) + 14;
  marks.push({ x: end - limitW, w: limitW, done: true });
  marks.sort((a, b) => a.x - b.x).forEach((m, i) => { if (!m.done && marks.some((o, j) => j !== i && !o.hide && m.x < o.x + o.w && m.x + m.w > o.x)) m.hide = true; });
  const hours = [];
  for (let hour = Math.floor(start.t / 60); hour * 60 < stopAt; hour++) hours.push({ hour, x: hour * 60 <= start.t ? 0 : at(hour * 60) });
  hours.forEach((g, i) => {
    const name = t.hour(g.hour), next = hours[i + 1]?.x ?? Math.max(at(stopAt), g.x + 60), k = Math.min(g.hour, 23), room = next - g.x - 12;
    const wx = w ? sky(t, w.rain[k], w.wind[k], w.from === 'said') : '', base = wide(name, small ? 14 : 15, true) + 8;
    if (room < base - 6 || marks.some((m) => !m.hide && g.x < m.x + m.w && g.x + base > m.x)) return;
    const free = Math.min(room, ...marks.filter((m) => !m.hide && m.x > g.x).map((m) => m.x - g.x - 10));
    out.push(h('p', { class: 'hour', style: pos(g.x) }, h('b', null, name), !small && base + wide(wx, 15) + 4 < free ? wx : ''));
  });
  for (const m of marks) if (!m.hide && !m.done) out.push(h('p', { class: `hour ${m.cls}`, style: pos(m.x) }, m.text));
  return out;
}

/** 다니는 동안의 날씨를 한 줄로. */
function dayWeather({ t, cond: { sky: w } }, plan) {
  if (w.from === 'none') return t.board.noForecast;
  const last = plan.stops.at(-1)?.end ?? plan.deadline, temp = w.temp?.slice(Math.floor(plan.start.t / 60), Math.floor((last - 1) / 60) + 1).map(Math.round);
  const a = temp && Math.min(...temp), b = temp && Math.max(...temp);
  return t.board.weather(t.list([t.wx[w.id], temp && t.temp(a === b ? a : t.range(a, b))].filter(Boolean)), w.from === 'said');
}
