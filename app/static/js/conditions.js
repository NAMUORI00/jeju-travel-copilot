/** 여행 조건. 알아들은 값과 짐작한 값을 이름표와 함께 한 줄로 보이고, 칸을 누르면 그 자리에서 고친다. */
import { icon } from './icons.js';
import { dialog, h, hhmm, popover, toMin } from './util.js';

const INTERESTS = ['kids', 'nature', 'sea', 'walk', 'hiking', 'history', 'culture', 'art', 'media-art', 'science', 'animals', 'plants', 'food', 'cafe', 'shopping', 'photo', 'activity', 'healing', 'local-life'];
const AVOIDS = ['museum', 'walk', 'outdoor', 'sea', 'shopping', 'activity', 'hiking'];
const FOODS = ['seafood', 'pork', 'noodle', 'chicken', 'beef', 'vegetarian'];
const REGIONS = ['jeju-si', 'east', 'south', 'west'];
const WAYS = ['indoor_only', 'easy_walk', 'thrifty'];
const MOST = 30; // 서버가 셈하는 어른과 아이의 가장 큰 수

/** 칸마다 보이는 조건, 짐작인지 가리는 조건(sure), 창에서 고칠 수 있는 것. open이면 정하지 않아도 되는 칸이다. */
const CELLS = [
  { key: 'day', of: ['day'], edit: ['day'] },
  { key: 'time', of: ['start', 'end'], sure: ['end'], edit: ['start', 'end'] },
  { key: 'trip', of: ['start_place', 'finish'], sure: ['start_place'], edit: ['start_place', 'finish'] },
  { key: 'regions', of: ['regions', 'away'], sure: ['regions'], edit: ['regions'] },
  { key: 'people', of: ['adults', 'children'], some: true, edit: ['people'] },
  { key: 'weather', of: ['weather'], edit: ['weather'] },
  { key: 'interests', of: ['interests', 'avoid'], open: true, edit: ['interests', 'avoid'] },
  { key: 'more', of: ['budget', 'pace', 'lunch', 'dinner', 'food', 'food_at', 'food_avoid', ...WAYS], open: true, edit: ['budget', 'pace', 'lunch', 'dinner', 'food', 'food_avoid', 'ways'] },
];

const names = (app, list, dict) => app.t.list(list.map((x) => dict[x]));

/** 조건 하나를 사람이 읽는 말로 바꾼다. */
export function valueText(field, c, app) {
  const { t } = app;
  switch (field) {
    case 'day': return t.day(c.day);
    case 'now': case 'start': case 'end': return hhmm(c[field]);
    case 'start_place': return app.name(c.start_place);
    case 'finish': return c.finish ? app.name(c.finish) : t.lastStop;
    case 'regions': return c.regions.length ? names(app, c.regions, t.region) : t.island;
    case 'away': return names(app, c.away, t.region) || t.none;
    case 'adults': case 'children': return t.people(c[field]);
    case 'weather': return c.weather !== 'forecast' ? t.wx[c.weather] : c.sky?.from === 'none' ? t.wxNone : c.sky && c.weather === app.cond.weather ? t.wxCast(t.wx[c.sky.id]) : t.wx.forecast;
    case 'budget': return c.budget == null ? t.unset : t.cash(c.budget);
    case 'interests': return names(app, c.interests, t.interest) || t.unset;
    case 'avoid': return names(app, c.avoid, t.avoid) || t.none;
    case 'pace': return t.pace[c.pace];
    case 'food': case 'food_avoid': return names(app, c[field], t.food) || t.unset;
    case 'food_at': return t.list(Object.entries(c.food_at).filter(([, v]) => v.length).map(([meal, v]) => `${t.field[meal]} ${names(app, v, t.food)}`)) || t.none;
    case 'lunch': case 'dinner': return t.meal[c[field]];
    case 'indoor_only': case 'easy_walk': case 'thrifty': return t.yesno[c[field]];
    default: return '';
  }
}

/** '어른 1명(짐작), 아이 2명'. 하나만 말했으면 말하지 않은 쪽이 짐작임을 밝힌다. */
function partyText(c, app) {
  const { t } = app, half = c.said.includes('adults') !== c.said.includes('children');
  return t.list(['adults', 'children'].filter((k) => c[k]).map((k) => `${t.count[k](c[k])}${half && !c.said.includes(k) ? t.guessed : ''}`));
}

/** 조건 줄의 칸에 적는 값. 자리가 좁으니 짧게 적는다. */
function cellText(key, c, app) {
  const { t } = app, join = (...xs) => t.list(xs.filter(Boolean));
  const without = (field) => c[field].length && t.without(valueText(field, c, app));
  switch (key) {
    case 'day': return t.dayShort(c.day);
    case 'time': return t.range(hhmm(c.start), hhmm(c.end));
    case 'trip': return c.finish ? `${app.name(c.start_place)} → ${app.name(c.finish)}` : t.leave(app.name(c.start_place));
    case 'regions': return join((c.regions.length || !c.away.length) && valueText('regions', c, app), without('away'));
    case 'people': return partyText(c, app);
    case 'interests': return join(c.interests.length && valueText('interests', c, app), without('avoid')) || t.unset;
    case 'more': return join(
      c.budget != null && `${t.field.budget} ${t.cash(c.budget)}`, c.said.includes('pace') && c.pace !== 'normal' && t.paceSaid[c.pace],
      Object.values(c.food_at).some((v) => v.length) && valueText('food_at', c, app), !c.food_at.lunch?.length && t.mealSaid.lunch[c.lunch], !c.food_at.dinner?.length && t.mealSaid.dinner[c.dinner],
      c.food.length && valueText('food', c, app), without('food_avoid'), ...WAYS.map((k) => c[k] && t.field[k])) || t.moreHint;
    default: return valueText(key, c, app);
  }
}

/** 화면에서 바꾼 조건을 대화에 남길 때 쓰는 한 줄. */
export const patchText = (patch, app) => app.t.list(Object.keys(patch).map((k) => `${app.t.field[k]} ${valueText(k, { ...app.cond, ...patch }, app)}`));

const isSaid = (cell, c) => (cell.sure ?? cell.of)[cell.some ? 'some' : 'every']((k) => c.said.includes(k));

export function drawConditions(root, app) {
  const { t, cond: c } = app;
  const cells = CELLS.map((x) => {
    const said = isSaid(x, c), changed = x.of.some((k) => app.changed.has(k));
    const text = cellText(x.key, c, app), state = x.open ? ([t.unset, t.moreHint].includes(text) ? 'none' : 'said') : said ? 'said' : 'guess';
    const tag = changed && app.turns.length > 1 ? t.changedTag : x.key === 'weather' && state === 'guess' ? '' : state === 'guess' ? t.guess : '';
    return h('li', { class: x.key }, h('button', { type: 'button', class: `${state}${tag === t.changedTag ? ' changed' : ''}`, 'aria-haspopup': 'dialog', title: text, disabled: app.busy, onclick: (e) => openCell(e.currentTarget, x, app) },
      h('span', null, t.field[x.key], tag && [' ', h('em', null, tag)]), h('b', null, text), icon('down', 18)));
  });
  root.setAttribute('aria-label', t.understood);
  root.replaceChildren(
    h('p', { class: 'c-head' }, h('b', null, t.understood), h('span', null, t.pressToChange)), h('ul', null, cells),
    h('button', { type: 'button', class: 'c-mob', disabled: app.busy, 'aria-haspopup': 'dialog', onclick: () => openAll(app) },
      h('span', null, h('b', null, t.dayShort(c.day), ' ', t.range(hhmm(c.start), hhmm(c.end))), t.list([`${t.leave(app.name(c.start_place))}${c.said.includes('start_place') ? '' : t.guessed}`, ...['regions', 'people', 'weather'].map((k) => cellText(k, c, app))])), h('em', null, t.changeAll, icon('down', 18))));
}

// 고치는 창 ---------------------------------------------------------------

const picked = (box, name) => [...box.querySelectorAll(`input[name="${name}"]:checked`)].map((i) => i.value);
const choice = (kind, name, value, label, on) => h('label', null, h('input', { type: kind, name, value, checked: on }), h('span', null, icon('check', 18), label));
const row = (label, control) => h('div', { class: 'row', role: 'group', 'aria-label': label }, h('span', null, label), control);
const changedOnly = (patch, c) => Object.fromEntries(Object.entries(patch).filter(([k, v]) => JSON.stringify(v) !== JSON.stringify(c[k])));

/** 고를 곳의 목록. 말로 정한 값이 목록에 없는 곳(관광지 따위)이면 그것도 넣는다. */
function hubRows(app, now) {
  const list = app.boot.hubs.map((x) => [x.id, x[app.lang]]);
  return now && !list.some(([id]) => id === now) ? [[now, app.name(now)], ...list] : list;
}

const time = (key) => (c, app) => {
  const input = h('input', { type: 'time', step: 300, value: hhmm(Math.min(c[key], 1439)), required: true, 'aria-label': app.t.timeOf[key] });
  return { el: row(app.t.timeOf[key], input), read: () => (input.value ? { [key]: toMin(input.value) } : {}) };
};
const spot = (key, blank) => (c, app) => {
  const list = [...(blank ? [['', app.t.lastStop]] : []), ...hubRows(app, c[key])];
  const select = h('select', { 'aria-label': app.t.field[key] }, list.map(([id, name]) => h('option', { value: id, selected: id === (c[key] ?? '') }, name)));
  return { el: row(app.t.field[key], select), read: () => ({ [key]: select.value || null }) };
};
const one = (key, words) => (c, app) => {
  const box = h('div', { class: 'seg' }, Object.entries(words(app.t)).map(([v, label]) => choice('radio', key, v, label, c[key] === v)));
  return { el: row(app.t.field[key], box), read: () => ({ [key]: picked(box, key)[0] }) };
};
const many = (key, values, words, note) => (c, app) => {
  const box = h('div', { class: 'many' }, values.map((v) => choice('checkbox', key, v, words(app.t)[v], c[key].includes(v))));
  return { el: [row(app.t.field[key], box), note ? h('p', { class: 'note' }, note(app.t)) : ''], read: () => ({ [key]: picked(box, key) }) };
};

/** 조건마다 고치는 칸과, 거기서 고른 값을 읽는 함수. */
const EDIT = {
  day: (c, app) => {
    const next = new Date(`${c.today}T12:00`); next.setDate(next.getDate() + 1);
    const input = h('input', { type: 'date', value: c.day, min: c.today, required: true, 'aria-label': app.t.field.day });
    const set = (label, v) => h('button', { type: 'button', onclick: () => { input.value = v; } }, label);
    return { el: row(app.t.field.day, h('div', { class: 'many' }, input, set(app.t.today, c.today), set(app.t.tomorrow, next.toLocaleDateString('sv-SE')))), read: () => (input.value ? { day: input.value } : {}) };
  },
  start: time('start'), end: time('end'), start_place: spot('start_place'), finish: spot('finish', true),
  regions: many('regions', REGIONS, (t) => t.region, (t) => t.regionNote),
  people: (c, app) => {
    const step = (key) => {
      const out = h('output', { 'aria-label': app.t.field[key] }, c[key]);
      const button = (d, sign) => h('button', { type: 'button', onclick: () => { out.value = Number(out.value) + d; limit(); }, 'aria-label': `${app.t.field[key]} ${sign}1` }, `${sign} ${app.t.people(1)}`);
      const less = button(-1, '−'), more = button(1, '+');
      return { row: row(app.t.field[key], h('div', { class: 'step' }, less, out, more)), less, more, value: () => Number(out.value) };
    };
    const both = [step('adults'), step('children')], [a, b] = both;
    const limit = () => { // 한 사람은 남기고, 서버가 셈하는 수를 넘지 않는다
      for (const x of both) { x.less.disabled = !x.value() || a.value() + b.value() === 1; x.more.disabled = x.value() >= MOST; }
    };
    limit();
    return { el: [a.row, b.row], read: () => ({ adults: a.value(), children: b.value() }) };
  },
  weather: (c, app) => {
    const box = h('div', { class: 'many sky' }, app.boot.weather.map(({ id }) => ({ id, name: app.t.wx[id] })).map((w) => h('label', null, h('input', { type: 'radio', name: 'weather', value: w.id, checked: w.id === c.weather }), h('span', null, w.id !== 'forecast' && icon(w.id.startsWith('rain') ? 'rain' : w.id, 24), w.name))));
    return { el: [row(app.t.field.weather, box), h('p', { class: 'note' }, app.t.weatherNote)], read: () => ({ weather: picked(box, 'weather')[0] }) };
  },
  interests: many('interests', INTERESTS, (t) => t.interest), avoid: many('avoid', AVOIDS, (t) => t.avoid),
  budget: (c, app) => {
    const input = h('input', { type: 'number', min: 0, step: 'any', value: c.budget ?? '', inputmode: 'numeric', 'aria-label': app.t.field.budget, placeholder: app.t.unset });
    return { el: [row(app.t.field.budget, h('div', { class: 'unit' }, input, app.t.wonUnit)), h('p', { class: 'note' }, app.t.budgetNote)], read: () => ({ budget: input.value === '' ? null : Math.max(0, Math.round(Number(input.value))) }) };
  },
  pace: one('pace', (t) => t.pace), lunch: one('lunch', (t) => t.meal), dinner: one('dinner', (t) => t.meal),
  food: many('food', FOODS, (t) => t.food), food_avoid: many('food_avoid', FOODS.filter((x) => x !== 'vegetarian'), (t) => t.food),
  ways: (c, app) => {
    const box = h('div', { class: 'many' }, WAYS.map((k) => choice('checkbox', 'ways', k, app.t.field[k], c[k])));
    return { el: row(app.t.field.ways, box), read: () => Object.fromEntries(WAYS.map((k) => [k, picked(box, 'ways').includes(k)])) };
  },
};

const readAll = (parts) => Object.assign({}, ...parts.map((x) => x.read()));

function openCell(anchor, cell, app) {
  const { t, cond } = app, parts = cell.edit.map((k) => EDIT[k](cond, app));
  const save = (e) => { e.preventDefault(); const patch = changedOnly(readAll(parts), cond); close(); if (Object.keys(patch).length) app.send({ patch }); };
  const close = popover(anchor, t.field[cell.key], t.close, !cell.open && !isSaid(cell, cond) && h('p', { class: 'note' }, t.guessNote), h('form', { class: 'edit', onsubmit: save }, parts.map((x) => x.el), h('button', { type: 'submit', class: 'main' }, t.applyAgain)));
}

const FIRST = ['day', 'start', 'start_place', 'end', 'finish', 'regions', 'people', 'weather', 'interests'];
const REST = ['avoid', 'budget', 'pace', 'lunch', 'dinner', 'food', 'food_avoid', 'ways'];

/** 조건을 한자리에서 고른다. 글로 적기 어려운 사람이 첫 화면에서 쓰고, 좁은 화면에서는 고칠 때에도 쓴다. */
export function openAll(app) {
  const { t, cond } = app, make = (keys) => keys.map((k) => EDIT[k](cond, app)), main = make(FIRST), rest = make(REST);
  const save = (e) => {
    e.preventDefault();
    const picks = readAll(main), changed = changedOnly({ ...picks, ...readAll(rest) }, cond);
    const patch = app.turns.length ? changed : { ...picks, ...changed }; // 첫 화면에서는 그대로 둔 값도 직접 고른 것으로 친다
    box.close();
    if (Object.keys(patch).length) app.send({ patch });
  };
  const box = dialog('all', app.turns.length ? t.changeAll : t.first.pick, t.close, h('form', { class: 'edit', onsubmit: save },
    main.map((x) => x.el), h('details', null, h('summary', null, t.moreToSet), rest.map((x) => x.el)), h('button', { type: 'submit', class: 'main' }, app.turns.length ? t.applyAgain : t.first.go)));
}
