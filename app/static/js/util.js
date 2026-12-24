/** 화면을 그리는 작은 도구. 글은 모두 텍스트 노드로 넣어서 자료나 모델의 글이 태그로 풀리지 않는다. */

export const $ = (sel, root = document) => root.querySelector(sel);

const SVG = 'http://www.w3.org/2000/svg';

function fill(el, attrs, kids) {
  for (const [k, v] of Object.entries(attrs ?? {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...kids.flat(Infinity).filter((k) => k != null && k !== false && k !== ''));
  return el;
}

/** HTML 요소를 만든다. h('p', {class: 'a'}, '글', 다른요소) */
export const h = (tag, attrs, ...kids) => fill(document.createElement(tag), attrs, kids);
/** SVG 요소를 만든다. */
export const s = (tag, attrs, ...kids) => fill(document.createElementNS(SVG, tag), attrs, kids);

/** 자정부터 센 분을 '13:05'로. */
export const hhmm = (t) => `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`;
export const toMin = (text) => { const [a, b] = text.split(':').map(Number); return a * 60 + b; };

/** 받침에 맞는 조사만 돌려준다. josa('동부', '을', '를') -> '를' */
export function josa(word, closed, open) {
  const ch = word.replace(/[)\]"' ]+$/, '').slice(-1);
  const code = ch.charCodeAt(0) - 0xac00;
  if (code < 0 || code > 11171) return /[lmnr0136780]/i.test(ch) ? closed : open;
  const tail = code % 28;
  return tail && !(closed === '으로' && tail === 8) ? closed : open;
}

/** 다시 그린 뒤에도 글쇠로 이어서 움직일 수 있게, 초점이 있던 단추와 같은 단추에 초점을 돌려준다. */
export function redraw(root, ...nodes) {
  const all = () => [...root.querySelectorAll('button, a, summary')];
  const had = root.contains(document.activeElement) ? document.activeElement : null, at = had ? all().indexOf(had) : -1;
  root.replaceChildren(...nodes);
  if (at < 0) return;
  const next = all();
  (next.find((x) => x.className === had.className && x.textContent === had.textContent) ?? (next[at]?.className === had.className ? next[at] : null))?.focus({ preventScroll: true });
}

const X = 'M6 6l12 12M18 6L6 18';
const closer = (word, on) => h('button', { type: 'button', class: 'x', onclick: on }, s('svg', { class: 'ico', width: 20, height: 20, viewBox: '0 0 24 24', 'aria-hidden': 'true' }, s('path', { d: X })), word);

let shut = { anchor: null, at: 0 }; // 바로 앞에 닫힌 창

/** 누른 곳 가까이에 작은 창을 연다. 좁은 화면에서는 아래에서 올라온다. 바깥이나 같은 단추를 누르거나 Esc를 누르면 닫힌다. */
export function popover(anchor, title, close, ...content) {
  if (shut.anchor === anchor && performance.now() - shut.at < 150) { shut = { anchor: null, at: 0 }; return () => {}; } // 열린 창의 단추를 다시 눌러 닫은 것이다
  document.querySelector('.pop')?.remove();
  const box = h('div', { class: 'pop', popover: 'auto', role: 'dialog', 'aria-label': title }, h('div', { class: 'p-head' }, h('h2', null, title), closer(close, () => box.hidePopover())), content);
  (anchor.closest('dialog') ?? document.body).append(box);
  box.addEventListener('beforetoggle', (e) => { if (e.newState === 'closed') shut = { anchor, at: performance.now() }; });
  box.addEventListener('toggle', (e) => {
    if (e.newState !== 'closed') return;
    const lost = !document.activeElement || document.activeElement === document.body || box.contains(document.activeElement);
    box.remove();
    anchor.setAttribute('aria-expanded', 'false');
    if (lost && anchor.isConnected) anchor.focus({ preventScroll: true }); // 다른 창을 연 때에는 그 창의 초점을 빼앗지 않는다
  });
  box.addEventListener('keydown', (e) => { // Tab으로 창 밖에 나가지 않는다
    if (e.key !== 'Tab') return;
    const all = [...box.querySelectorAll('button:not(:disabled), input, select, summary')].filter((x) => x.checkVisibility()), [end, to] = e.shiftKey ? [all[0], all.at(-1)] : [all.at(-1), all[0]];
    if (e.target === end) { e.preventDefault(); to.focus(); }
  });
  box.showPopover();
  anchor.setAttribute('aria-expanded', 'true');
  if (innerWidth >= 768) {
    const a = anchor.getBoundingClientRect(), b = box.getBoundingClientRect();
    const below = a.bottom + 6 + b.height <= innerHeight - 8, above = a.top - b.height - 6 >= 8;
    box.style.left = `${Math.max(8, Math.min(a.left, innerWidth - b.width - 8))}px`;
    box.style.top = `${below ? a.bottom + 6 : above ? a.top - b.height - 6 : Math.max(8, innerHeight - b.height - 8)}px`;
  }
  box.querySelector('[autofocus], input, select, .step button:not(:disabled), .line, .main')?.focus({ preventScroll: true });
  return () => box.isConnected && box.hidePopover();
}


/** 움직임을 줄인 기기에서는 미끄러지지 않고 바로 옮긴다. */
export const glide = () => (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth');

/** 화면을 덮는 큰 창. 닫히면 문서에서도 지운다. */
export function dialog(cls, title, close, ...content) {
  document.querySelector(`dialog.${cls}`)?.remove();
  const had = document.activeElement;
  const box = h('dialog', { class: cls, 'aria-label': title }, close && h('div', { class: 'p-head' }, h('h2', null, title), closer(close, () => box.close())), content);
  box.addEventListener('click', (e) => { if (e.target === box) box.close(); }); // 창 바깥을 누른 때
  box.addEventListener('close', () => { box.remove(); if (had?.isConnected && document.activeElement === document.body) had.focus({ preventScroll: true }); }); // 창에서 고른 일이 초점을 옮겼으면 그대로 둔다
  document.body.append(box);
  box.showModal();
  return box;
}

/** 구글식 폴리라인(5자리)을 [위도, 경도] 목록으로 푼다. */
export function decodeLine(text) {
  const out = [];
  let i = 0, lat = 0, lng = 0;
  const next = () => {
    let shift = 0, value = 0, b;
    do { b = text.charCodeAt(i++) - 63; value |= (b & 31) << shift; shift += 5; } while (b >= 32);
    return value & 1 ? ~(value >> 1) : value >> 1;
  };
  while (i < text.length) { lat += next(); lng += next(); out.push([lat / 1e5, lng / 1e5]); }
  return out;
}

/** 제주의 오늘과 지금 시각(자정부터 몇 분). 어느 나라의 휴대폰에서 봐도 같다. */
export function jejuNow() {
  const d = new Date(Date.now() + 9 * 3600e3);
  return { day: d.toISOString().slice(0, 10), t: d.getUTCHours() * 60 + d.getUTCMinutes() };
}
