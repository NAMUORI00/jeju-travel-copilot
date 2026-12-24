/** 늘 위에 있는 검색창과, 그 답을 보이는 자리. 답이 화면 밖에 있으면 아래에 한 줄로 알린다. */
import { icon } from './icons.js';
import { pic } from './photo.js';
import { $, dialog, glide, h, hhmm } from './util.js';
import { aboutOne } from './words.js';

const btn = (label, on, attrs) => h('button', { type: 'button', class: 'btn', onclick: on, ...attrs }, label);

export function drawBar(app) {
  const { t, busy } = app, button = $('#send'), last = app.turns.at(-1);
  const next = !last && app.next ? (app.next.lang === app.lang ? app.next.list : [t.again]) : busy || !last ? [] : last.done && last.done.lang !== app.lang ? (app.plan ? [t.again] : []) : last.next; // 화면의 언어를 바꾼 뒤에는 그 언어로 다시 듣기를 권한다
  $('#input').placeholder = t.talk.ph;
  $('#input').setAttribute('aria-label', t.talk.ph);
  button.replaceChildren(...(busy ? [t.stop] : [icon('search', 22), h('span', { class: 'hid' }, t.send)]));
  button.classList.toggle('busy', busy);
  document.body.classList.toggle('busy', busy);
  app.hintsBox.setAttribute('aria-label', t.talk.next);
  app.hintsBox.replaceChildren(...(next.length ? [h('b', null, t.talk.next)] : []), ...next.map((x) => h('button', { type: 'button', class: 'hint', onclick: () => app.send({ message: x }) }, x)));
  drawReply(app);
}

/** 되돌릴 만한 것이 있는지. 들르는 곳과 시각, 비용이 그대로면 되돌려도 달라지지 않는다. */
export const differs = (a, b) => { const key = (p) => JSON.stringify([p.stops.map((s) => [s.id, s.start, s.end]), p.finish.t, p.totals.cost]); return key(a) !== key(b); };

/** 답. 일정을 처음 짠 때에는 답이 일정 머리에 있으니 비워 두고, 고친 때에는 새로 넣은 곳의 설명과 마치는 시각을 뺀다. 그 둘은 그곳 옆과 달라진 숫자에 있다. */
export function drawReply(app) {
  const { t, plan } = app, turn = app.reply, root = app.replyBox, toast = $('#toast');
  toast.className = app.queued ? 'now' : '';
  if (!turn || (!plan && !turn.doing && !turn.error)) { root.replaceChildren(); root.className = ''; toast.hidden = !app.queued; toast.replaceChildren(h('p', null, app.queued ? t.waiting : '')); return; }
  const lang = turn.done?.lang ?? turn.cond?.lang ?? app.lang, gap = lang === 'zh' ? '' : ' ', old = app.turns.filter((x) => x !== turn && x.done).length;
  const lines = (turn.revised ? turn.says.filter((s, i) => !i || (s.by === 'code' ? !s.text.includes(hhmm(plan.finish.t)) : !plan.stops.some((x) => x.change?.kind === 'new' && x.id === aboutOne(app, s.text, lang)))) : turn.says).map((s) => s.text);
  const opened = turn.revised && !turn.doing ? (plan.opened ?? []).filter((id) => !plan.stops.some((s) => s.id === id)) : [];
  const named = turn.revised ? [] : turn.sources.filter((x) => turn.says.some((s) => s.text.includes(app.name(x.id)))); // 답에 나온 곳만 이어서 볼 수 있게 한다
  const undo = () => (turn.kept || (turn.revised && !app.same)) && app.canUndo && !turn.doing && btn(t.undo, () => app.send({ action: { op: 'undo' } }), { class: 'btn main' });
  const shut = () => { app.reply = null; app.draw(); if (matchMedia('(hover: hover)').matches) $('#input').focus({ preventScroll: true }); }; // 휴대폰에서는 자판이 올라오지 않게 둔다
  root.className = 'reply';
  root.replaceChildren(...[
    h('p', { class: 'mine', lang: turn.asked }, turn.mine),
    lines.length ? [h('p', { class: 'first', lang, tabindex: -1 }, lines[0]), lines.length > 1 && h('p', { class: 'rest', lang }, lines.slice(1).join(gap))] : '',
    turn.doing && !lines.length ? h('p', { class: 'doing' }, t.steps[turn.doing]) : '',
    turn.error ? (turn.halted ? h('p', { class: 'dim' }, t.stopped) : h('p', { class: 'warn' }, icon('alert', 20), h('span', null, t[turn.error]))) : '',
    turn.revised ? diff(app, turn) : '',
    opened.length ? h('ul', { class: 'opened' }, opened.slice(0, 3).map((id) => h('li', null, app.photo(id) && pic(app, id, { size: 'small', plain: true, eager: true }), h('b', null, app.name(id)), btn(t.add, () => app.send({ action: { op: 'add', id } }), { 'aria-label': `${app.name(id)}${t.comma}${t.add}` })))) : '',
    named.length ? h('p', { class: 'acts' }, named.slice(0, 4).map((x) => btn(app.name(x.id), () => app.pick(x.id)))) : '',
    turn.doing ? '' : h('p', { class: 'acts' }, undo(), old ? h('button', { type: 'button', class: 'link', onclick: () => openTalk(app), 'aria-haspopup': 'dialog' }, t.talk.before(old)) : '', h('button', { type: 'button', class: 'link', onclick: shut }, t.close)),
  ].flat().filter(Boolean));
  toast.hidden = false;
  if (app.queued) toast.replaceChildren(h('p', null, t.waiting));
  else toast.replaceChildren(h('p', null, turn.error ? t[turn.error] : lines[0] ?? t.steps[turn.doing] ?? ''), ...(turn.doing ? [] : [undo() || '', h('button', { type: 'button', class: 'link', onclick: () => { root.scrollIntoView({ block: 'start', behavior: glide() }); $('.first', root)?.focus({ preventScroll: true }); } }, t.seeAnswer)].filter(Boolean)));
}

/** 비용과 도착 시각을 앞의 값과 나란히. */
function diff(app, turn) {
  const { t, plan } = app, { was } = turn, rows = [];
  if (was && was.totals.cost !== plan.totals.cost) rows.push([t.diff.cost, t.cash(was.totals.cost), t.cash(plan.totals.cost)]);
  if (was && was.finish.t !== plan.finish.t) rows.push([plan.finish.id ? t.diff.arrive : t.diff.finish, hhmm(was.finish.t), hhmm(plan.finish.t)]);
  return rows.length ? h('dl', null, rows.map(([k, a, b]) => h('div', null, h('dt', null, k), h('dd', null, h('s', null, a), ' ', h('b', null, b))))) : '';
}

/** 지금까지 나눈 말. */
function openTalk(app) {
  const { t } = app;
  dialog('small', t.talk.title, t.close, h('div', { class: 'talk' }, app.turns.map((x) => [h('p', { class: 'mine', lang: x.asked }, x.mine), h('p', { lang: x.done?.lang ?? x.asked }, x.says.map((s) => s.text).join((x.done?.lang ?? x.asked) === 'zh' ? '' : ' ') || (x.error ? t[x.error] : ''))])));
}
