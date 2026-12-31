import {$, api, el, guard} from './common.js';

/* Ô nhập của tab Từ điển: gõ chữ Hán hoặc pinyin không dấu, chọn chữ như bộ gõ tiếng Trung. */
const HAN = /[\u3400-\u9fff\uf900-\ufaff]/;
const input = $('query'), list = $('candidates');
let look, asked = 0, active = 0, items = [], pending = null, timer;

/* Phần pinyin đang gõ dở ở cuối; chữ Hán đã chọn phía trước được giữ nguyên. */
const split = () => { const [, head, tail] = input.value.match(/^(.*[\u3400-\u9fff\uf900-\ufaff，。？！、]|)([^]*)$/); return {head, tail: tail.trim()}; };

function close() { asked++; clearTimeout(timer); pending = null; items = []; draw(); }

function draw(message = '') {
  list.hidden = !items.length && !message;
  input.setAttribute('aria-expanded', !list.hidden);
  list.replaceChildren(...items.map((c, i) => {
    const li = el('li', {id: 'candidate' + i, onmousedown: e => { e.preventDefault(); pick(i); }},
      el('span', {className: 'han', textContent: c.word}), el('span', {className: 'py', textContent: c.pinyin}), el('span', {className: 'mean', textContent: c.meaning}));
    li.setAttribute('role', 'option');
    li.setAttribute('aria-selected', i === active);
    return li;
  }), message ? el('li', {className: 'hint', textContent: message}) : '');
  if (items.length) input.setAttribute('aria-activedescendant', 'candidate' + active); else input.removeAttribute('aria-activedescendant');
  list.children[active]?.scrollIntoView({block: 'nearest'});
}

async function suggest() {
  const mine = ++asked, {head, tail} = split(), q = tail || head.trim();
  if (!q) return close();
  const found = await api('/suggest?q=' + encodeURIComponent(q.slice(0, 80)));
  if (mine !== asked) return;
  items = found; active = 0;
  draw(!found.length && tail ? 'Không có chữ nào đọc như vậy. Nếu đang bật bộ gõ tiếng Việt, hãy chuyển sang tiếng Anh.' : '');
}
const pick = guard(async i => {
  const {head, tail} = split(), word = items[i].word;
  input.value = tail ? head + word : word;
  close();
  await look(input.value);
  input.focus();
});

export function initSearch(fn) {
  look = fn;
  input.oninput = e => {
    if (e.isComposing) return; // đang dùng bộ gõ tiếng Trung thật thì không chen vào
    clearTimeout(timer);
    pending = new Promise(done => { timer = setTimeout(() => done(guard(suggest)()), 100); });
  };
  input.addEventListener('compositionend', () => { pending = guard(suggest)(); });
  input.onfocus = () => { api('/suggest?q=a').catch(() => {}); input.onfocus = null; }; // nạp bảng pinyin trước
  input.onblur = close;
  input.onkeydown = e => {
    if (e.isComposing) return;
    if (e.key === 'Escape') return close();
    const d = {ArrowDown: 1, ArrowUp: -1}[e.key];
    if (d && items.length) { e.preventDefault(); active = (active + d + items.length) % items.length; draw(); }
  };
  $('finder').onsubmit = guard(async e => {
    e.preventDefault();
    if (pending) { clearTimeout(timer); await suggest(); } // Enter ngay khi vừa gõ xong
    const {tail} = split(), text = input.value.trim();
    if (items.length && (tail || active)) return pick(active);
    if (HAN.test(text) && !/[a-z]/i.test(tail)) { close(); await look(text); }
  });
}
