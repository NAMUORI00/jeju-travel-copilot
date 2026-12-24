/** 일정과 자료를 여행자가 읽는 말로 바꾼다. */
import { h, hhmm } from './util.js';

const RAIN = 0.5, WIND = 14; // 서버가 야외를 막는 기준과 같다
export const isRain = (mm) => (mm ?? 0) >= RAIN;
export const isWet = (stop) => isRain(stop.weather?.rain);
export const rainy = (cond) => cond.sky.id.startsWith('rain');

/** 비나 강풍. 여행자가 말한 날씨에는 숫자를 붙이지 않는다. */
export const sky = (t, rain, wind, said) => (rain >= RAIN ? (said ? t.wx.rain : t.rain(Math.round(rain * 10) / 10)) : wind >= WIND ? (said ? t.wx.wind : t.wind(Math.round(wind))) : '');
export const wxText = ({ t, cond }, { rain, wind, temp }) => t.list([sky(t, rain, wind, cond.sky.from === 'said'), temp != null && t.temp(Math.round(temp))].filter(Boolean));

/** 시작부터 끝까지의 기온. '9~11도' */
export function temps({ t }, w, a, b) {
  const xs = w.temp?.slice(Math.floor(a / 60), Math.floor((b - 1) / 60) + 1).map(Math.round);
  if (!xs?.length) return '';
  const low = Math.min(...xs), high = Math.max(...xs);
  return t.temp(low === high ? low : t.range(low, high));
}

/** 모두가 낼 돈. 여럿이면 어른과 아이 한 사람의 값도 함께 적는다. */
export function price(app, s, p) {
  const { t, cond: { adults: a, children: c } } = app, one = p.menu ? p : p.fee, label = p.menu ? t.fee.meal : t.fee.ticket;
  if (one.adult == null) return t.fee.unknown;
  if (!s.cost) return t.fee.free;
  const exact = one.adult * a + (one.child ?? (p.menu ? one.adult : 0)) * c === s.cost;
  return t.fee.line(label, t.cash(s.cost), a + c, p.menu ? [[t.perPerson, t.won(one.adult)]] : exact && a + c > 1 ? [a && [t.field.adults, t.won(one.adult)], c && [t.field.children, t.won(one.child ?? 0)]].filter(Boolean) : []);
}

export function openText(app, p) {
  const { t } = app;
  if (p.menu) return t.openHours(...(p.hours_on?.[new Date(`${app.plan.day}T00:00`).getDay() || 7] ?? [p.open, p.close]), p.last_order, true);
  const x = seasonOf(p, app.plan.day);
  if (!x) return t.shut;
  if (x.open === '00:00' && x.close === '24:00') return p.daylight_only ? t.daylight : t.always;
  return t.openHours(x.open, x.close, x.last_entry !== x.close && x.last_entry);
}

/** 그날의 운영시간. 기간은 '03-01'처럼 해마다 되풀이되거나 '2026-12-24'처럼 그해만의 날짜다. */
export const seasonOf = (p, iso) => p.hours.find((x) => { const d = iso.slice(-x.from.length); return x.from <= x.to ? x.from <= d && d <= x.to : d >= x.from || d <= x.to; });

/** 자료의 설명은 '~다'로 끝난다. 화면의 말투에 맞춰 '~습니다'로 바꾼다. */
export function polite(text) {
  return text.replace(/(.)다\.$/, (all, c) => {
    const code = c.charCodeAt(0) - 0xac00, tail = code % 28;
    if (c === '는') return '습니다.';
    if (tail === 4) return `${String.fromCharCode(0xac00 + code + 13)}니다.`;
    return tail ? `${c}습니다.` : c === '이' ? '입니다.' : `${c}입니다.`;
  });
}

const nameIn = (n, lang) => n.name?.[lang] ?? n[lang];

/** 문장이 그곳의 이름으로 시작하면 그 이름. '제주로운청해원 성산일출봉점'을 '제주로운청해원'이라고만 부르기도 한다. */
function called(app, id, text, lang) {
  const name = nameIn(app.boot.byId[id], lang), short = name.split(' ')[0];
  return text.startsWith(name) ? name : lang === 'ko' && short.length > 3 && text.startsWith(short) ? short : '';
}

/** 문장이 어느 한 곳만 두고 한 말이면 그곳의 id. */
export function aboutOne(app, text, lang) {
  const hit = app.plan.stops.map((s) => [s.id, called(app, s.id, text, lang)]).filter(([, n]) => n).sort((a, b) => b[1].length - a[1].length)[0];
  const rest = hit && text.slice(hit[1].length);
  return hit && !/^[,、，와과]/.test(rest) && !app.plan.stops.some((s) => s.id !== hit[0] && rest.includes(nameIn(app.boot.byId[s.id], lang))) ? hit[0] : null;
}

/** 바로 위에 이름이 있으니 한국어 문장 앞의 이름은 뺀다. */
export function bare(app, text, id) {
  const name = app.lang === 'ko' && called(app, id, text, 'ko');
  if (!name) return text;
  const rest = text.slice(name.length);
  return /^[은는] /.test(rest) ? rest.slice(2) : text;
}

/** 그 장소를 두고 비서가 한 말. 없으면 이 여행에 맞는 자료의 한 줄을 고른다. */
export function told(app, stop) {
  const { t, lang } = app, p = app.boot.byId[stop.id], said = app.told[stop.id];
  const out = said?.lang === lang ? [...said.lines] : [];
  if (!out.length && !p.menu) {
    const w = stop.why ?? [], note = (w.includes('kids') && p.kids_note) || (w.includes('easy_walk') && p.walking_note);
    out.push(note ? note[lang] : lang === 'ko' ? polite(p.summary.ko) : p.summary[lang]);
  }
  if (!out.length && p.menu) out.push(t.eat(stop.meal, p.menu[lang], stop.why.includes('kids_food')));
  const care = p.caution?.[lang];
  if (care && !out.some((x) => x.includes(care) || care.includes(bare(app, x, stop.id)))) out.push(care);
  return out.map((x) => bare(app, x, stop.id));
}

/** 비가 오면 어떤지, 부탁해서 넣었지만 알아 둘 일이 무엇인지. */
export function remarks(app, stop) {
  const { t, plan } = app, p = app.boot.byId[stop.id], out = [], asked = plan.checks.flatMap((c) => c.note ?? []).filter((n) => n.id === stop.id).map((n) => t.asked[n.why]?.(app.name(stop.id))).filter(Boolean);
  out.push(...asked);
  if (!asked.length && !p.menu && isWet(stop) && !told(app, stop).some((x) => t.saysRain(x))) out.push(t.inRain[p.rain]);
  if (t.booking[p.reservation]) out.push(`${t.booking[p.reservation]}${app.lang === 'zh' ? '。' : '.'}`);
  return out;
}

function wrongText(app, code, b) {
  const kind = code === 'hours' ? (b.why.startsWith('closed') ? 'closed' : 'outside') : ['travel', 'finish', 'repeat'].includes(code) ? code : b.why;
  return app.t.wrong[kind](b.id ? app.name(b.id) : '', b);
}
/** 맞지 않는 것이 있으면 무엇이 문제인지. */
export const troubles = (app) => app.plan.checks.filter((c) => !c.ok).flatMap((c) => c.bad.map((b) => wrongText(app, c.code, b)));

/** 완성된 일정을 자료와 다시 맞춰 본 결과. */
export function checkRows(app) {
  const { t, plan } = app;
  return h('ul', { class: 'checks' }, plan.checks.map((c) => {
    const state = !c.ok ? 'bad' : c.note.length ? 'care' : 'ok';
    const text = c.ok ? [t.checked1[c.code](c.params, app.name), ...c.note.map((b) => t.asked[b.why]?.(app.name(b.id)))].filter(Boolean).join(t.gap) : t.list(c.bad.map((b) => wrongText(app, c.code, b)));
    return h('li', { class: state }, h('b', null, t.checkLine(t.check[c.code], t[state])), h('span', null, text));
  }));
}

/** 시각이 바뀐 곳에 붙이는 말. 처음 시각이 같으면 머무는 시간이 얼마나 달라졌는지 적는다. */
export function changeText(app, s) {
  const { t } = app, [a, b] = s.change.from, more = s.end - s.start - (b - a);
  return a !== s.start ? t.moved(hhmm(a)) : more > 0 ? t.longer(t.span(more)) : t.shorter(t.span(-more));
}
