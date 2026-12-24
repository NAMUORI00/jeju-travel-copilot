/** 하루 일정. 왼쪽에 들르는 차례와 비용, 날씨를 두고 오른쪽 지도에 같은 번호로 보인다. */
import { drawCells } from './conditions.js';
import { icon } from './icons.js';
import { credit, pic, tiles } from './photo.js';
import { openChecks, openDriver } from './sheet.js';
import { $, glide, h, hhmm, jejuNow } from './util.js';
import { aboutOne, bare, changeText, isRain, isWet, openText, price, rainy, remarks, sky, told, troubles, wxText } from './words.js';

const link = (label, on, attrs) => h('button', { type: 'button', class: 'link', onclick: on, ...attrs }, label);
const btn = (label, on, attrs) => h('button', { type: 'button', class: 'btn', onclick: on, ...attrs }, label);
const korean = (p) => p.name?.ko ?? p.ko;
/** 그 자리를 붙박이 머리 바로 아래로 올린다. */
export const jump = (el, smooth) => { const { classList } = document.documentElement; classList.add('jumping'); el?.scrollIntoView({ block: 'start', behavior: smooth ? glide() : 'instant' }); classList.remove('jumping'); };

export function drawDay(app) {
  return [top(app), tabs(app), h('div', { class: 'mapwrap' }, app.mapBox), route(app), cost(app), weather(app), missed(app)];
}

// 맨 위 -------------------------------------------------------------------

function top(app) {
  const { t, plan, cond } = app, { start, finish } = plan, now = jejuNow(), bad = troubles(app);
  const retime = plan.day === now.day && now.t > Math.max(start.t, cond.now) + 5 && now.t < plan.deadline, undo = app.canUndo && !app.reply;
  return h('section', { class: 'top' }, app.replyBox,
    h('h1', { tabindex: -1 }, t.dayTitle(plan.day, cond.regions)),
    h('p', { class: 'sum' }, h('b', null, t.range(hhmm(start.t), hhmm(finish.t))), h('span', null, t.sum(t.cash(plan.totals.cost))), h('span', null, slack(app))),
    bad.length ? h('p', { class: 'warn' }, icon('alert', 20), h('span', null, t.sentences(bad))) : '',
    retime || undo ? h('p', { class: 'acts' }, retime && btn(t.retime(hhmm(now.t)), () => app.send({ patch: { now: now.t } })), undo && btn(t.undoLast, () => app.send({ action: { op: 'undo' } }))) : '',
    h('div', { class: 'answer', id: 'answer' }, answer(app)),
    app.hintsBox, drawCells(app));
}

/** 마치기로 한 시각까지 얼마나 남는지. */
function slack({ t, plan }) {
  const left = plan.deadline - plan.finish.t;
  return left < 0 ? t.late(hhmm(plan.deadline), t.span(-left)) : left ? t.left(hhmm(plan.deadline), t.span(left)) : t.exact(hhmm(plan.deadline));
}

/** 하루 전체를 두고 한 말. 한 곳만 두고 한 말은 그곳에 적는다. */
export function answer(app) {
  const said = app.intro;
  if (!said || said.lang !== app.lang) return '';
  return said.lines.filter((x) => !aboutOne(app, x, said.lang)).map((x) => h('p', null, x));
}

/** 누르면 그 자리로 간다. 어떤 것을 볼 수 있는지 한눈에 보이게 늘 위에 붙어 있다. */
function tabs(app) {
  const { t } = app, out = outside(app);
  const list = [['route', t.tab.route], ['cost', t.tab.cost], ['weather', t.field.weather], out.length && ['missed', missedTitle(app, true)]].filter(Boolean);
  return h('nav', { class: 'tabs jump', 'aria-label': t.understoodDay }, list.map(([id, name]) => h('a', { href: `#${id}`, onclick: (e) => { e.preventDefault(); jump($(`#${id}`), true); $(`#${id} h2`)?.focus({ preventScroll: true }); } }, name)));
}

/** 보고 있는 자리에 맞춰 탭을 짚는다. */
export function markTab() {
  const links = [...document.querySelectorAll('.jump a')], line = innerHeight * 0.4;
  if (!links.length) return;
  const at = scrollY + innerHeight >= document.documentElement.scrollHeight - 4 ? links.at(-1) : links.findLast((a) => $(a.getAttribute('href')).getBoundingClientRect().top < line) ?? links[0];
  for (const a of links) if (a === at) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
}

// 들르는 차례 ---------------------------------------------------------------

function route(app) {
  const { t, plan } = app, { start, stops, finish } = plan, rows = [edge(hhmm(start.t), t.leave(app.name(start.id)), start.since != null && t.leaveLater)];
  stops.forEach((s, i) => rows.push(leg(app, i ? stops[i - 1].end : start.t, s.start, s.leg), stop(app, s, i)));
  if (finish.id) rows.push(leg(app, stops.at(-1)?.end ?? start.t, finish.t, finish, true));
  rows.push(edge(hhmm(finish.t), finish.id ? t.arrive(app.name(finish.id)) : t.dayEnd, t.sunset(hhmm(plan.sunset))));
  const hour = (d) => () => app.send({ patch: { end: app.cond.end + d } });
  return h('section', { class: 'course', id: 'route' }, h('h2', { class: 'hid', tabindex: -1 }, t.tab.route), h('ol', null, rows),
    h('p', { class: 'acts' }, app.cond.end + 60 < 1440 && btn(t.longerDay, hour(60)), finish.t - start.t > 180 && btn(t.shorterDay, hour(-60))));
}

const edge = (time, name, note) => h('li', { class: 'edge' }, h('p', null, h('time', null, time), ' ', h('b', null, name)), note && h('p', { class: 'dim' }, note));

/** 사이의 길. 차로 얼마나 걸리고 얼마나 남는지. */
function leg({ t }, from, to, l, last) {
  const left = to - from - (l.min ?? 0);
  return h('li', { class: 'leg' }, h('p', null, h('span', null, l.min ? t.driveMin(l.min) : t.nextDoor), l.km ? h('span', null, t.km(l.km)) : '', !last && left > 0 ? h('span', null, t.spare(t.span(left))) : ''));
}

function stop(app, s, i) {
  const { t, lang } = app, p = app.boot.byId[s.id], todo = s.status === 'todo', c = s.change, name = app.name(s.id), photo = app.photo(s.id);
  const moved = c?.kind === 'moved', later = moved && c.from[0] !== s.start, instead = c?.kind === 'new' && c.instead_of;
  const dry = todo && !p.menu && p.rain === 'bad' && !isWet(s) && s.alts.find((a) => app.boot.byId[a.id].rain === 'fine'), wx = s.weather && wxText(app, s.weather);
  const open = app.swap === s.id, focus = (on) => () => app.map.point(on ? s.id : null);
  const img = photo && h('figure', null, h('button', { type: 'button', class: 'crop', 'aria-label': `${name}${t.comma}${t.more}`, onclick: () => app.pick(s.id) }, pic(app, s.id, { eager: i < 3, lost: (x) => x.closest('figure').remove() })), h('figcaption', null, credit(app, s.id)));
  return h('li', { id: `s-${s.id}`, class: ['stop', s.status, c?.kind === 'new' && 'new'].filter(Boolean).join(' '), onmouseenter: focus(true), onmouseleave: focus(false) },
    h('span', { class: 'num', 'aria-hidden': 'true' }, i + 1),
    h('div', { class: 'body' },
      h('div', { class: 'text' },
        h('p', { class: 'when' }, later && h('s', null, hhmm(c.from[0])), h('time', null, t.range(hhmm(s.start), hhmm(s.end))), h('span', null, t.span(s.end - s.start)), !todo && h('b', null, t.status[s.status]), moved && !later && h('b', null, changeText(app, s)), c?.kind === 'new' && h('b', null, t.isNew)),
        h('h3', { tabindex: -1 }, name, ' ', h('small', null, p.menu ? t.list([t.mealOf[s.meal], p.menu[lang]].filter(Boolean)) : t.category[p.category])),
        lang !== 'ko' && h('p', { class: 'kr', lang: 'ko' }, korean(p)),
        instead && h('p', { class: 'dim' }, t.insteadOf(app.name(instead))),
        h('div', { class: 'says' }, says(app, s))),
      img,
      h('ul', { class: 'facts' }, h('li', null, openText(app, p)), h('li', null, price(app, s, p)), wx && h('li', null, t.wxAt(wx, Boolean(sky(t, s.weather.rain, s.weather.wind))))),
      todo && h('div', { class: 'acts' },
        s.alts.length > 0 && btn(p.menu ? t.swapMeal : t.swap, () => app.openSwap(open ? null : s.id), { 'aria-label': `${name}${t.comma}${p.menu ? t.swapMeal : t.swap}`, 'aria-expanded': String(open) }),
        btn(t.remove, () => app.send({ action: { op: 'remove', id: s.id } }), { 'aria-label': `${name} ${t.remove}` }),
        btn(t.more, () => app.pick(s.id), { 'aria-label': `${name}${t.comma}${t.more}`, 'aria-haspopup': 'dialog' }),
        lang !== 'ko' && btn(t.driver.open, () => openDriver(app, p), { 'aria-haspopup': 'dialog' }),
        dry && !open && link(t.ifRain(app.name(dry.id)), () => app.openSwap(s.id))),
      todo && !s.alts.length && h('p', { class: 'dim' }, t.noAlts),
      open && alts(app, s)));
}

export const says = (app, s) => [...told(app, s).map((x) => h('p', null, x)), ...remarks(app, s).map((x) => h('p', { class: 'care' }, x))];

// 다른 곳으로 바꾸기 ------------------------------------------------------------

export const MARK = ['A', 'B', 'C', 'D', 'E']; // 지도의 표시와 짝을 이룬다

function alts(app, s) {
  const { t, lang, cond } = app, name = app.name(s.id);
  return h('section', { class: 'alts', 'aria-label': t.altsOf(name) }, h('h4', { tabindex: -1 }, t.altsOf(name)), h('p', { class: 'dim' }, t.altsNote),
    h('ul', null, s.alts.map((a, i) => {
      const p = app.boot.byId[a.id], d = a.cost - s.cost, photo = app.photo(a.id);
      const note = p.menu ? null : (isWet(s) && p.rain_note) || (cond.children && p.kids_note) || (cond.easy_walk && p.walking_note) || p.tip;
      return h('li', { onmouseenter: () => app.map.point(a.id), onmouseleave: () => app.map.point(null) },
        h('div', null, h('h5', null, h('span', { class: 'let' }, MARK[i]), ' ', app.name(a.id), ' ', h('small', null, p.menu ? p.menu[lang] : t.category[p.category])),
          h('p', null, t.list([t.range(hhmm(a.start), hhmm(a.end)), t.fromHere(a.from_here)])), h('p', { class: 'diff' }, t.costDiff(d, t.cash(Math.abs(d)))), note && h('p', { class: 'dim' }, bare(app, note[lang], a.id))),
        photo && h('figure', null, h('button', { type: 'button', class: 'crop', 'aria-label': `${app.name(a.id)}${t.comma}${t.more}`, onclick: () => app.pick(a.id) }, pic(app, a.id, { eager: true, plain: true, lost: (x) => x.closest('figure').remove() })), h('figcaption', null, credit(app, a.id))),
        h('p', { class: 'acts' }, btn(t.choose, () => app.send({ action: { op: 'swap', id: s.id, to: a.id } }), { class: 'btn main', 'aria-label': `${app.name(a.id)}${t.comma}${t.choose}` }), btn(t.more, () => app.pick(a.id), { 'aria-label': `${app.name(a.id)}${t.comma}${t.more}`, 'aria-haspopup': 'dialog' })));
    })),
    h('p', { class: 'dim' }, s.kind === 'meal' ? t.elseMeal : t.elsePlace), btn(t.keepIt, () => app.openSwap(null)));
}

// 비용과 날씨 ----------------------------------------------------------------

function cost(app) {
  const { t, plan, cond } = app, { totals: x } = plan;
  return h('section', { class: 'cost', id: 'cost' }, h('h2', { tabindex: -1 }, t.tab.cost, h('b', null, t.cash(x.cost))),
    plan.over ? h('p', { class: 'warn' }, icon('alert', 20), h('span', null, t.budgetOver(t.cash(plan.over)))) : cond.budget != null ? h('p', { class: 'fits' }, cond.budget > x.cost ? t.budgetLeft(t.cash(cond.budget - x.cost)) : t.budgetFit) : '',
    h('dl', null, plan.stops.map((s) => h('div', null, h('dt', null, app.name(s.id)), h('dd', null, app.boot.byId[s.id].menu ? t.cash(s.cost) : t.won(s.cost))))),
    h('p', { class: 'dim' }, `${t.costOf(t.party(cond.adults, cond.children))}${t.gap}${t.moves(t.span(x.travel), x.km)}`),
    h('p', { class: 'acts' }, btn(cond.budget == null ? t.setBudget : t.changeBudget, (e) => app.openCondition(e.currentTarget, 'budget'), { 'aria-haspopup': 'dialog' }), btn(t.checks, () => openChecks(app), { 'aria-haspopup': 'dialog' })));
}

/** 다니는 동안의 시간별 날씨. */
function weather(app) {
  const { t, plan, cond: { sky: w } } = app, a = Math.floor(plan.start.t / 60), b = Math.min(23, Math.ceil(plan.deadline / 60)), said = w.from === 'said';
  return h('section', { class: 'weather', id: 'weather' }, h('h2', { tabindex: -1 }, t.sky.title),
    w.from === 'none' ? h('p', null, t.sky.none) : h('ol', { class: 'hours', tabindex: 0, 'aria-label': t.sky.title }, Array.from({ length: b - a + 1 }, (_, i) => a + i).map((x) => h('li', { class: isRain(w.rain[x]) ? 'wet' : null }, h('span', null, t.hour(x)), h('b', null, t.temp(Math.round(w.temp[x]))), h('span', null, sky(t, w.rain[x], 0, said) || t.sky.dry), h('span', null, said ? sky(t, 0, w.wind[x], said) : t.wind(Math.round(w.wind[x])))))),
    said && h('p', { class: 'dim' }, t.sky.said),
    h('p', { class: 'acts' }, btn(t.sky.change, (e) => app.openCondition(e.currentTarget, 'weather'), { 'aria-haspopup': 'dialog' })));
}

// 넣지 못한 곳 ----------------------------------------------------------------

/** 까닭에 따라 '넣기'나 '그래도 넣기'를 권한다. 문을 닫는 곳처럼 넣어도 소용없는 곳에는 단추를 두지 않는다. */
const ADDABLE = { user: 'addAgain', no_room: 'add', less_fit: 'add', clash: 'add', rain: 'addAnyway', indoor_only: 'addAnyway', partly: 'addAnyway', steps: 'addAnyway', avoid: 'addAnyway', kids: 'addAnyway' };

const outside = ({ plan }) => { const now = (plan.opened ?? []).filter((id) => !plan.stops.some((s) => s.id === id)); return [...now.map((id) => ({ id, code: 'open' })), ...plan.excluded.filter((x) => !now.includes(x.id))]; };

function missedTitle(app, short) {
  const { t } = app, list = outside(app), now = list.filter((x) => x.code === 'open').length, kind = now ? 'opened' : list.every((x) => x.code === 'rain') ? 'rain' : 'other';
  return (short ? t.missed.tab : t.missed)[kind](now || list.length);
}

function missed(app) {
  const { t, cond } = app, list = outside(app), code = Object.fromEntries(list.map((x) => [x.id, x.code]));
  if (!list.length) return '';
  const open = list.filter((x) => x.code === 'open'), rest = list.filter((x) => x.code !== 'open');
  const show = (xs) => tiles(app, xs.map((x) => x.id), (id) => {
    const say = code[id] === 'open' ? 'add' : ADDABLE[code[id]];
    return [h('b', null, app.name(id)), h('span', null, code[id] === 'open' ? t.openNow : t.whyNot[code[id]]), say && btn(t[say], () => app.send({ action: { op: 'add', id } }), { 'aria-label': `${app.name(id)}${t.comma}${t[say]}` }), app.photo(id) && credit(app, id)];
  }, app.pick);
  return h('section', { class: 'missed', id: 'missed' }, h('h2', { tabindex: -1 }, missedTitle(app)),
    rainy(cond) && list.some((x) => x.code === 'rain') && h('p', { class: 'acts' }, btn(t.rainStopped, () => app.send({ patch: { weather: 'clear' } }))),
    show(open.length ? open : rest), open.length && rest.length ? [h('h2', null, t.missed.other(rest.length)), show(rest)] : '');
}
