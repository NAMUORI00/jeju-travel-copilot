/** 일정표. 떠나서 마칠 때까지 들르는 곳을 위에서 아래로 적고, 곳마다 바꾸기와 빼기 단추를 둔다. */
import { wxText } from './board.js';
import { icon, wallRow } from './icons.js';
import { openDriver } from './sheet.js';
import { h, hhmm, jejuNow, popover, redraw } from './util.js';

export function drawTimetable(root, app) {
  const { t, plan } = app;
  root.hidden = !plan;
  if (!plan) { root.replaceChildren(); return; }
  redraw(root, h('div', { class: 't-head' }, h('h2', null, t.times.title(plan.day)), h('p', { class: 't-acts' }, retime(app), app.canUndo && undo(app))), news(app), h('ol', { class: 'stops' }, rows(app)), totals(app));
}

export const undo = (app) => h('button', { type: 'button', class: 'undo', disabled: app.busy, onclick: () => app.send({ action: { op: 'undo' } }) }, icon('undo', 20), app.t.undo);

/** 여행하는 날 길을 나선 뒤에, 남은 일정을 지금 시각에 맞춰 다시 짜는 단추. */
function retime(app) {
  const { t, plan, cond } = app, now = jejuNow();
  if (plan.day !== now.day || now.t <= Math.max(plan.start.t, cond.now) + 5 || now.t >= plan.deadline) return '';
  return h('button', { type: 'button', disabled: app.busy, onclick: () => app.send({ patch: { now: now.t } }) }, t.retime(hhmm(now.t)));
}

/** 앞 일정에서 무엇이 달라졌는지 시간표 위에 알린다. */
function news(app) {
  const { t, plan, was } = app, d = plan.diff, x = t.news;
  if (!d || !(d.added.length || d.moved.length || d.removed.length)) return '';
  const swaps = d.added.filter((id) => d.by_id[id].instead_of).map((id) => [d.by_id[id].instead_of, id]);
  const added = d.added.filter((id) => !d.by_id[id].instead_of), gone = d.removed.filter((id) => !swaps.some(([a]) => a === id));
  const names = (ids) => t.list(ids.map(app.name)), cost = was ? plan.totals.cost - was.cost : 0;
  const what = [...swaps.map(([a, b]) => x.swap(app.name(a), app.name(b))), added.length && x.add(names(added)), gone.length && x.remove(names(gone)), d.moved.length && x.moved(d.moved.length)].filter(Boolean);
  const then = [cost && x.cost(t.cash(Math.abs(cost)), cost > 0, t.cash(plan.totals.cost)), was && was.finish !== plan.finish.t && x.arrive(hhmm(plan.finish.t), plan.finish.id && app.name(plan.finish.id))].filter(Boolean);
  return h('p', { class: 'news' }, h('b', null, what.join(t.gap)), then.length ? [t.gap, then.join(t.gap)] : '');
}

// 한 줄씩 ------------------------------------------------------------------

/** 한국어를 모르는 사람이 길에서 간판과 견줄 수 있게 한국어 이름을 함께 적는다. */
const korean = (app, id) => app.lang !== 'ko' && h('span', { class: 'kr', lang: 'ko' }, app.boot.byId[id].name?.ko ?? app.boot.byId[id].ko);

const edge = (time, ...text) => h('li', { class: 'end' }, h('time', null, hhmm(time)), h('i', { class: 'term' }), h('p', null, text));

function drive(app, leg, cls, text) {
  const { t } = app;
  const more = leg.wait >= 10 && t.spare(t.span(leg.wait));
  if (!leg.min && !more) return '';
  return h('li', { class: `leg ${cls}` }, h('i', { class: 'bar' }), h('p', null, icon('car', 24), h('span', null, leg.min ? [h('b', null, text ? `${text}${t.comma}` : '', t.driveMin(leg.min)), `${t.comma}${leg.km}km`, more && t.comma] : '', more)));
}

function rows(app) {
  const { t, plan } = app, { start, stops, finish, deadline } = plan;
  const out = [edge(start.t, h('strong', null, t.leave(app.name(start.id))), ' ', korean(app, start.id), start.since != null && h('span', { class: 'note' }, t.times.later(hhmm(start.since))))];
  stops.forEach((s, i) => out.push(drive(app, s.leg, s.status === 'todo' ? '' : 'past'), stopRow(app, s, i + 1)));
  let at = stops.at(-1)?.end ?? start.t;
  if (finish.id) {
    out.push(drive(app, finish, 'back', finish.id === start.id ? t.times.back : t.times.onward), edge(finish.t, h('strong', null, t.arrive(app.name(finish.id))), ' ', korean(app, finish.id)));
    at = finish.t;
  }
  const slack = deadline - at;
  if (slack > 0) out.push(h('li', { class: 'room' }, h('i', { class: 'bar' }), h('p', null, t.spare(t.span(slack)))));
  out.push(h('li', { class: 'limit' }, wallRow(), h('time', null, hhmm(deadline)), h('p', null, h('strong', null, t.limitName), slack < 0 ? h('b', { class: 'bad' }, t.times.late(t.span(-slack))) : '', h('span', null, t.times.sunset(hhmm(plan.sunset))))));
  return out;
}

function stopRow(app, s, n) {
  const { t, lang } = app, p = app.boot.byId[s.id], meal = s.kind === 'meal', todo = s.status === 'todo';
  const mark = s.change && changeText(app, s), name = app.name(s.id);
  const warn = !meal && [t.booking[p.reservation], p.caution?.[lang]].filter(Boolean);
  const el = h('li', { class: `stop ${s.status}`, 'data-id': s.id },
    h('div', { class: 'when' }, h('time', null, hhmm(s.start)), h('span', null, t.to(hhmm(s.end))), h('span', null, t.span(s.end - s.start)), h('span', { class: 'wx' }, wxText(app, s.weather))),
    h('i', { class: 'bar' }), h('i', { class: 'no' }, n),
    h('figure', null, shot(app, s.id)),
    h('div', { class: 'what' },
      h('h3', null, name, ' ', meal && korean(app, s.id)),
      (mark || !todo) && h('p', { class: 'tags' }, !todo && h('span', { class: 'tag on' }, t.status[s.status]), mark && h('span', { class: 'tag new' }, mark)),
      h('p', null, meal ? t.list([t.mealOf[s.meal], p.menu[lang]]) : t.list([t.category[p.category], t.setting[p.setting]])),
      h('p', { class: 'price' }, price(app, s, p)),
      h('p', { class: 'hours' }, icon('check', 20), h('span', null, openText(app, p))),
      s.why.length ? h('p', { class: 'why' }, h('b', null, t.whyLabel), ' ', t.whyText(s.why)) : '',
      warn && warn.length ? h('p', { class: 'warn' }, icon('alert', 20), h('span', null, t.sentences(warn))) : ''),
    h('p', { class: 'acts' },
      todo && h('button', { type: 'button', disabled: app.busy, 'aria-haspopup': 'dialog', 'aria-label': t.swapOf(name), onclick: (e) => openAlts(e.currentTarget, app, s) }, t.swap),
      todo && h('button', { type: 'button', disabled: app.busy, 'aria-label': t.did.remove(name), onclick: () => app.send({ action: { op: 'remove', id: s.id } }) }, t.remove),
      h('button', { type: 'button', 'aria-label': `${name}, ${t.more}`, onclick: () => app.pick(s.id) }, t.more)),
    lang !== 'ko' && plate(app, p));
  el.addEventListener('pointerenter', () => app.point(s.id));
  el.addEventListener('pointerleave', () => app.point(null));
  return el;
}

/** 외국인에게 보이는 한국어 이름표. 기사에게 보여 주거나 간판과 견줄 수 있다. */
const plate = (app, p) => h('div', { class: 'plate' }, h('p', { lang: 'ko' }, h('strong', null, p.name?.ko ?? p.ko), h('span', null, p.address_ko)), h('button', { type: 'button', onclick: () => openDriver(app, p) }, app.t.driver.open));

/** 모두가 낼 돈. 여럿이면 어른과 아이 한 사람의 값도 함께 적는다. */
function price(app, s, p) {
  const { t, cond: { adults: a, children: c } } = app, one = p.menu ? p : p.fee, label = p.menu ? t.fee.meal : t.fee.ticket;
  if (one.adult == null) return t.fee.unknown;
  if (!s.cost) return t.fee.free;
  const exact = one.adult * a + (one.child ?? (p.menu ? one.adult : 0)) * c === s.cost;
  return t.fee.line(label, t.cash(s.cost), a + c, p.menu ? [[t.perPerson, t.won(one.adult)]] : exact && a + c > 1 ? [a && [t.field.adults, t.won(one.adult)], c && [t.field.children, t.won(one.child ?? 0)]].filter(Boolean) : []);
}

function openText(app, p) {
  const { t } = app;
  if (p.menu) return t.openHours(...(p.hours_on?.[new Date(`${app.plan.day}T00:00`).getDay() || 7] ?? [p.open, p.close]), p.last_order, true);
  const x = seasonOf(p, app.plan.day);
  if (!x) return t.shut;
  if (x.open === '00:00' && x.close === '24:00') return p.daylight_only ? t.daylight : t.always;
  return t.openHours(x.open, x.close, x.last_entry !== x.close && x.last_entry);
}

/** 그날의 운영시간. 기간은 '03-01'처럼 해마다 되풀이되거나 '2026-12-24'처럼 그해만의 날짜다. */
export const seasonOf = (p, iso) => p.hours.find((x) => { const d = iso.slice(-x.from.length); return x.from <= x.to ? x.from <= d && d <= x.to : d >= x.from || d <= x.to; });

function changeText(app, s) {
  const { t } = app, c = s.change;
  if (c.kind === 'new') return t.isNew;
  if (c.kind !== 'moved') return '';
  const [a, b] = c.from, more = s.end - s.start - (b - a);
  return a !== s.start ? t.moved(hhmm(a)) : more > 0 ? t.longer(t.span(more)) : t.shorter(t.span(-more));
}

/** 사진 칸. 사진이 없거나 받지 못하면 어떤 곳인지 글로 채운다. */
export function shot(app, id, large = false) {
  const { t } = app, p = app.photo(id), item = app.boot.byId[id];
  const word = item.menu ? item.menu[app.lang] : t.category[item.category];
  const box = h('div', { class: 'shot' }, h('span', null, word));
  if (!p) return box;
  const by = app.credit(p);
  const credit = h('figcaption', null, item.menu && [t.menuPhoto, t.comma], h('a', { href: p.page, target: '_blank', rel: 'noreferrer' }, large ? t.photoBy(...by) : t.photoOf(by[0])));
  const img = h('img', { src: large ? p.large : p.small, alt: item.menu ? `${word}, ${t.menuPhoto}` : app.name(id), title: t.photoBy(...by), class: p.whole ? 'whole' : '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' });
  img.addEventListener('error', () => { img.remove(); credit.remove(); });
  box.append(img);
  return [box, credit];
}

function openAlts(anchor, app, s) {
  const { t, cond } = app;
  const list = s.alts.map((a) => {
    const p = app.boot.byId[a.id], photo = app.photo(a.id);
    return h('li', null, photo ? h('img', { src: photo.small, alt: '', loading: 'lazy', referrerpolicy: 'no-referrer' }) : h('i'),
      h('p', null, h('b', null, app.name(a.id)), h('span', null, p.menu ? t.list([t.meal1, p.menu[app.lang]]) : t.list([t.category[p.category], t.setting[p.setting]])),
        h('span', null, t.list([t.range(hhmm(a.start), hhmm(a.end)), t.fromHere(a.from_here)])), h('span', null, t.costDiff(a.cost - s.cost, t.cash(Math.abs(a.cost - s.cost)), cond.adults + cond.children))),
      h('button', { type: 'button', 'aria-label': t.did.swap(app.name(s.id), app.name(a.id)), onclick: () => { close(); app.send({ action: { op: 'swap', id: s.id, to: a.id } }); } }, t.choose));
  });
  const close = popover(anchor, t.altsOf(app.name(s.id)), t.close, h('p', { class: 'note' }, list.length ? t.altsNote : t.noAlts), h('ul', { class: 'alts' }, list), h('button', { type: 'button', class: 'stay', onclick: () => close() }, t.keepIt));
}

function totals(app) {
  const { t, plan, cond } = app, x = plan.totals;
  const cells = [['travel', `${t.span(x.travel)}${t.comma}${x.km}km`], ['visit', t.span(x.visit)], ['tickets', t.won(x.tickets)], ['meals', x.meals ? t.cash(x.meals) : t.none], ['cost', t.cash(x.cost)]];
  return h('div', { class: 'sums' }, h('dl', null, cells.map(([k, v]) => h('div', { class: k }, h('dt', null, k === 'cost' ? t.totalOf(t.party(cond.adults, cond.children)) : t.totals[k]), h('dd', null, v)))),
    cond.budget != null && x.cost <= cond.budget ? h('p', null, t.budgetLeft(t.cash(cond.budget - x.cost))) : '',
    plan.over ? h('p', { class: 'warn' }, icon('alert', 20), h('span', null, t.budgetOver(t.cash(plan.over)))) : '',
    h('p', { class: 'note' }, t.costNote));
}
