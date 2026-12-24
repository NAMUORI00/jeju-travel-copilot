/** 화면의 상태를 들고, 서버에서 오는 사건에 맞춰 조건, 안내판, 시간표, 지도, 대화를 다시 그린다. */
import * as api from './api.js';
import { drawBoard, sampleBoard } from './board.js';
import { drawChecks } from './checks.js';
import { drawConditions, openAll, patchText } from './conditions.js';
import { LANGS, TEXT } from './i18n.js';
import { icon } from './icons.js';
import { IslandMap } from './map.js';
import { closeSheet, openPlace, openPlaces } from './sheet.js';
import { drawTimetable, undo } from './timetable.js';
import { $, dialog, h, redraw } from './util.js';

const newSession = () => `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
const small = () => innerWidth < 768;
/** 브라우저에 남겨 두는 작은 설정. 막혀 있어도 화면은 그대로 쓴다. */
const keep = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* 저장하지 못해도 그대로 쓴다 */ } } };

const app = {
  lang: 'ko', t: TEXT.ko, boot: null, session: newSession(),
  cond: null, plan: null, was: null, planCode: null, changed: new Set(), busy: false, since: 0, canUndo: false,
  picked: null, turns: [], map: null, samples: {},
  name(id) { const n = app.boot.byId[id]; return n.name?.[app.lang] ?? n[app.lang]; },
  photo: (id) => app.boot.photos[id],
  /** 저작자와 허락 조건은 언어마다 다른 이름이 있으면 그 언어로 쓴다. */
  credit: (p) => [p.author, p.license].map((x) => (typeof x === 'string' ? x : x[app.lang])),
  send, pick,
  point: (id) => app.map.point(id),
  closed() { app.picked = null; app.map.render(); },
};
let stopper = null;

// 대화 --------------------------------------------------------------------

/** 글, 화면에서 바꾼 조건(patch), 시간표 단추(action) 가운데 하나를 서버에 보낸다. */
async function send(input) {
  const message = (input.message ?? '').trim();
  if (app.busy || (!message && !input.patch && !input.action)) return;
  const turn = { mine: message || label(input), byScreen: !message, asked: app.lang, says: [], steps: {}, sources: [], source: {}, next: [] };
  const before = { cond: app.cond, plan: app.plan, planCode: app.planCode, canUndo: app.canUndo }, known = app.turns.some((x) => x.done), opening = !app.turns.length;
  app.turns.push(turn);
  Object.assign(app, { busy: true, since: performance.now(), changed: new Set() });
  stopper = new AbortController();
  drawState();
  drawTalk();
  if (opening) scrollTo(0, 0);
  else if (small()) $('#talk').scrollIntoView({ block: 'start' });
  try {
    const body = { session: app.session, lang: app.lang, known, message, patch: input.patch, action: input.action };
    for await (const [name, data] of api.chat(body, stopper.signal)) {
      on[name]?.(turn, data);
      drawTurn(turn);
      if (!app.plan) drawBoard($('#board'), app);
    }
    if (!turn.done && !turn.error) turn.error = app.t.failed;
  } catch (e) {
    turn.error = e.name === 'AbortError' ? app.t.stopped : app.t.failed;
  }
  if (turn.error) {
    await settle(turn, before);
    $('#live').textContent = turn.error;
  }
  app.busy = false;
  turn.doing = null;
  drawState();
  drawTurn(turn);
  drawNext();
  if (matchMedia('(hover: hover)').matches && !turn.byScreen) $('#input').focus({ preventScroll: true });
}

/** 답이 끝까지 오지 않았으면 조건과 일정을 서버가 알고 있는 것으로 맞춘다. */
async function settle(turn, before) {
  if (turn.busy) { Object.assign(app, before); return; } // 서버가 받지 않은 말이라 아무것도 바뀌지 않았다
  try {
    const now = turn.lost ? { conditions: await api.reset(app.session, app.lang), plan: null, undo: false } : await api.state(app.session);
    Object.assign(app, { cond: now.conditions, plan: now.plan, canUndo: now.undo, planCode: now.plan ? null : app.planCode });
  } catch {
    if (!('plan' in turn)) Object.assign(app, before); // 서버에 닿지 않으면 보내기 전 모습으로 둔다
  }
  app.changed = new Set();
  app.map.setPlan(app.plan);
}

function label({ patch, action }) {
  const { did } = app.t;
  return patch ? patchText(patch, app) : action.op === 'undo' ? did.undo : did[action.op](app.name(action.id), action.to && app.name(action.to));
}

/** 서버 사건마다 할 일. */
const on = {
  step(turn, d) {
    if (d.state === 'start') turn.doing = d.name;
    else turn.steps[d.name] = d;
  },
  conditions(turn, d) {
    const before = app.cond;
    app.changed = new Set(Object.keys(d).filter((k) => !['said', 'lang', 'source', 'sky', 'region_text'].includes(k) && JSON.stringify(d[k]) !== JSON.stringify(before[k])));
    Object.assign(turn, { cond: d, source: d.source });
    app.cond = d;
    drawConditions($('#cond'), app);
  },
  plan(turn, d) {
    const old = app.plan;
    Object.assign(app, { plan: d.plan, planCode: d.code ?? null, canUndo: app.canUndo || Boolean(old), was: old && { cost: old.totals.cost, finish: old.finish.t } });
    Object.assign(turn, { plan: Boolean(d.plan), revised: Boolean(old && d.plan?.diff) });
    drawPlan();
    app.map.setPlan(app.plan);
    if (!turn.byScreen && !small() && scrollY > 300) scrollTo({ top: 0, behavior: 'smooth' }); // 글로 고쳤으면 무엇이 바뀌었는지 안내판부터 보인다
  },
  say: (turn, d) => turn.says.push(d),
  sources: (turn, d) => { turn.sources = d.items; },
  done(turn, d) {
    Object.assign(turn, { done: d, next: d.next });
    app.canUndo = d.undo;
    if (d.lang !== app.lang && app.lang === turn.asked) setLang(d.lang);
    else if (d.lang !== app.lang) turn.next = app.plan ? [app.t.again] : []; // 답하는 동안 사람이 언어를 바꾼 때
    $('#live').textContent = turn.says.map((x) => x.text).join(' ');
  },
  error(turn, d) {
    turn.lost = d.code === 'lost';
    turn.busy = d.code === 'busy';
    turn.error = app.t[{ lost: 'lost', busy: 'tooMany' }[d.code] ?? 'broken'];
  },
};

/** 마지막 말과 답을 펴 두고, 그 앞의 대화는 접어 둔다. */
function drawTalk() {
  for (const turn of app.turns) drawTurn(turn);
  const old = app.turns.slice(0, -1), last = app.turns.at(-1)?.el, open = $('#talk > details')?.open;
  $('#talk').replaceChildren(...(old.length ? [h('details', { open }, h('summary', null, app.t.talk.before(old.length)), old.map((x) => x.el))] : []), ...(last ? [last] : []));
  drawNext();
  if (last) $('#scroll').scrollTop = last.offsetTop - 12; // 내가 쓴 말의 첫 줄부터 보인다
}

function drawTurn(turn) {
  const { t } = app, { done } = turn;
  turn.el ??= h('article', { class: 'turn' });
  const groups = [];
  for (const s of turn.says) {
    if (groups.at(-1)?.by === s.by) groups.at(-1).lines.push(s.text);
    else groups.push({ by: s.by, lines: [s.text] });
  }
  const lang = done?.lang ?? turn.cond?.lang ?? app.lang, gap = lang === 'zh' ? '' : ' '; // 답한 말에 맞는 글꼴로 보인다
  turn.el.replaceChildren(
    h('div', { class: 'mine' }, h('h2', { class: 'hid' }, turn.byScreen ? t.talk.changed : t.talk.mine), h('p', { lang }, turn.mine)),
    h('div', { class: 'ans' }, h('h2', { class: 'hid' }, t.talk.answer),
      groups.map((g) => h('p', { lang }, g.lines.join(gap))),
      turn.doing ? h('p', { class: 'doing' }, h('i', { class: 'dot' }), t.steps[turn.doing]) : '',
      turn.error ? h('p', { class: 'warn' }, icon('alert', 20), h('span', null, turn.error)) : '',
      turn.sources.map((x) => sourceRow(x.id)),
      done && turn.revised && app.canUndo && turn === app.turns.at(-1) ? h('p', { class: 'acts' }, undo(app)) : ''));
}

/** 답의 근거가 된 곳. 누르면 자료를 편다. */
function sourceRow(id) {
  const { t } = app, p = app.boot.byId[id], photo = app.photo(id);
  return h('button', { type: 'button', class: 'line', onclick: () => pick(id) }, photo ? h('img', { src: photo.small, alt: '', loading: 'lazy', referrerpolicy: 'no-referrer' }) : h('i'),
    h('span', null, h('b', null, app.name(id)), h('span', null, p.menu ? t.list([t.meal1, p.menu[app.lang]]) : t.list([t.category[p.category], t.setting[p.setting]]))), icon('right', 18));
}

function drawNext() {
  const { t } = app, next = app.busy ? [] : app.turns.at(-1)?.next ?? [];
  $('#next').replaceChildren(...(next.length ? [h('h2', null, t.talk.next), h('ul', null, next.map((x) => h('li', null, h('button', { type: 'button', onclick: () => send({ message: x }) }, x, icon('right', 18)))))] : []));
}

/** 좁은 화면에서 지도를 크게 편다. 창을 닫으면 지도를 제자리로 돌린다. */
function openMap() {
  const map = $('#map'), home = map.parentNode;
  dialog('mapbox', app.t.map, app.t.close, map).addEventListener('close', () => home.append(map));
}

/** 대화 칸의 높이를 화면에 보이는 만큼으로 맞춰, 적는 칸이 늘 보이게 한다. */
function fitTalk() {
  const { top, bottom } = $('.cols').getBoundingClientRect();
  $('.talk').style.height = small() ? '' : `${Math.max(320, Math.min(innerHeight, bottom) - Math.max(0, top))}px`;
}

/** 장소를 골라 자료를 편다. */
function pick(id, fromList) {
  app.picked = id;
  if (id) openPlace(app, id, fromList);
  app.map.render();
}

// 첫 화면 ------------------------------------------------------------------

function drawFirst() {
  const { t } = app, f = t.first, was = $('#first textarea')?.value ?? '';
  const input = h('textarea', { rows: 3, maxlength: 500, enterkeyhint: 'send', placeholder: f.ph, 'aria-label': f.title });
  input.value = was;
  const form = h('form', { class: 'ask' }, input, h('button', { type: 'submit', class: 'main' }, f.go));
  listen(form, input);
  const plan = app.samples[app.lang];
  $('#first').replaceChildren(
    h('div', { class: 'start' }, h('h2', { class: 'jeju' }, f.title), h('p', { class: 'sub' }, f.sub), form,
      h('div', { class: 'egs' }, h('h3', null, f.egs), h('ul', null, app.boot.examples[app.lang].map(([name, text]) => h('li', null, h('button', { type: 'button', onclick: () => send({ message: text }) }, h('b', null, name), h('span', null, text), icon('right', 20)))))),
      h('p', { class: 'alt' }, h('button', { type: 'button', 'aria-haspopup': 'dialog', onclick: () => openAll(app) }, f.pick))),
    plan ? sampleBoard(app, plan) : '');
}

/** 첫 화면 아래의 견본. 첫째 예시를 서버가 미리 짠 것이라, 눌렀을 때 나오는 것과 같다. */
async function loadSample(lang) {
  if (lang in app.samples) return;
  app.samples[lang] = await api.sample(lang).catch(() => null);
  if (lang === app.lang && !app.turns.length) drawFirst();
}

// 머리줄과 바닥글 --------------------------------------------------------------

function drawTop() {
  const { t } = app, busy = { disabled: app.busy };
  redraw($('#tools'),
    h('button', { type: 'button', class: 'opt', 'aria-haspopup': 'dialog', onclick: () => openPlaces(app) }, t.placeCount(app.boot.places.length)),
    sizeButton('opt'),
    app.turns.length ? h('button', { type: 'button', class: 'reset', onclick: restart, ...busy }, t.reset) : '',
    h('div', { class: 'langs', role: 'group', 'aria-label': t.language }, icon('globe'), Object.entries(LANGS).map(([k, name]) => h('button', { type: 'button', lang: k, 'aria-pressed': String(k === app.lang), onclick: () => switchLang(k) }, name))));
}

/** 글자를 크게 보거나 되돌린다. */
function sizeButton(cls = '') {
  const big = document.documentElement.classList.contains('big');
  return h('button', { type: 'button', class: cls, onclick: () => { setSize(!big); drawTop(); drawFoot(); } }, big ? app.t.sizeNormal : app.t.sizeBig);
}

function setSize(big) {
  document.documentElement.classList.toggle('big', big);
  keep.set('size', big ? 'big' : '');
  if (app.boot) { app.map.resize(); drawPlan(); }
}

const link = (href, label) => h('a', { href, target: '_blank', rel: 'noreferrer' }, label);

function drawFoot() {
  const { t, boot } = app, day = boot.places.map((p) => p.checked).sort()[0];
  $('#foot').replaceChildren(
    h('p', { class: 'm-nav' }, h('button', { type: 'button', onclick: () => openPlaces(app) }, t.placeCount(boot.places.length)), sizeButton(), app.turns.length ? h('button', { type: 'button', disabled: app.busy, onclick: restart }, t.reset) : ''),
    h('p', null, [...t.about.map((x) => (typeof x === 'function' ? x(t.day(day)) : x)), t.help].filter(Boolean).join(app.lang === 'zh' ? '' : ' '), ' ', h('button', { type: 'button', class: 'link', 'aria-haspopup': 'dialog', onclick: openCredits }, t.credits)));
}

function openCredits() {
  const { t, boot } = app, rows = Object.entries(boot.photos);
  dialog('sheet', t.credits, t.close, h('div', { class: 's-body credits' }, h('p', null, t.mapCredit, ' ', link('https://www.openstreetmap.org/copyright', boot.map.attribution), ', ODbL'), h('p', null, t.weatherCredit, ' ', link('https://open-meteo.com/', 'Open-Meteo'), ', CC BY 4.0'), h('p', null, t.fontCredit),
    h('p', { class: 'note' }, rows.length ? t.photoNote : t.noPhotos),
    h('ul', null, rows.map(([id, p]) => { const [by, terms] = app.credit(p); return h('li', null, app.name(id), ' ', link(p.page, by), ', ', p.license_url ? link(p.license_url, terms) : terms); }))));
}

// 언어와 시작 ----------------------------------------------------------------

/** 자료를 받기 전에도 보일 수 있는 글. */
function setWords(lang) {
  Object.assign(app, { lang, t: TEXT[lang] });
  const { t } = app;
  document.documentElement.lang = lang === 'zh' ? 'zh-CN' : lang;
  document.title = t.title;
  $('#title').textContent = t.title;
  $('#input').placeholder = t.talk.ph;
  $('#input').setAttribute('aria-label', t.talk.ph);
  $('#see-map').textContent = t.map;
}

function setLang(lang) {
  setWords(lang);
  keep.set('lang', lang);
  app.map.setLang();
  drawState();
  loadSample(lang);
}

/** 사람이 언어를 바꾸면 화면만 바꾸고, 앞의 답도 그 언어로 다시 들을 수 있게 권한다. */
function switchLang(lang) {
  if (lang === app.lang) return;
  closeSheet();
  setLang(lang);
  const last = app.turns.at(-1);
  if (last && !app.busy) last.next = app.plan ? [app.t.again] : [];
  drawTalk();
}

/** 일정에 따라 달라지는 곳. */
function drawPlan() {
  document.body.classList.toggle('no-plan', !app.plan);
  drawBoard($('#board'), app);
  drawTimetable($('#times'), app);
  drawChecks($('#checks'), app);
}

/** 상태에 따라 달라지는 곳을 모두 다시 그린다. */
function drawState() {
  document.body.dataset.view = app.turns.length ? 'work' : 'first';
  drawTop();
  drawFoot();
  if (app.turns.length) { drawConditions($('#cond'), app); drawPlan(); } else drawFirst();
  const button = $('#send');
  button.textContent = app.busy ? app.t.stop : app.t.send;
  button.classList.toggle('busy', app.busy);
  fitTalk();
}

async function restart() {
  const old = app.session;
  Object.assign(app, { session: newSession(), plan: null, was: null, planCode: null, changed: new Set(), canUndo: false, picked: null, turns: [] });
  api.reset(old, app.lang).catch(() => {});
  app.cond = await api.reset(app.session, app.lang).catch(() => app.boot.defaults);
  app.map.setPlan(null);
  $('#input').value = '';
  drawState();
  drawTalk();
  scrollTo(0, 0);
}

/** 글을 적는 칸. Enter로 보내고, 답하는 동안에는 단추가 멈춤이 된다. */
function listen(form, input) {
  const submit = () => { if (input.value.trim() && !app.busy) { const message = input.value; input.value = ''; send({ message }); } else if (!app.busy) input.focus(); };
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    if (!app.busy) submit();
    else if (performance.now() - app.since > 500) stopper?.abort(); // 보내기를 두 번 누른 것은 멈춤으로 보지 않는다
  });
  input.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' || e.shiftKey || e.isComposing || e.keyCode === 229) return; // 한글을 조합하는 중의 Enter는 글자를 맺는 것이다
    e.preventDefault();
    submit();
  });
}

/** 처음 온 사람에게는 브라우저의 언어로 보인다. 세 언어가 아니면 영어로 보인다. */
function firstLang() {
  const saved = keep.get('lang');
  return saved in LANGS ? saved : (navigator.languages ?? [navigator.language]).map((x) => x.slice(0, 2).toLowerCase()).find((x) => x in LANGS) ?? 'en';
}

async function start() {
  const lang = firstLang();
  setWords(lang);
  setSize(keep.get('size') === 'big');
  try {
    const boot = await api.bootstrap();
    boot.byId = Object.fromEntries([...boot.places, ...boot.restaurants, ...boot.hubs].map((x) => [x.id, x]));
    boot.hubIds = new Set(boot.hubs.map((x) => x.id));
    Object.assign(app, { boot, cond: boot.defaults });
  } catch {
    $('#first').replaceChildren(h('div', { class: 'start' }, h('p', { class: 'warn' }, icon('alert', 20), h('span', null, app.t.failed)), h('button', { type: 'button', onclick: () => location.reload() }, app.t.reload)));
    return;
  }
  app.map = new IslandMap($('#map'), app);
  setLang(lang);
  listen($('#write'), $('#input'));
  $('#see-map').addEventListener('click', openMap);
  addEventListener('scroll', fitTalk, { passive: true });
  new ResizeObserver(fitTalk).observe(document.body);
}

start();
