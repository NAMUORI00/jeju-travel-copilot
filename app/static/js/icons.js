/** 화면에 쓰는 그림 기호. 모두 직접 그렸고, 뜻은 늘 글자와 함께 보인다. */
import { s } from './util.js';

const LINE = {
  car: ['M3 15v-3.2l2.2-.8L7.6 7h6.2l3.4 4 3.4.7c.6.1 1 .6 1 1.2V15h-2.1M15 15H8.9M4.9 15H3', 'M11 7v4M6 11h11', 'M8.9 15.6a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM19 15.6a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z'],
  rain: ['M3 12a9 8 0 0 1 18 0Z', 'M12 12v6.5a2 2 0 0 0 4 0M12 4V2.5'],
  clear: ['M12 7.5a4.5 4.5 0 1 1 0 9 4.5 4.5 0 0 1 0-9Z', 'M12 2v2.5M12 19.5V22M2 12h2.5M19.500 12H22M4.900 4.900l1.800 1.800M17.300 17.300l1.800 1.800M4.900 19.100l1.800-1.800M17.300 6.700l1.800-1.800'],
  cloudy: ['M7 18.500h10a4 4 0 0 0 .6-7.950A6 6 0 0 0 6.100 9.900 4.300 4.300 0 0 0 7 18.500Z'],
  wind: ['M3 9h11a2.700 2.700 0 1 0-2.600-3.500M3 13h15a2.700 2.700 0 1 1-2.600 3.500M3 17h7'],
  globe: ['M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18Z', 'M3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18'],
  down: ['M6 9.500l6 6 6-6'],
  right: ['M9.500 6l6 6-6 6'],
  left: ['M14.500 6l-6 6 6 6'],
  check: ['M4.500 12.500l5 5 10-11'],
  close: ['M6 6l12 12M18 6L6 18'],
  alert: ['M12 3.500l9.500 17h-19Z', 'M12 10v4.500M12 17.300v.2'],
  undo: ['M8 5L4 9l4 4', 'M4.500 9H14a5.500 5.500 0 0 1 0 11h-3'],
};
const box = (cls, size, ...kids) => s('svg', { class: `ico ${cls}`, width: size, height: size, viewBox: '0 0 24 24', 'aria-hidden': 'true' }, kids);

export const icon = (name, size = 22) => box(name, size, LINE[name].map((d) => s('path', { d })));

/** 난수처럼 보이지만 늘 같은 수를 내는 셈. 그릴 때마다 돌 모양이 달라지지 않게 한다. */
const dice = (seed) => () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };

/** 가로로 길게 쌓은 돌담. 하루를 마치는 시각에만 쓴다. 폭이 달라도 같은 무늬를 되풀이한다. */
export function wallRow(width = 560, height = 34) {
  const rnd = dice(5), out = [];
  const stone = (x0, x1, y0, y1) => {
    const j = (k) => rnd() * k, g = 1.1, cut = Math.min(x1 - x0, y1 - y0) * 0.22;
    const pts = [[x0 + g + cut * rnd(), y0 + g + j(1.2)], [x1 - g - cut * rnd(), y0 + g + j(1.6)], [x1 - g, y0 + g + cut + j(2)], [x1 - g - j(1.5), y1 - g - cut * rnd()], [x1 - g - cut - j(2), y1 - g], [x0 + g + cut * rnd(), y1 - g - j(1)], [x0 + g, y1 - g - cut - j(2)], [x0 + g + j(1), y0 + g + cut]];
    out.push(s('path', { class: `s${Math.floor(rnd() * 3)}`, d: `M${pts.map((p) => p.map((n) => n.toFixed(1)).join(' ')).join('L')}Z` }));
  };
  for (let x = 0; x < width - 0.5;) {
    let w = 38 + rnd() * 20;
    if (width - x - w < 24) w = width - x;
    const mid = height * (0.42 + rnd() * 0.16), a = x + w * (0.38 + rnd() * 0.24), b = x + w * (0.32 + rnd() * 0.36);
    stone(x, a, rnd() * 5, mid); stone(a, x + w, rnd() * 5, mid); stone(x, b, mid, height); stone(b, x + w, mid, height);
    x += w;
  }
  return s('svg', { class: 'wall-h', width: '100%', height, 'aria-hidden': 'true' },
    s('defs', null, s('pattern', { id: 'stone-wall', width, height, patternUnits: 'userSpaceOnUse' }, out)),
    s('rect', { width: '100%', height, fill: 'url(#stone-wall)' }));
}
