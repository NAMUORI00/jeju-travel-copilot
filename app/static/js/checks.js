/** 시간표 아래의 두 칸: 완성된 시간표를 자료와 다시 맞춰 본 결과와, 넣지 않은 곳의 까닭. */
import { icon } from './icons.js';
import { h, redraw } from './util.js';

/** 까닭에 따라 '넣기'나 '그래도 넣기'를 권한다. 문을 닫는 곳처럼 넣어도 소용없는 곳에는 단추를 두지 않는다. */
const ADDABLE = { user: 'addAgain', no_room: 'add', less_fit: 'add', clash: 'add', rain: 'addAnyway', indoor_only: 'addAnyway', partly: 'addAnyway', steps: 'addAnyway', avoid: 'addAnyway', kids: 'addAnyway' };

function wrongText(app, code, b) {
  const kind = code === 'hours' ? (b.why.startsWith('closed') ? 'closed' : 'outside') : ['travel', 'finish', 'repeat'].includes(code) ? code : b.why;
  return app.t.wrong[kind](b.id ? app.name(b.id) : '', b);
}

export function drawChecks(root, app) {
  const { t, plan } = app;
  root.hidden = !plan;
  if (!plan) { root.replaceChildren(); return; }
  const rows = plan.checks.map((c) => {
    const state = !c.ok ? 'bad' : c.note.length ? 'care' : 'ok';
    const text = c.ok ? [t.checked1[c.code](c.params, app.name), ...c.note.map((b) => t.asked[b.why]?.(app.name(b.id)))].filter(Boolean).join(t.gap) : t.list(c.bad.map((b) => wrongText(app, c.code, b)));
    return h('li', { class: state }, icon(state === 'ok' ? 'check' : 'alert', 22), h('p', null, h('b', null, t.checkLine(t.check[c.code], t[state])), h('span', null, text)));
  });
  redraw(root,
    h('section', null, h('h2', null, t.checks), h('p', { class: 'note' }, t.checkNote), h('ul', { class: 'checks' }, rows)),
    plan.excluded.length ? h('section', null, h('h2', null, t.leftOut), leftOut(app)) : '');
}

function leftOut(app) {
  const { t, plan } = app, groups = new Map();
  for (const x of plan.excluded) groups.set(x.code, [...(groups.get(x.code) ?? []), x.id]);
  return [...groups].map(([code, ids]) => h('div', { class: 'left' }, h('h3', null, t.whyNot[code]), h('ul', null, ids.map((id) => h('li', null,
    h('button', { type: 'button', class: 'link', onclick: () => app.pick(id) }, app.name(id)),
    ADDABLE[code] && h('button', { type: 'button', disabled: app.busy, 'aria-label': t.did.add(app.name(id)), onclick: () => app.send({ action: { op: 'add', id } }) }, t[ADDABLE[code]]))))));
}
