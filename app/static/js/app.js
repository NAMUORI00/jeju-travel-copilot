/** 화면의 상태를 들고, 서버에서 오는 사건에 맞춰 첫 화면과 하루 일정, 위의 검색창과 답을 그린다. */
import * as api from './api.js';
import { differs, drawBar, drawReply } from './bar.js';
import { openCondition, patchText } from './conditions.js';
import { answer, drawDay, jump, markTab, says } from './day.js';
import { drawFirst, drawNone, fillStrips, wish } from './first.js';
import { LANGS, TEXT } from './i18n.js';
import { icon } from './icons.js';
import { IslandMap } from './map.js';
import { closeSheet, openCredits, openPlace, openPlaces } from './sheet.js';
import { $, dialog, glide, h, hhmm, popover, redraw } from './util.js';
import { aboutOne } from './words.js';

const newId = () => `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
/** 브라우저에 남겨 두는 작은 설정. 막혀 있어도 화면은 그대로 쓴다. */
const box = (name) => ({ get: (k) => { try { return window[name].getItem(k); } catch { return null; } }, set: (k, v) => { try { window[name].setItem(k, v); } catch { /* 저장하지 못해도 그대로 쓴다 */ } } });
const keep = box('localStorage'), tab = box('sessionStorage'); // 하던 일정은 그 탭에서만 이어 쓴다

const app = {
  lang: 'ko', t: TEXT.ko, boot: null, session: newId(),
  cond: null, plan: null, changed: new Set(), busy: false, since: 0, canUndo: false, same: false,
  turns: [], reply: null, // reply는 답을 펴 둔 차례
  replyBox: h('div', { id: 'reply' }), hintsBox: h('div', { id: 'hints', role: 'group' }),
  intro: null, told: {}, // 하루 전체를 두고 한 말과, 장소마다 한 말
  past: [], queued: null, next: null, drawnUndo: false, // 지나온 일정과 그때 한 말, 답하는 동안 누른 것, 새로 고치기 전의 권하는 말
  swap: null, picked: null, draft: '', book: null, failure: '', map: null, mapBox: null, samples: {},
  name(id) { const n = app.boot.byId[id]; return n.name?.[app.lang] ?? n[app.lang]; },
  photo: (id) => app.boot.photos[id],
  /** 저작자와 허락 조건은 언어마다 다른 이름이 있으면 그 언어로 쓴다. */
  credit: (p) => [p.author, p.license].map((x) => (typeof x === 'string' ? x : x[app.lang])),
  send, draw, listen, openSwap,
  stop: () => stopper?.abort(),
  openCondition: (anchor, key) => openCondition(app, anchor, key),
  /** 장소를 골라 자료를 편다. */
  pick(id) { app.picked = id; openPlace(app, id); app.map.render(); },
  closed() { app.picked = null; app.map.render(); },
};
let stopper = null;

// 대화 --------------------------------------------------------------------

/** 글, 화면에서 바꾼 조건(patch), 단추(action) 가운데 하나를 서버에 보낸다. */
async function send(input) {
  const message = (input.message ?? '').trim();
  if (app.busy) { if (app.plan && (input.patch || input.action) && performance.now() - app.since > 500) { (app.queued ??= []).push(input); drawReply(app); } return; } // 설명을 쓰는 동안 누른 것은 두었다가 이어서 보낸다
  if (!message && !input.patch && !input.action) return;
  const turn = { mine: message || label(input), byScreen: !message, asked: app.lang, says: [], sources: [], next: [], doing: 'read', again: message === app.t.again };
  const before = { cond: app.cond, plan: app.plan, canUndo: app.canUndo }, known = Boolean(app.plan) || app.turns.some((x) => x.done), opening = !app.turns.length && !app.plan;
  app.turns.push(turn);
  if (app.swap) { app.map.setPicks(null, []); app.map.fit(); }
  Object.assign(app, { busy: true, since: performance.now(), changed: new Set(), swap: null, same: false, failure: '', reply: opening ? null : turn });
  stopper = new AbortController();
  draw();
  if (opening) scrollTo(0, 0);
  else if (!turn.byScreen) jump(app.replyBox);
  try {
    const body = { session: app.session, lang: app.lang, known, message, patch: input.patch, action: input.action };
    for await (const [name, data] of api.chat(body, stopper.signal)) on[name]?.(turn, data, input);
    if (!turn.done && !turn.error) turn.error = 'broken';
  } catch (e) {
    turn.halted = e.name === 'AbortError';
    turn.error = turn.halted ? 'stopped' : 'failed';
  }
  if (turn.error) await settle(turn, before);
  const [next, ...rest] = turn.error ? [] : (app.queued ?? []).filter(({ action: x }) => !x?.id || x.op === 'add' || app.plan?.stops.some((s) => s.id === x.id));
  Object.assign(app, { busy: false, queued: rest.length ? rest : null });
  turn.doing = null;
  if (turn.error && (opening || turn.lost) && !app.plan) { // 첫 부탁이 닿지 않았거나 일정이 만료되었으면 적은 글을 돌려주고 다시 묻는다
    const { cond: c } = before, made = turn.lost ? app.turns.findLast((x) => x.plan && !x.revised && !x.byScreen)?.mine ?? '' : message;
    if (turn.lost) app.book = { start_place: c.start_place, regions: c.regions, ...(c.day >= app.cond.today && { day: c.day }), start: c.start, end: c.end, adults: c.adults, children: c.children };
    Object.assign(app, { turns: [], reply: null, intro: null, told: {}, past: [], draft: made, failure: turn.halted ? '' : turn.error });
    draw();
    scrollTo(0, 0);
    $('#wish-text')?.focus({ preventScroll: true });
  } else if (turn.error) {
    const made = turn.halted && turn.plan; // 일정은 다 나왔고 설명만 멈춘 때
    app.reply = made && !turn.revised ? null : turn;
    if (message && !made && !$('#input').value) $('#input').value = message;
    draw();
  } else if (app.canUndo !== app.drawnUndo) draw(); // 되돌리기 단추가 생기거나 없어진다
  else { drawHead(); drawBar(app); }
  $('#live').textContent = turn.error ? app.t[turn.error] : turn.says.map((x) => x.text).join(' ');
  if (app.plan && !turn.error) tab.set('said', JSON.stringify({ session: app.session, intro: app.intro, told: app.told, next: turn.next, lang: turn.done?.lang }));
  if (next) send(next);
}

/** 같은 조건인지 견줄 때 쓰는 값. */
const condKey = (c) => JSON.stringify([c.sky?.id, ...Object.entries(c).filter(([k]) => !['said', 'lang', 'source', 'sky', 'region_text'].includes(k))]);

/** 답이 끝까지 오지 않았으면 조건과 일정을 서버가 알고 있는 것으로 맞춘다. */
async function settle(turn, before) {
  if (turn.busy) { Object.assign(app, before); return; } // 서버가 받지 않은 말이라 아무것도 바뀌지 않았다
  try {
    const now = turn.lost ? { conditions: await api.reset(app.session, app.lang), plan: null, undo: false } : await api.state(app.session);
    Object.assign(app, { cond: now.conditions, plan: now.plan, canUndo: now.undo });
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
    if (d.state === 'start') $('#live').textContent = app.t.steps[d.name] ?? '';
    if (app.reply === turn) drawReply(app);
    else if ($('.making')) $('.making').textContent = app.t.steps[turn.doing] ?? app.t.steps.read;
    else if ($('#wish')) $('#wish').replaceChildren(...wish(app).flat().filter(Boolean));
  },
  conditions(turn, d) {
    const before = app.cond;
    app.changed = new Set(Object.keys(d).filter((k) => !['said', 'lang', 'source', 'sky', 'region_text'].includes(k) && JSON.stringify(d[k]) !== JSON.stringify(before[k])));
    turn.from ??= before;
    turn.cond = d;
    app.cond = d;
  },
  plan(turn, d, { action }) {
    const old = app.plan, at = old?.stops.findIndex((s) => s.id === action?.id) ?? -1, held = hold();
    Object.assign(app, { plan: d.plan, canUndo: app.canUndo || Boolean(old) });
    Object.assign(turn, { code: d.plan ? null : d.code ?? 'none', plan: Boolean(d.plan), revised: Boolean(old && d.plan?.diff), was: old });
    if (old) app.past.push({ plan: old, key: condKey(turn.from ?? app.cond), intro: app.intro, told: { ...app.told } });
    const back = old && d.plan && !d.plan.diff && !turn.again ? app.past.findLast((x) => x.key === condKey(app.cond) && !differs(x.plan, d.plan)) : null; // 되돌렸거나 이미 그대로인 일정이면 그때 하던 말도 되살린다
    turn.kept = Boolean(back);
    tab.set('said', ''); // 새 일정에 앞 일정의 말이 붙지 않게 지운다
    app.intro = back?.intro ?? null;
    app.same = turn.revised && !app.changed.size && !differs(old, d.plan);
    if (back) Object.assign(app, { told: { ...back.told }, reply: turn, swap: null });
    else if (!turn.revised) Object.assign(app, { told: {}, reply: null, swap: null }); // 하루를 처음부터 짰으면 답은 일정 머리에 적는다
    app.map.setPlan(app.plan);
    app.swap = null;
    draw();
    if (back && turn.byScreen && document.body.classList.contains('away')) { // 답이 화면 밖에 있으면 보던 자리에 그대로 둔다
      held();
      if (document.activeElement === $('#main h1')) [...document.querySelectorAll('li.stop h3')].find((x) => x.getBoundingClientRect().top > 120)?.focus({ preventScroll: true });
      return;
    }
    if (back) { jump(app.replyBox); return; }
    if (!turn.revised) { scrollTo(0, 0); return; }
    const { stops } = d.plan, fresh = stops.find((s) => s.change?.kind === 'new'), next = fresh ?? (action?.op === 'remove' ? stops[Math.min(at, stops.length - 1)] : null);
    if (turn.byScreen && next) {
      const row = $(`#s-${next.id}`);
      jump(row);
      row.querySelector('h3').focus({ preventScroll: true });
    } else if (turn.byScreen) held();
    else jump(app.replyBox); // 말로 고친 때에는 답부터 보인다
  },
  say(turn, d) {
    turn.says.push(d);
    listenTo(turn);
  },
  sources(turn, d) { turn.sources = d.items; if (app.reply === turn) drawReply(app); },
  done(turn, d) {
    Object.assign(turn, { done: d, next: d.next, doing: null });
    app.canUndo = d.undo;
    app.busy = false;
    if (turn.again && app.plan) { Object.assign(app, { told: {}, reply: null }); listenTo(turn); }
    if (d.lang !== app.lang && app.lang === turn.asked) setLang(d.lang);
    else if (app.plan) drawBar(app); else draw();
  },
  error(turn, d) {
    turn.lost = d.code === 'lost';
    turn.busy = d.code === 'busy';
    turn.error = { lost: 'lost', busy: 'tooMany' }[d.code] ?? 'broken';
  },
};

/** 비서가 한 말을 나눈다. 하루 전체를 두고 한 말은 일정 머리에, 한 곳만 두고 한 말은 그곳에 둔다. */
function listenTo(turn) {
  if (!app.plan) { if (app.reply === turn) drawReply(app); return; }
  if (turn.kept) { if (app.reply === turn) drawReply(app); return; }
  const lang = turn.done?.lang ?? turn.cond?.lang ?? app.lang;
  if (!turn.revised && (turn.plan || turn.again)) app.intro = { lang, lines: turn.says.filter((x) => x.by !== 'code' || !x.text.includes(hhmm(app.plan.finish.t))).map((x) => x.text) }; // 마치는 시각은 바로 위에 있다
  else if (!turn.revised) { if (app.reply === turn) drawReply(app); return; }
  const told = {};
  for (const { text, by } of turn.says) {
    const id = aboutOne(app, text, lang), stop = id && app.plan.stops.find((s) => s.id === id);
    if (stop && (!turn.revised || (by === 'model' && stop.change?.kind === 'new'))) (told[id] ??= { lang, lines: [] }).lines.push(text);
  }
  Object.assign(app.told, told);
  $('#answer')?.replaceChildren(...[answer(app)].flat().filter(Boolean));
  for (const s of app.plan.stops) $(`#s-${s.id} .says`)?.replaceChildren(...says(app, s));
  if (app.reply === turn) drawReply(app);
}

/** 다시 그려도 보던 곳이 그대로 있게, 화면 위쪽에 가까운 곳을 기억해 둔다. */
function hold() {
  const far = (x) => Math.abs(x.getBoundingClientRect().top - 160), el = [...document.querySelectorAll('#main [id]')].filter((x) => x.id !== 'reply' && x.getBoundingClientRect().height).sort((a, b) => far(a) - far(b))[0], top = el?.getBoundingClientRect().top;
  return () => { const now = el && document.getElementById(el.id); if (now) scrollBy(0, now.getBoundingClientRect().top - top); };
}

/** 그 자리에서 바꿀 곳을 펴거나 접는다. */
function openSwap(id) {
  const back = app.swap, held = hold();
  app.swap = id;
  draw();
  app.map.setPicks(id, id ? app.plan.stops.find((s) => s.id === id).alts.map((a) => a.id) : []);
  if (!id) { held(); app.map.fit(); $(`#s-${back} .acts [aria-expanded]`)?.focus({ preventScroll: true }); return; }
  jump($(`#s-${id}`));
  $(`#s-${id} .alts h4`).focus({ preventScroll: true });
}

// 그리기 -------------------------------------------------------------------

/** 상태에 따라 달라지는 곳을 모두 다시 그린다. */
function draw() {
  const { plan, turns } = app, view = plan ? 'day' : turns.length > 1 || (turns.length && !app.busy) ? 'none' : 'first', { body } = document;
  const lost = document.activeElement?.closest('#main, #toast'), at = lost && document.activeElement.closest('#main [id^="s-"]')?.id; // 다시 그리면 사라질 자리에 초점이 있었으면 새 화면의 머리로 옮긴다
  const held = body.dataset.view === view && scrollY ? hold() : null;
  body.dataset.view = view;
  $('#bar').hidden = view === 'first';
  drawHead();
  $('#main').className = view;
  $('#main').replaceChildren(...{ day: drawDay, none: drawNone, first: drawFirst }[view](app).filter(Boolean));
  drawFoot();
  drawBar(app);
  held?.();
  if (view === 'day') { app.map.resize(); markTab(); }
  app.drawnUndo = app.canUndo;
  if (lost && (document.activeElement === body || !document.activeElement)) ((at && $(`#${at} h3`)) || $('#main h1'))?.focus({ preventScroll: true });
}

function drawHead() {
  const { t } = app;
  redraw($('#head'),
    h('button', { type: 'button', class: 'brand', onclick: () => scrollTo({ top: 0, behavior: glide() }) }, t.title),
    h('nav', { 'aria-label': t.menu }, tools().map(([name, on, attrs]) => h('button', { type: 'button', class: 'link', onclick: on, ...attrs }, name))),
    h('div', { class: 'langs', role: 'group', 'aria-label': t.language }, Object.entries(LANGS).map(([k, name]) => h('button', { type: 'button', lang: k, 'aria-pressed': String(k === app.lang), 'aria-label': name, onclick: () => switchLang(k) }, h('span', { class: 'long' }, name), h('span', { class: 'short' }, { ko: '한', en: 'EN', zh: '中' }[k])))),
    h('button', { type: 'button', class: 'menu', 'aria-haspopup': 'dialog', onclick: (e) => { const close = popover(e.currentTarget, t.menu, t.close, h('ul', { class: 'menu-list' }, tools().map(([name, on, attrs]) => h('li', null, h('button', { type: 'button', class: 'line', ...attrs, onclick: () => { close(); on(); } }, name))))); } }, t.menu));
}

const tools = () => {
  const { t } = app, big = document.documentElement.classList.contains('big');
  return [
    (app.plan || app.turns.length) && [t.placeCount(app.boot.places.length), () => openPlaces(app), { 'aria-haspopup': 'dialog' }],
    [big ? t.sizeNormal : t.sizeBig, () => { setSize(!big); draw(); }],
    (app.plan || app.turns.length) && [t.reset, askRestart, { disabled: app.busy }],
  ].filter(Boolean);
};

function setSize(big) {
  document.documentElement.classList.toggle('big', big);
  keep.set('size', big ? 'big' : '');
}

function drawFoot() {
  const { t, boot } = app, day = boot.places.map((p) => p.checked).sort()[0];
  $('#foot').replaceChildren(h('p', null, [...t.about.map((x) => (typeof x === 'function' ? x(t.day(day)) : x)), t.help].join(app.lang === 'zh' ? '' : ' ')), h('p', null, h('button', { type: 'button', class: 'link', 'aria-haspopup': 'dialog', onclick: () => openCredits(app) }, t.credits)));
}

// 언어와 시작 ----------------------------------------------------------------

/** 자료를 받기 전에도 보일 수 있는 글. */
function setWords(lang) {
  Object.assign(app, { lang, t: TEXT[lang] });
  document.documentElement.lang = lang === 'zh' ? 'zh-CN' : lang;
  document.title = app.t.title;
}

function setLang(lang) {
  const held = hold();
  setWords(lang);
  keep.set('lang', lang);
  app.map.setLang();
  draw();
  held();
  loadSamples(lang);
}

/** 사람이 언어를 바꾸면 화면만 바꾸고, 앞의 답도 그 언어로 다시 들을 수 있게 권한다. */
function switchLang(lang) {
  if (lang === app.lang) return;
  closeSheet();
  setLang(lang);
}

/** 예시마다 서버가 미리 짠 일정. 눌렀을 때 나오는 것과 같고, 예시 옆에 들르는 곳의 사진을 보이는 데 쓴다. */
async function loadSamples(lang) {
  if (lang in app.samples) return;
  app.samples[lang] = await api.sample(lang).catch(() => null);
  if (lang === app.lang) fillStrips(app);
}

/** 짜 둔 일정이 있으면 지워도 되는지 한 번 묻는다. */
function askRestart() {
  const { t } = app, btn = (name, on, cls) => h('button', { type: 'button', class: cls, onclick: () => { ask.close(); on?.(); } }, name);
  if (!app.plan) { restart(); return; }
  const ask = dialog('small', t.reset, t.close, h('div', null, h('p', null, t.sureReset), h('p', { class: 'acts' }, btn(t.reset, restart, 'btn main'), btn(t.keepPlan, null, 'btn'))));
}

async function restart() {
  const old = app.session;
  Object.assign(app, { queued: null, past: [], next: null, session: newId(), book: null, plan: null, changed: new Set(), canUndo: false, picked: null, swap: null, turns: [], reply: null, intro: null, told: {}, draft: '', failure: '' });
  tab.set('session', app.session);
  api.reset(old, app.lang).catch(() => {});
  app.cond = await api.reset(app.session, app.lang).catch(() => app.boot.defaults);
  app.map.setPlan(null);
  $('#input').value = '';
  draw();
  scrollTo(0, 0);
  $('#main h1')?.focus({ preventScroll: true });
}

/** 글을 적는 칸. Enter로 보내고, 답하는 동안에는 단추가 멈춤이 된다. */
function listen(form, input) {
  const submit = () => { if (input.value.trim() && !app.busy) { const message = input.value; input.value = ''; app.draft = ''; if (!matchMedia('(hover: hover)').matches) input.blur(); send({ message }); } else if (!app.busy) input.focus(); };
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    if (!app.busy) submit();
    else if (performance.now() - app.since > 500) app.stop(); // 보내기를 두 번 누른 것은 멈춤으로 보지 않는다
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

/** 새로 고치기 전에 비서가 하던 말. */
function recall(session) {
  try { const x = JSON.parse(tab.get('said')); return x?.session === session ? { intro: x.intro, told: x.told ?? {}, next: { list: x.next ?? [], lang: x.lang } } : {}; } catch { return {}; }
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
    const old = tab.get('session'), was = old && await api.state(old).catch(() => null); // 새로 고쳐도 짜 둔 일정을 이어서 본다
    if (was?.plan) Object.assign(app, { session: old, cond: was.conditions, plan: was.plan, canUndo: was.undo, ...recall(old) });
    else tab.set('session', app.session);
  } catch {
    $('#main').replaceChildren(h('div', { class: 'offline' }, h('p', { class: 'warn' }, icon('alert', 20), h('span', null, app.t.failed)), h('button', { type: 'button', class: 'btn main', onclick: () => location.reload() }, app.t.reload)));
    return;
  }
  app.mapBox = h('div', { class: 'map' });
  app.map = new IslandMap(app.mapBox, app);
  if (app.plan) app.map.setPlan(app.plan);
  setLang(lang);
  listen($('#bar'), $('#input'));
  addEventListener('scroll', markTab, { passive: true });
  document.addEventListener('focusin', (e) => { if (e.target.matches(':is(.chip, .hint):focus-visible')) e.target.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }); // 옆으로 넘기는 줄에서 가려진 단추
  new IntersectionObserver(([e]) => document.body.classList.toggle('away', !e.isIntersecting), { rootMargin: '-130px 0px 0px' }).observe(app.replyBox); // 답이 화면 밖에 있으면 아래에 한 줄로 알린다
}

start();
