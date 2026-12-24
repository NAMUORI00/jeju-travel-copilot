/** 오른쪽에서 펴지는 큰 창: 관광지 목록과 한 곳의 자료, 답이 나온 과정. 그리고 기사에게 보여 주는 화면. */
import { valueText } from './conditions.js';
import { icon } from './icons.js';
import { seasonOf, shot } from './timetable.js';
import { dialog, h, hhmm } from './util.js';

let box = null, filter = 'all', listTop = 0;

/** 창에 새 내용을 편다. 이미 열려 있으면 그 자리에서 바꾼다. */
function open(app, title, body, back) {
  if (!box?.isConnected) {
    box = dialog('sheet', title, null);
    box.addEventListener('close', () => { box = null; app.closed(); });
  }
  box.setAttribute('aria-label', title);
  box.replaceChildren(h('div', { class: 'p-head' }, back ? h('button', { type: 'button', class: 'x', onclick: back }, icon('left', 20), app.t.back) : '', h('h2', null, title), h('button', { type: 'button', class: 'x', onclick: () => box.close() }, icon('close', 20), app.t.close)), h('div', { class: 's-body' }, body));
  return box;
}
export const closeSheet = () => box?.close();
export const sheetOpen = () => Boolean(box);

const pairs = (rows) => h('dl', { class: 'facts' }, rows.filter(([, v]) => v).map(([k, v, note]) => [h('dt', null, k), h('dd', null, v, note && h('small', null, note))]));
const button = (label, on, attrs) => h('button', { type: 'button', onclick: on, ...attrs }, label);
const link = (href, label) => h('a', { href, target: '_blank', rel: 'noreferrer' }, label);

// 관광지 목록 ----------------------------------------------------------------

export function openPlaces(app) {
  const { t, boot } = app;
  const rows = boot.places.filter((p) => filter === 'all' || p.region === filter);
  const look = (v) => () => { filter = v; listTop = 0; openPlaces(app); };
  const list = h('ul', { class: 'places' }, rows.map((p) => {
    const photo = app.photo(p.id);
    return h('li', null, h('button', { type: 'button', class: 'line', 'data-id': p.id, onclick: () => { listTop = box.querySelector('.s-body').scrollTop; app.pick(p.id, true); } },
      photo ? h('img', { src: photo.small, alt: '', loading: 'lazy', referrerpolicy: 'no-referrer' }) : h('i'),
      h('span', null, h('b', null, app.name(p.id)), h('span', null, t.list([t.category[p.category], t.setting[p.setting], p.area[app.lang]])), h('span', null, p.fee.adult == null ? t.fee.unknown : p.fee.adult ? t.adultFee(t.won(p.fee.adult)) : t.fee.free)), icon('right', 20)));
  }));
  open(app, t.placeCount(boot.places.length), [
    h('div', { class: 'many filters' }, ['all', ...Object.keys(t.region)].map((r) => h('button', { type: 'button', 'aria-pressed': String(r === filter), onclick: look(r) }, r === 'all' ? t.all : t.region[r]))), list]);
  box.querySelector('.s-body').scrollTop = listTop;
}

// 한 곳의 자료 ---------------------------------------------------------------

function hoursText(app, p) {
  const { t } = app, x = seasonOf(p, app.plan?.day ?? app.cond.day);
  if (!x) return [t.shut];
  const allDay = x.open === '00:00' && x.close === '24:00';
  const parts = [allDay ? !p.daylight_only && t.always : t.range(x.open, x.close), x.last_entry && x.last_entry !== x.close && t.lastEntry(x.last_entry), p.daylight_only && t.daylight].filter(Boolean);
  return [t.list(parts), p.hours.length > 1 && t.season(...[x.from, x.to].map((d) => d.split('-').slice(-2).map(Number)))];
}

/** 쉬는 날. 요일은 자료에서 월요일이 1이다. */
function closedText(app, p) {
  const { t } = app, week = (d) => t.weekdays[d - 1], md = (iso) => t.monthDay(...iso.slice(-5).split('-').map(Number));
  const rows = [
    p.closed_weekdays?.length && t.everyWeek(p.closed_weekdays.map(week)), ...(p.closed_monthly ?? []).map((m) => t.everyMonth(m.nth, week(m.weekday))),
    ...(p.closed_dates ?? []).map((d) => t.feast[d] ?? md(d)), ...(p.closed_ranges ?? []).filter(([, b]) => b >= app.cond.today).map(([a, b]) => t.between(md(a), md(b))),
  ].filter(Boolean);
  return rows.length ? [t.list(rows), t.ifHoliday[p.holiday_rule]] : [t.noClosing];
}

export function openPlace(app, id, fromList) {
  const { t, lang } = app, p = app.boot.byId[id];
  const stop = app.plan?.stops.find((s) => s.id === id), day = app.plan?.day ?? app.cond.day;
  const doing = (action) => () => { box.close(); app.send({ action }); };
  const acts = stop
    ? [h('b', null, t.inPlan(hhmm(stop.start))), stop.status === 'todo' && button(t.remove, doing({ op: 'remove', id }), { disabled: app.busy })]
    : app.plan && p.status !== 'closed' && button(t.addTo, doing({ op: 'add', id }), { disabled: app.busy, class: 'main' });
  const top = [
    h('figure', null, shot(app, id, true)),
    h('h3', null, app.name(id)), lang !== 'ko' && h('p', { class: 'kr', lang: 'ko' }, p.name?.ko ?? p.ko),
  ];
  let body;
  if (p.menu) {
    body = [
      ...top, h('p', { class: 'note' }, t.list([t.meal1, p.menu[lang], t.region[p.region]])), h('p', { class: 'acts' }, acts, button(t.driver.open, () => openDriver(app, p))),
      pairs([
        [t.info.menu, p.menu[lang], [t.each(t.won(p.adult)), p.min_people > 1 && t.minPeople(p.min_people)].filter(Boolean).join(t.comma)],
        [t.info.hours, t.range(p.open, p.close), Object.entries(p.hours_on ?? {}).map(([d, [a, b]]) => `${t.everyWeek([t.weekdays[d - 1]])} ${t.range(a, b)}`).join(t.comma)], [t.info.lastOrder, p.last_order], [t.info.break, p.break && t.range(...p.break)],
        [t.info.closed, ...(p.closed_weekdays.length ? closedText(app, p) : [t.askShop]), p.ask_weekdays && t.askDays(t.list(p.ask_weekdays.map((d) => t.weekdays[d - 1])))],
        [t.info.address, p.address_ko], [t.info.phone, p.phone && link(`tel:${p.phone}`, p.phone)], [t.info.kids, t.kids[p.kids_fit]],
      ]),
      h('p', { class: 'note' }, t.shopNote),
      h('p', { class: 'links' }, p.website && link(p.website, t.site), link(p.source, t.origin), h('span', null, t.checked(p.checked))),
    ];
  } else {
    const fee = p.fee.adult == null ? t.fee.unknown : p.fee.adult || p.fee.child ? t.adultChild(t.won(p.fee.adult), t.won(p.fee.child ?? 0)) : t.won(0);
    const now = (p.notices ?? []).filter((n) => (!n.from || n.from <= day) && (!n.to || day <= n.to)).map((n) => n[lang]);
    const warn = [p.status !== 'open' && t.shut, t.booking[p.reservation], p.caution?.[lang], ...now].filter(Boolean);
    body = [
      ...top, h('p', { class: 'note' }, t.list([t.category[p.category], t.setting[p.setting], p.area[lang]])), h('p', null, p.summary[lang]),
      warn.length ? h('p', { class: 'warn' }, icon('alert', 20), h('span', null, t.sentences(warn))) : '',
      h('p', { class: 'acts' }, acts, button(t.driver.open, () => openDriver(app, p))),
      pairs([
        [t.info.hours, ...hoursText(app, p)], [t.info.closed, p.closed_note[lang]], [t.fee.ticket, fee, p.fee.note?.[lang]], [t.info.stay, t.range(t.span(p.minutes[0]), t.span(p.minutes[2]))],
        [t.info.address, p.address_ko], [t.info.phone, p.phone && link(`tel:${p.phone}`, p.phone)],
        [t.info.kids, t.kids[p.kids_fit], [p.kids_note[lang], p.kids_care?.[lang]].filter(Boolean).join(' ')], [t.info.stroller, t.stroller[p.stroller]], [t.info.walking, t.walking[p.walking], p.walking_note[lang]], [t.info.rain, t.rainFit[p.rain], p.rain_note[lang]], [t.info.notice, p.status_note?.[lang]],
      ]),
      h('p', { class: 'tip' }, h('b', null, t.tip), ' ', p.tip[lang]),
      h('p', { class: 'links' }, p.website && link(p.website, t.site), link(p.source, t.origin), h('span', null, t.checked(p.checked))),
    ];
  }
  open(app, t.placeInfo, body, fromList && (() => { app.pick(null); openPlaces(app); }));
}

/** 말이 통하지 않아도 갈 수 있게, 한국어 이름과 주소를 크게 보여 주는 화면. */
export function openDriver(app, p) {
  const { t } = app;
  const copy = async (e) => { const b = e.currentTarget; try { await navigator.clipboard.writeText(p.address_ko); b.textContent = t.driver.copied; } catch { b.textContent = p.address_ko; } };
  const card = dialog('driver', (p.name?.ko ?? p.ko), null,
    h('div', { lang: 'ko' }, h('p', null, '이곳으로 가 주세요.'), h('h2', null, (p.name?.ko ?? p.ko)), h('p', { class: 'addr' }, p.address_ko), p.phone && h('p', { class: 'tel' }, `전화 ${p.phone}`)),
    h('footer', null, app.lang !== 'ko' && h('p', null, t.driver.says(app.name(p.id))), h('p', { class: 'help' }, t.help), h('p', { class: 'acts' }, button(t.driver.copy, copy), button(t.close, () => card.close(), { class: 'main' }))));
}
