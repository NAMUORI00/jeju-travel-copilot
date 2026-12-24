/** 화면을 덮는 창: 한 곳의 자료, 관광지 목록, 다시 맞춰 본 결과. 그리고 기사에게 보여 주는 화면. */
import { gallery } from './first.js';
import { icon } from './icons.js';
import { credit, pic, shape } from './photo.js';
import { $, dialog, h, hhmm } from './util.js';
import { checkRows, polite, seasonOf } from './words.js';

let box = null;

/** 창에 새 내용을 편다. 이미 열려 있으면 그 자리에서 바꾼다. */
function open(app, title, body) {
  if (!box?.isConnected) {
    box = dialog('sheet', title, null);
    box.addEventListener('close', () => { box = null; app.closed(); });
  }
  box.setAttribute('aria-label', title);
  box.replaceChildren(h('div', { class: 'p-head' }, h('h2', null, title), h('button', { type: 'button', class: 'x', onclick: () => box.close() }, icon('close', 20), app.t.close)), h('div', { class: 's-body' }, body));
  return box;
}
export const closeSheet = () => box?.close();

const pairs = (rows) => h('dl', { class: 'facts' }, rows.filter(([, v]) => v).map(([k, v, note]) => [h('dt', null, k), h('dd', null, v, note && h('small', null, note))]));
const button = (label, on, attrs) => h('button', { type: 'button', onclick: on, ...attrs }, label);
const link = (href, label) => h('a', { href, target: '_blank', rel: 'noreferrer' }, label);

/** 일정을 보다가 다른 곳을 둘러볼 때 화면 가득 펴는 사진 목록. */
export function openPlaces(app) { dialog('full', app.t.placeCount(app.boot.places.length), app.t.close, h('section', { class: 'all' }, gallery(app))); }

export function openChecks(app) { dialog('small', app.t.checks, app.t.close, h('p', null, app.t.checkNote), checkRows(app)); }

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

export function openPlace(app, id) {
  const { t, lang } = app, p = app.boot.byId[id];
  const stop = app.plan?.stops.find((s) => s.id === id), day = app.plan?.day ?? app.cond.day;
  const doing = (action) => () => { box.close(); $('dialog.full')?.close(); app.send({ action }); };
  const acts = stop
    ? [h('b', null, t.inPlan(hhmm(stop.start))), stop.status === 'todo' && stop.alts.length > 0 && button(p.menu ? t.swapMeal : t.swap, () => { box.close(); $('dialog.full')?.close(); app.openSwap(id); }, { class: 'btn' }), stop.status === 'todo' && button(t.remove, doing({ op: 'remove', id }), { class: 'btn' })]
    : app.plan && p.status !== 'closed' && button(t.addTo, doing({ op: 'add', id }), { class: 'btn main' });
  const top = [
    app.photo(id) && h('figure', { style: `--ar:${shape(app, id).toFixed(3)}` }, pic(app, id, { eager: true }), h('figcaption', null, credit(app, id), t.comma, app.credit(app.photo(id))[1])),
    h('h3', null, app.name(id)), lang !== 'ko' && h('p', { class: 'kr', lang: 'ko' }, p.name?.ko ?? p.ko),
  ];
  let body;
  if (p.menu) {
    body = [
      ...top, h('p', { class: 'note' }, t.list([t.meal1, p.menu[lang], t.region[p.region]])), h('p', { class: 'acts' }, acts, button(t.driver.open, () => openDriver(app, p), { class: 'btn' })),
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
      ...top, h('p', { class: 'note' }, t.list([t.category[p.category], t.setting[p.setting], p.area[lang]])), h('p', { class: 'say' }, lang === 'ko' ? polite(p.summary.ko) : p.summary[lang]),
      warn.length ? h('p', { class: 'warn' }, icon('alert', 20), h('span', null, t.sentences(warn))) : '',
      h('p', { class: 'acts' }, acts, button(t.driver.open, () => openDriver(app, p), { class: 'btn' })),
      pairs([
        [t.info.hours, ...hoursText(app, p)], [t.info.closed, p.closed_note[lang]], [t.fee.ticket, fee, p.fee.note?.[lang]], [t.info.stay, t.range(t.span(p.minutes[0]), t.span(p.minutes[2]))],
        [t.info.address, p.address_ko], [t.info.phone, p.phone && link(`tel:${p.phone}`, p.phone)],
        [t.info.kids, t.kids[p.kids_fit], [p.kids_note[lang], p.kids_care?.[lang]].filter(Boolean).join(' ')], [t.info.stroller, t.stroller[p.stroller]], [t.info.walking, t.walking[p.walking], p.walking_note[lang]], [t.info.rain, t.rainFit[p.rain], p.rain_note[lang]], [t.info.notice, p.status_note?.[lang]],
      ]),
      h('p', { class: 'tip' }, h('b', null, t.tip), ' ', p.tip[lang]),
      h('p', { class: 'links' }, p.website && link(p.website, t.site), link(p.source, t.origin), h('span', null, t.checked(p.checked))),
    ];
  }
  open(app, t.placeInfo, body);
}

/** 말이 통하지 않아도 갈 수 있게, 한국어 이름과 주소를 크게 보여 주는 화면. */
export function openDriver(app, p) {
  const { t } = app;
  const copy = async (e) => { const b = e.currentTarget; try { await navigator.clipboard.writeText(p.address_ko); b.textContent = t.driver.copied; } catch { b.textContent = p.address_ko; } };
  const card = dialog('driver', (p.name?.ko ?? p.ko), null,
    h('div', { lang: 'ko' }, h('p', null, '이곳으로 가 주세요.'), h('h2', null, (p.name?.ko ?? p.ko)), h('p', { class: 'addr' }, p.address_ko), p.phone && h('p', { class: 'tel' }, `전화 ${p.phone}`)),
    h('footer', null, app.lang !== 'ko' && h('p', null, t.driver.says(app.name(p.id))), h('p', { class: 'help' }, t.help), h('p', { class: 'acts' }, button(t.driver.copy, copy, { class: 'btn' }), button(t.close, () => card.close(), { class: 'btn main' }))));
}

/** 사진과 지도, 글꼴을 누가 만들었고 어떤 조건으로 쓰는지. */
export function openCredits(app) {
  const { t, boot } = app;
  dialog('small', t.credits, t.close, h('div', { class: 'credits' }, h('p', null, t.mapCredit, ' ', link('https://www.openstreetmap.org/copyright', boot.map.attribution), ', ODbL'), h('p', null, t.weatherCredit, ' ', link('https://open-meteo.com/', 'Open-Meteo'), ', CC BY 4.0'), h('p', null, t.fontCredit), h('p', null, t.photoNote),
    h('ul', null, Object.entries(boot.photos).map(([id, p]) => { const [by, terms] = app.credit(p); return h('li', null, app.name(id), ' ', link(p.page, by), ', ', p.license_url ? link(p.license_url, terms) : terms); }))));
}
