/** 서버와 주고받는 일. */

async function json(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) throw Object.assign(new Error(`${url} ${res.status}`), { status: res.status });
  return res.json();
}
const post = (body, signal) => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal });

export const bootstrap = () => json('api/bootstrap');
/** 서버가 알고 있는 조건과 일정. */
export const state = (session) => json(`api/state?${new URLSearchParams({ session })}`);
export const reset = (session, lang) => json('api/reset', post({ session, lang }));
/** 첫 화면에 보일 견본 일정. */
export const sample = (lang) => json(`api/sample?${new URLSearchParams({ lang })}`);

/** 한 번의 대화에서 오는 사건을 [이름, 자료]로 차례대로 내준다. */
export async function* chat(body, signal) {
  const res = await fetch('api/chat', post(body, signal));
  if (!res.ok) throw new Error(`chat ${res.status}`);
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    rest += value.replaceAll('\r', '');
    for (let cut = rest.indexOf('\n\n'); cut >= 0; cut = rest.indexOf('\n\n')) {
      const block = rest.slice(0, cut).split('\n');
      rest = rest.slice(cut + 2);
      const pick = (key) => block.filter((l) => l.startsWith(`${key}:`)).map((l) => l.slice(key.length + 1).trimStart()).join('\n');
      const data = pick('data');
      if (data) yield [pick('event'), JSON.parse(data)];
    }
  }
}
