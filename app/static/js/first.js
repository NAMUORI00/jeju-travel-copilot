/** 첫 화면. 검색창에 말로 적거나 칸을 골라서 짠다. 그 옆에 오늘 날씨, 아래에 갈 만한 곳을 둔다. */
import { booking, drawCells, openAll } from './conditions.js';
import { icon } from './icons.js';
import { credit, pic, tiles } from './photo.js';
import { $, glide, h, jejuNow } from './util.js';
import { isRain, temps } from './words.js';

const DRY = 'hyeopjae-beach', WET = 'seogwipo-maeil-olle-market'; // 검색창 뒤에 까는 사진. 비 오는 날에는 비를 피할 수 있는 곳을 보인다

export function drawFirst(app) {
  const { t, boot } = app, view = boot.defaults.sky.id === 'rain' ? WET : DRY;
  return [
    h('div', { class: 'hero' }, pic(app, view, { eager: true, plain: true }), h('section', { class: 'wish', id: 'wish' }, wish(app)), h('p', { class: 'by' }, app.name(view), t.comma, credit(app, view))),
    h('div', { class: 'portal' },
      booking(app),
      today(app),
      h('section', { class: 'box ways' }, h('h2', null, t.first.egs), h('ul', null, boot.examples[app.lang].map(([, text], i) => h('li', null,
        h('button', { type: 'button', class: 'way-row', onclick: () => app.send({ message: text }) }, icon('search', 20), h('span', { class: 'said' }, text), h('span', { class: 'strip', 'aria-hidden': 'true' }, strip(app, i))))))),
      h('section', { id: 'all', class: 'box all' }, gallery(app))),
  ];
}

/** 보기를 누르면 들르게 될 곳의 사진. */
function strip(app, i) {
  const plan = app.samples[app.lang]?.[i];
  return (plan?.stops ?? []).filter((s) => app.photo(s.id)).slice(0, 4).map((s) => pic(app, s.id, { size: 'small', plain: true, eager: true }));
}
/** 견본이 늦게 오면 적던 글을 건드리지 않고 사진만 채운다. */
export const fillStrips = (app) => document.querySelectorAll('.way-row .strip').forEach((el, i) => el.replaceChildren(...strip(app, i)));

/** 오늘 날씨를 지금부터 다섯 시간. */
function today(app) {
  const { t, boot } = app, f = t.first, w = boot.defaults.sky, known = w.from !== 'none', from = Math.min(19, Math.floor(jejuNow().t / 60));
  const fine = boot.places.filter((p) => p.rain === 'fine').length;
  return h('section', { class: 'box today' }, h('h2', null, known ? f.today(t.wx[w.id]) : f.anyDay),
    known && h('p', null, f.degrees(temps(app, w, 540, 1200))),
    known && h('ol', { class: 'next' }, Array.from({ length: 5 }, (_, i) => from + i).map((x) => h('li', { class: isRain(w.rain[x]) ? 'wet' : null }, h('span', null, t.hour(x)), h('b', null, t.temp(Math.round(w.temp[x]))), h('span', null, `${Math.round((w.rain[x] ?? 0) * 10) / 10}mm`)))),
    h('p', null, f.fine(fine)),
    h('button', { type: 'button', class: 'btn', onclick: () => { look = 'rain'; drawGallery(app, $('#all')); $('#all').scrollIntoView({ behavior: glide() }); } }, f.seeFine));
}

/** 묻는 칸. 일정을 짜는 동안에는 무엇을 하고 있는지 이 자리에서 알린다. */
export function wish(app) {
  const { t, busy } = app, f = t.first, turn = app.turns.at(-1);
  if (busy && turn) {
    return [h('h1', { class: 'asked', lang: turn.asked, tabindex: -1 }, turn.mine), h('p', { class: 'making' }, t.steps[turn.doing] ?? t.steps.read), h('p', null, h('button', { type: 'button', class: 'btn', onclick: app.stop }, t.stop))];
  }
  const input = h('textarea', { id: 'wish-text', rows: 2, maxlength: 500, enterkeyhint: 'send', placeholder: f.ph, 'aria-labelledby': 'wish-title' });
  input.value = app.draft;
  input.addEventListener('input', () => { app.draft = input.value; });
  const form = h('form', { class: 'ask' }, input, h('button', { type: 'submit', class: 'find' }, icon('search', 22), h('span', null, f.go)));
  app.listen(form, input);
  return [h('h1', { id: 'wish-title', tabindex: -1 }, f.title), h('p', { class: 'sub' }, f.sub), form, app.failure ? h('p', { class: 'warn' }, icon('alert', 20), h('span', null, t[app.failure])) : ''];
}

// 갈 만한 곳 ----------------------------------------------------------------

let look = 'all';
const FAMOUS = ['seongsan-ilchulbong', 'udo-island', 'hyeopjae-beach', 'cheonjiyeon-waterfall', 'saebyeol-oreum', 'daepo-jusangjeolli-cliff', 'camellia-hill', 'bijarim-forest', 'manjanggul-lava-tube', 'aqua-planet-jeju', 'seopjikoji', 'osulloc-tea-museum']; // 처음 온 사람도 아는 곳을 앞에 둔다
const rank = (p) => (FAMOUS.indexOf(p.id) + 1 || 99);

const drawGallery = (app, root) => root.replaceChildren(...gallery(app));

export function gallery(app) {
  const { t, boot } = app, list = boot.places.filter((p) => app.photo(p.id) && (look === 'all' || (look === 'rain' ? p.rain === 'fine' : p.region === look))).sort((a, b) => rank(a) - rank(b));
  const tabs = [['all', t.all], ['rain', t.gallery.rain], ...Object.keys(t.region).map((r) => [r, t.region[r]])];
  const pick = (k) => (e) => { const root = e.currentTarget.closest('.all'); look = k; drawGallery(app, root); root.querySelector('[aria-pressed=true]').focus({ preventScroll: true }); };
  return [h('h2', null, t.gallery.title(list.length)), h('div', { class: 'tabs', role: 'group', 'aria-label': t.gallery.choose }, tabs.map(([k, name]) => h('button', { type: 'button', 'aria-pressed': String(k === look), onclick: pick(k) }, name))),
    tiles(app, list.map((p) => p.id), (id) => { const p = boot.byId[id]; return [h('b', null, app.name(id)), h('span', null, t.list([p.area[app.lang], t.category[p.category]]))]; }, app.pick)];
}

// 일정이 없을 때 --------------------------------------------------------------

/** 일정을 짜지 못했거나, 일정 대신 궁금한 것을 물은 때. 답을 크게 보이고 바로 이어서 고칠 수 있게 한다. */
export function drawNone(app) {
  const { t } = app, turn = app.turns.findLast((x) => x.done) ?? app.turns.at(-1), lang = turn.done?.lang ?? app.lang, shown = turn.sources.map((x) => x.id).filter((id) => app.photo(id));
  const title = turn.code ? t.noPlan[turn.code] ?? t.noPlan.none : turn.mine;
  const lines = turn.says.map((s) => s.text).filter((x) => x !== title);
  return [
    app.replyBox,
    h('section', { class: 'box reason' }, h('h1', { tabindex: -1 }, title), lines.map((x) => h('p', { class: 'say', lang }, x)),
      app.canUndo && h('p', null, h('button', { type: 'button', class: 'btn', onclick: () => app.send({ action: { op: 'undo' } }) }, t.undoLast)),
      turn.code ? drawCells(app) : h('p', null, h('button', { type: 'button', class: 'btn main', onclick: () => openAll(app) }, t.first.pick)), app.hintsBox),
    shown.length ? h('section', { class: 'box seen' }, tiles(app, shown, (id) => [h('b', null, app.name(id)), credit(app, id)], app.pick)) : '',
    h('section', { id: 'all', class: 'box all' }, gallery(app)),
  ];
}
