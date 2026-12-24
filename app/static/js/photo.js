/** 사진. 저작자를 늘 함께 밝히고, 자르지 말아야 하는 사진은 그대로 보인다. */
import { h } from './util.js';

export const shape = (app, id) => { const p = app.photo(id); return p ? p.size[0] / p.size[1] : 1.5; };

/** 사진을 받지 못하면 빈자리를 남기지 않고 lost에 맡긴다. */
export function pic(app, id, { size = 'large', eager = false, plain = false, lost } = {}) {
  const p = app.photo(id), item = app.boot.byId[id];
  const img = h('img', { src: p[size], alt: plain ? '' : item.menu ? `${item.menu[app.lang]}, ${app.t.menuPhoto}` : app.name(id), title: plain ? null : app.t.photoBy(...app.credit(p)), width: p.size[0], height: p.size[1], class: p.whole ? 'whole' : null, referrerpolicy: 'no-referrer', loading: eager ? null : 'lazy', decoding: 'async' });
  img.addEventListener('error', () => (lost ? lost(img) : img.remove()));
  return img;
}

export function credit(app, id) {
  const { t } = app, p = app.photo(id), [by] = app.credit(p);
  return h('a', { class: 'credit', href: p.page, target: '_blank', rel: 'noreferrer', title: t.photoBy(...app.credit(p)) }, app.boot.byId[id].menu ? `${t.menuPhoto}${t.comma}` : '', t.photoOf(by));
}

/** 장소를 사진으로 늘어놓는다. make는 사진 아래에 붙일 글을 돌려준다. */
export function tiles(app, ids, make, open) {
  return h('ul', { class: 'tiles' }, ids.map((id) => h('li', null,
    app.photo(id) && h('button', { type: 'button', class: 'crop', 'aria-label': `${app.name(id)}${app.t.comma}${app.t.more}`, onclick: () => open(id) }, pic(app, id, { size: 'small', plain: true, lost: (x) => x.closest('button').remove() })), h('div', { class: 'cap' }, make(id)))));
}
