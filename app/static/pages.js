import {$, api, el, say} from './common.js';
import {play} from './player.js';

/* Hiển thị trang PDF: từng trang hoặc cuộn liên tục, phóng to, lớp chữ để bôi đen.
   Chỉ các trang gần màn hình mới có ảnh và chữ; trang ở xa chỉ là khung trống đúng kích thước. */
const BASE = 820, PAD = 36, MIN = .3, MAX = 4, STEPS = [1000, 1600, 2400, 3200];
const HAN = /[\u3400-\u9fff\uf900-\ufaff]/;
const viewer = $('viewer'), root = $('sheets');
const sheets = new Map();
let book = null, page = 1, gen = 0, pinned = -1, savedAt = '', timer, frame, hooks = {onPage() {}, onText() {}};
let mode = localStorage.mode === 'scroll' ? 'scroll' : 'page';
let zoom = ['width', 'page'].includes(localStorage.zoom) ? localStorage.zoom : clamp(+localStorage.zoom || 1);

function clamp(z) { return Math.min(MAX, Math.max(MIN, z)); }
const ratio = n => book?.ratios[n - 1] || 1.414;

/* Phần Giản thể được cắt khỏi trang khi hiển thị: mỗi dải bị cắt thay bằng một khe mỏng có nút mở lại.
   Vị trí chữ (data) luôn tính theo trang gốc; chỉ lúc vẽ mới đổi sang trang đã cắt. */
const SEAM = .024;
let hiding = localStorage.simp !== 'show';
const opened = new Set(); // trang người dùng đã mở lại phần Giản thể
const cutsOf = s => hiding && !opened.has(s.n) && s.cuts || [];
const shrink = s => 1 - cutsOf(s).reduce((t, [a, b]) => t + b - a - SEAM, 0);
const moveY = (s, y) => {
  let up = 0;
  for (const [a, b] of cutsOf(s)) { if (y >= b) up += b - a - SEAM; else { if (y > a) y = a; break; } }
  return (y - up) / shrink(s);
};
const unmoveY = (s, v) => {
  v *= shrink(s);
  for (const [a, b] of cutsOf(s)) { if (v >= a + SEAM) v += b - a - SEAM; else { if (v > a) v = a; break; } }
  return v;
};
function strips(s) {
  const out = [];
  let from = 0;
  for (const [a, b] of cutsOf(s)) { out.push([from, a]); from = b; }
  return [...out, [from, 1]];
}
const width = () => Math.round(zoom === 'width' ? Math.max(200, viewer.clientWidth - PAD)
  : zoom === 'page' ? Math.max(200, (viewer.clientHeight - PAD) / ratio(page)) : BASE * zoom);
const fit = s => { s.node.style.aspectRatio = `1 / ${ratio(s.n) * shrink(s)}`; };

const observer = new IntersectionObserver(entries => {
  for (const e of entries) {
    const s = sheets.get(+e.target.dataset.n);
    if (s?.node === e.target) e.isIntersecting ? attach(s) : detach(s);
  }
  settle();
}, {root: viewer, rootMargin: '100% 0px'});

function attach(s) {
  if (s.img) return;
  s.img = el('img', {alt: `Trang ${s.n}`, draggable: false});
  drawImage(s);
  // Lướt nhanh qua thì không tải: máy chủ dựng từng ảnh một, trang dừng lại sẽ phải chờ.
  const img = s.img;
  setTimeout(() => { if (s.img === img) sharpen(s); }, sheets.size > 1 ? 120 : 0);
}
/* Mỗi dải còn lại của trang là một khung cắt trên cùng một ảnh. */
function drawImage(s) {
  s.node.querySelectorAll('.pic,.seam').forEach(n => n.remove());
  s.node.prepend(...strips(s).map(([a, b], k) => {
    const img = k ? s.img.cloneNode() : s.img, h = (b - a) / shrink(s);
    img.style.cssText = `width:100%;aspect-ratio:1/${ratio(s.n)};top:${-a / (b - a) * 100}%`;
    const pic = el('div', {className: 'pic'}, img);
    pic.style.cssText = `top:${moveY(s, a) * 100}%;height:${h * 100}%`;
    return pic;
  }));
  if (!hiding) return;
  const seam = (y, text, on) => {
    const n = el('div', {className: 'seam'}, el('button', {textContent: text, onclick: () => {
      reshape(() => { on ? opened.add(s.n) : opened.delete(s.n); redraw(s); });
      if (s.n === page) status();
    }}));
    n.style.cssText = `top:${y * 100}%;height:${SEAM / shrink(s) * 100}%`;
    s.node.append(n);
  };
  for (const [a, b] of s.cuts || []) opened.has(s.n) ? seam(Math.max(0, a - SEAM / 2), 'Ẩn lại phần Giản thể', false)
    : seam(moveY(s, b) - SEAM / shrink(s), 'Đã ẩn phần Giản thể · Hiện', true);
}
function redraw(s) {
  fit(s);
  if (!s.img) return;
  if (s.data) drawText(s);
  drawImage(s);
}
function detach(s) {
  s.ctrl?.abort();
  s.node.replaceChildren();
  s.img = s.data = s.ctrl = null;
  s.w = 0;
}
/* Ảnh đủ nét cho cỡ đang xem; phóng to thì tải bản lớn hơn, thu nhỏ thì giữ bản cũ. */
function sharpen(s) {
  const need = width() * devicePixelRatio, w = STEPS.find(x => x >= need) || STEPS.at(-1);
  if (w <= (s.w || 0) && s.img.src) return;
  s.w = w;
  s.img.src = `/api/books/${book.id}/pages/${s.n}/image?w=${w}`;
  s.node.querySelectorAll('.pic img').forEach(i => { if (i !== s.img) i.src = s.img.src; });
}

const hides = (line, s) => line.cut !== undefined && cutsOf(s).length > 0;

function drawText(s) {
  const r = ratio(s.n);
  // Vị trí theo %, cỡ chữ theo bề rộng trang (cqw): phóng to không phải vẽ lại.
  const layer = el('div', {className: 'layer', lang: 'zh-Hant'}, ...s.data.lines.map((line, li) => hides(line, s) ? '' : el('div', {}, ...line.chars.map((c, ci) => {
    const span = el('span', {className: 'c' + (c.flag ? ' flag' : c.fixed ? ' fixed' : ''), textContent: c.c});
    span.dataset.l = li; span.dataset.i = ci;
    span.style.cssText = `left:${c.x * 100}%;top:${moveY(s, c.y) * 100}%;width:${c.w * 100}%;height:${c.h / shrink(s) * 100}%;font-size:${Math.min(c.h * r, c.w * (HAN.test(c.c) ? 1 : 1.8)) * 100}cqw`;
    return span;
  }))));
  for (const t of s.data.tracks) {
    if (hides(s.data.lines[t.line], s)) continue;
    const b = el('button', {className: 'track', textContent: '▶ ' + t.name, title: 'Nghe track ' + t.name, onclick: () => play(t.key)});
    b.dataset.key = t.key;
    b.style.cssText = `right:${(1 - t.x - t.w - .012) * 100}%;top:${(moveY(s, t.y) + t.h / shrink(s) / 2) * 100}%;font-size:${t.h * r * 80}cqw`;
    layer.append(b);
  }
  s.node.querySelector('.layer')?.remove();
  s.node.append(layer);
}

/* Nhận chữ của trang; trang có phần Giản thể thì thấp lại, giữ yên chỗ đang đọc. */
function take(s, data) {
  const same = JSON.stringify(s.cuts || []) === JSON.stringify(data.cuts);
  s.data = data;
  if (same) return drawText(s);
  s.cuts = book.cuts[s.n] = data.cuts;
  hiding ? reshape(() => redraw(s)) : redraw(s);
}

async function loadText(s) {
  const ctrl = s.ctrl = new AbortController();
  s.error = '';
  status();
  try {
    const data = await api(`/books/${book.id}/pages/${s.n}/text`, 'GET', undefined, ctrl.signal);
    if (s.ctrl !== ctrl) return;
    take(s, data);
    hooks.onText(s.n);
  } catch (e) { if (s.ctrl === ctrl && !ctrl.signal.aborted) s.error = e.message; }
  if (s.ctrl === ctrl) { s.ctrl = null; status(); }
}

function status() {
  const s = sheets.get(page);
  if (!s) return;
  if (s.error) return say(s.error);
  if (!s.data) return say('Đang nhận chữ…');
  const flags = s.data.lines.reduce((n, l) => n + (hides(l, s) ? 0 : 1) * l.chars.filter(c => c.flag).length, 0);
  say((flags ? `${flags} chữ cần kiểm tra (gạch vàng)` : 'Đã nhận chữ') + (s.data.device === 'cpu' ? ' · đang chạy CPU, sẽ chậm' : ''));
}

/* Khi đã ngừng cuộn: nhận chữ các trang đang thấy, bỏ yêu cầu của trang đã lướt qua. */
function settle(wait = 180) {
  clearTimeout(timer);
  timer = setTimeout(() => {
    if (!book) return;
    const v = viewer.getBoundingClientRect();
    for (const s of sheets.values()) {
      if (!s.img) continue;
      sharpen(s);
      const r = s.node.getBoundingClientRect(), visible = r.bottom > v.top && r.top < v.bottom;
      if (visible && !s.data && !s.ctrl) loadText(s);
      else if (!visible && s.ctrl) { s.ctrl.abort(); s.ctrl = null; }
    }
    if (savedAt !== `${book.id}/${page}`) {
      savedAt = `${book.id}/${page}`;
      api(`/books/${book.id}/position`, 'POST', {page}).catch(() => {});
    }
  }, wait);
}

function setPage(n) {
  page = book.last_page = n;
  hooks.onPage(n);
  status();
}

/* Trang ở vị trí 1/3 màn hình là trang đang đọc. */
function follow() {
  frame = 0;
  if (!book || mode !== 'scroll' || viewer.scrollTop === pinned) return;
  pinned = -1;
  const v = viewer.getBoundingClientRect(), y = v.top + viewer.clientHeight / 3;
  let now = 1;
  if (viewer.scrollTop + viewer.clientHeight >= viewer.scrollHeight - 2) now = book.pages;
  else for (const s of sheets.values()) { if (s.node.getBoundingClientRect().top > y) break; now = s.n; }
  if (now !== page) setPage(now);
}

/* Đổi chiều cao vài trang mà chỗ đang đọc không bị trôi: neo vào điểm ở 1/3 màn hình. */
function reshape(change) {
  const y = viewer.getBoundingClientRect().top + viewer.clientHeight / 3;
  let s = null;
  for (const t of sheets.values()) { if (s && t.node.getBoundingClientRect().top > y) break; s = t; }
  if (!s) return change();
  const r = s.node.getBoundingClientRect(), at = (y - r.top) / r.height, inside = at >= 0 && at <= 1, from = inside ? unmoveY(s, at) : 0;
  change();
  const q = s.node.getBoundingClientRect();
  viewer.scrollTop += inside ? q.top + moveY(s, from) * q.height - y : at < 0 ? q.top - r.top : q.bottom - r.bottom;
  pinned = viewer.scrollTop;
  settle();
}

/* Đổi bề rộng trang, giữ nguyên điểm (x, y) của màn hình trên trang giấy. */
function layout(x, y) {
  const v = viewer.getBoundingClientRect();
  x ??= v.left + viewer.clientWidth / 2; y ??= v.top + viewer.clientHeight / 3;
  let s = null, old = null;
  for (const t of sheets.values()) {
    const r = t.node.getBoundingClientRect();
    if (s && r.top > y) break;
    s = t; old = r;
  }
  const w = width();
  root.style.setProperty('--w', w + 'px');
  showZoom(w);
  if (s && old.width) {
    const r = s.node.getBoundingClientRect();
    viewer.scrollTop += r.top + (y - old.top) / old.height * r.height - y;
    viewer.scrollLeft += r.left + (x - old.left) / old.width * r.width - x;
    pinned = viewer.scrollTop;
  }
  settle();
}

function showZoom(w) {
  const pick = $('zoom'), now = Math.round(w / BASE * 100), other = $('zoomnow');
  other.textContent = now + '%';
  other.value = now / 100;
  pick.value = typeof zoom === 'string' ? zoom : other.value;
  $('zoomout').disabled = now <= MIN * 100;
  $('zoomin').disabled = now >= MAX * 100;
}

function setZoom(z, x, y) {
  zoom = typeof z === 'string' ? z : clamp(z);
  localStorage.zoom = zoom;
  layout(x, y);
}

function clear() {
  gen++;
  observer.disconnect();
  for (const s of sheets.values()) s.ctrl?.abort();
  sheets.clear();
  root.replaceChildren();
}

function build() {
  clear();
  const list = mode === 'scroll' ? Array.from({length: book.pages}, (_, i) => i + 1) : [page];
  for (const n of list) {
    const node = el('div', {className: 'sheet'});
    node.dataset.n = n;
    const s = {n, node, cuts: book.cuts[n]};
    sheets.set(n, s);
    fit(s);
  }
  root.replaceChildren(...[...sheets.values()].map(s => s.node));
  const w = width();
  root.style.setProperty('--w', w + 'px');
  showZoom(w);
}

function show() {
  if (mode === 'scroll') viewer.scrollTop += sheets.get(page).node.getBoundingClientRect().top - viewer.getBoundingClientRect().top - 12;
  else viewer.scrollTop = 0;
  pinned = viewer.scrollTop; // cuộn do lệnh, không phải do người đọc: giữ đúng số trang vừa chọn
  for (const s of sheets.values()) observer.observe(s.node);
  settle(0);
}

export const view = {
  init(h) { hooks = h; },
  get page() { return page; },
  get mode() { return mode; },
  get generation() { return gen; },
  data: n => sheets.get(n)?.data || null,
  get hiding() { return hiding; },
  /* Dòng thuộc phần Giản thể đang ẩn: không gửi kèm cho Gemini. */
  hides: line => line.cut !== undefined && hiding,
  setHiding(on) {
    hiding = on;
    localStorage.simp = on ? 'hide' : 'show';
    opened.clear();
    if (sheets.size) { reshape(() => sheets.forEach(redraw)); status(); }
  },

  async open(b, at) {
    clear();
    const mine = gen;
    if (book !== b) opened.clear();
    book = b;
    b.cuts ??= {};
    b.ratios ??= await api(`/books/${b.id}/ratios`);
    if (mine !== gen) return;
    page = Math.min(Math.max(1, at || 1), b.pages);
    build();
    setPage(page);
    show();
  },
  go(n) {
    if (!book?.ratios || !sheets.size) return;
    page = Math.min(Math.max(1, Math.round(+n) || page), book.pages);
    if (mode === 'page') build();
    setPage(page);
    show();
  },
  setMode(m) {
    mode = localStorage.mode = m;
    if (sheets.size) { build(); show(); }
  },
  /* Sau khi sửa chữ: thay chữ của trang n; all = các trang khác cũng có thể đổi. */
  update(n, data, all) {
    const s = sheets.get(n);
    if (s?.img) take(s, data);
    if (all) for (const o of sheets.values()) if (o.n !== n && o.data) loadText(o);
  },
};

viewer.addEventListener('scroll', () => { frame ||= requestAnimationFrame(follow); settle(); }, {passive: true});
viewer.addEventListener('wheel', e => {
  if (!e.ctrlKey || !sheets.size) return;
  e.preventDefault(); // Ctrl + lăn chuột: phóng to trang sách, không phóng cả giao diện
  const delta = e.deltaMode ? e.deltaY * 33 : e.deltaY;
  setZoom(width() / BASE * Math.exp(-Math.max(-100, Math.min(100, delta)) * .0015), e.clientX, e.clientY);
}, {passive: false});
new ResizeObserver(() => { if (sheets.size && typeof zoom === 'string') layout(); }).observe(viewer);
const step = k => () => setZoom(Math.round(width() / BASE * k * 20) / 20);
$('zoomin').onclick = step(1.2);
$('zoomout').onclick = step(1 / 1.2);
$('zoom').onchange = e => setZoom(isNaN(+e.target.value) ? e.target.value : +e.target.value);

/* Thanh kéo đổi độ rộng khung bên phải. */
const bar = $('splitter'), DEFAULT = 400;
function setSide(px) {
  const max = Math.max(280, innerWidth - 320), w = Math.round(Math.min(max, Math.max(280, px)));
  document.body.style.setProperty('--side', w + 'px');
  bar.setAttribute('aria-valuenow', w); bar.setAttribute('aria-valuemax', max);
  return w;
}
const side = () => $('side').getBoundingClientRect().width;
const keep = px => { localStorage.side = setSide(px); };
setSide(+localStorage.side || DEFAULT);
bar.onpointerdown = e => {
  if (e.button) return;
  const from = e.clientX, w = side();
  e.preventDefault();
  bar.setPointerCapture(e.pointerId);
  document.body.classList.add('dragging');
  bar.onpointermove = m => setSide(w + from - m.clientX);
  bar.onlostpointercapture = () => { bar.onpointermove = bar.onlostpointercapture = null; document.body.classList.remove('dragging'); keep(side()); };
};
bar.ondblclick = () => keep(DEFAULT);
bar.onkeydown = e => {
  const d = {ArrowLeft: 20, ArrowRight: -20}[e.key];
  if (d) { e.preventDefault(); e.stopPropagation(); keep(side() + d); }
};
addEventListener('resize', () => setSide(+localStorage.side || DEFAULT));
