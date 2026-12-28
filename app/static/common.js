export async function api(path, method = 'GET', body, signal) {
  const r = await fetch('/api' + path, {method, signal, cache: 'no-store', headers: body ? {'Content-Type': 'application/json'} : {}, body: body && JSON.stringify(body)});
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw new Error(typeof e.detail === 'string' ? e.detail : 'Có lỗi, thử lại sau');
  }
  return r.json();
}
// Mọi chữ đều đi qua textContent, không ghép HTML.
export function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in n ? n[k] = v : n.setAttribute(k, v);
  n.append(...kids.filter(k => k !== null && k !== undefined && k !== ''));
  return n;
}
export const $ = id => document.getElementById(id);
export const say = text => { $('status').textContent = text; };
export const guard = fn => async (...a) => { try { return await fn(...a); } catch (e) { say(e.message); } };
export function showTab(name) {
  for (const b of document.querySelectorAll('nav button')) b.classList.toggle('on', b.dataset.tab === name);
  for (const t of document.querySelectorAll('.tab')) t.hidden = t.id !== name;
}
