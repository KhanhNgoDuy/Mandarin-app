import {$, api, el, guard, say, showTab} from './common.js';
import {gemini} from './gemini.js';
import {initChat, pageChanged, setPicked, showChat, translateBox} from './chat.js';
import {view} from './pages.js';
import {initSearch} from './search.js';
import {openSettings} from './settings.js';
import {openShare} from './share.js';
import {showVocab} from './vocab.js';
import {refreshDue, showReview} from './review.js';
import {practice} from './write.js';
import {showDrill} from './drill.js';
import {setBook} from './player.js';
import {speaker, speakers} from './speech.js';

let books = [], book = null;
const HAN = /[\u3400-\u9fff\uf900-\ufaff]/, END = /[。？！?!]/;

async function loadBooks(selectId) {
  books = await api('/books');
  $('book').replaceChildren(...books.map(b => el('option', {value: b.id, textContent: b.title})));
  $('empty').hidden = books.length > 0;
  $('sheets').hidden = !books.length;
  if (books.length) {
    const b = books.find(x => x.id === +(selectId || localStorage.book)) || books[0];
    await openBook(b.id, b.last_page);
  }
}

export async function openBook(id, at) {
  book = books.find(b => b.id === +id);
  if (!book) return say('Sách này không còn trong danh sách');
  $('book').value = localStorage.book = book.id;
  $('total').textContent = ' / ' + book.pages;
  $('page').max = book.pages;
  if (!$('vocab').hidden) guard(showVocab)(openBook, book);
  if (!$('drill').hidden) guard(showDrill)(openBook, book);
  guard(setBook)(book, () => openBook(book.id, view.page));
  await view.open(book, at || book.last_page);
  watchScan();
}

const lineText = l => l.chars.map(c => c.c).join('');
const textAround = (data, from, to) => data ? data.lines.slice(Math.max(0, from), to).filter(l => !view.hides(l)).map(lineText).join('\n').slice(0, 8000) : '';

/* Câu chứa một chữ: cắt theo 。？！, nối sang dòng trên/dưới nếu cùng đoạn. */
function sentenceAt(L, li, ci) {
  const box = l => { const a = l.chars[0], b = l.chars.at(-1); return {x0: a.x, x1: b.x + b.w, y0: a.y, y1: a.y + a.h}; };
  const near = (a, b) => {
    const p = box(a), q = box(b), h = p.y1 - p.y0;
    return q.y0 - p.y1 < h * 1.1 && q.y0 > p.y0 + h * .5 && Math.min(p.x1, q.x1) > Math.max(p.x0, q.x0) &&
      HAN.test(lineText(b)) && Math.abs((q.y1 - q.y0) / h - 1) < .4;
  };
  const speaker = l => /^[\u3400-\u9fff]{1,5}[：:]/.test(lineText(l));
  const cs = L[li].chars.map(c => c.c);
  let a = ci, b = ci, before = '', after = '';
  while (a > 0 && !END.test(cs[a - 1])) a--;
  while (b < cs.length - 1 && !END.test(cs[b])) b++;
  if (a === 0 && li && !speaker(L[li]) && near(L[li - 1], L[li])) before = lineText(L[li - 1]).split(END).pop();
  if (!END.test(cs[b]) && L[li + 1] && !speaker(L[li + 1]) && near(L[li], L[li + 1])) after = lineText(L[li + 1]).match(/^[^。？！?!]*[。？！?!]?/)[0];
  return (before + cs.slice(a, b + 1).join('') + after).replace(/^[\u3400-\u9fff]{1,5}[：:]/, '').trim();
}

// Từ đứng một mình (không có câu bao quanh) thì từ điển là đủ.
const lastWord = r => r.kind === 'word' ? r.text : null;

/* p: trang chứa chữ; target {l, i}: vị trí trên trang, chỉ có khi bấm thẳng vào trang. */
async function look(text, sentence, p, target) {
  if (!HAN.test(text)) return;
  showTab('lookup');
  const r = await api('/lookup', 'POST', {text});
  setPicked(r.text);
  const out = [], full = r.kind === 'word' ? sentence : r.text;
  // Dịch chỉ gửi câu và vài dòng xung quanh, không gửi cả trang.
  const translation = full && full !== lastWord(r) ? translateBox(full, target ? textAround(view.data(p), target.l - 3, target.l + 5) : '', p) : '';
  if (r.kind === 'word') {
    out.push(el('div', {className: 'big han', textContent: r.text}));
    // Luyện dạng Phồn thể, kể cả khi tra từ một chữ Giản thể.
    const e0 = r.entries[0], w = {word: e0?.trad || r.text, pinyin: e0?.pinyin, hanviet: e0?.hanviet, meaning: e0?.defs.slice(0, 4).join('; '), sentence};
    out.push(el('div', {className: 'row'}, el('button', {textContent: 'Xem cách viết', onclick: guard(() => practice(w))}),
      el('button', {textContent: 'Viết từ trí nhớ', onclick: guard(() => practice(w, {mode: 'memory'}))})),
      el('div', {className: 'row'}, ...speakers(w.word)));
    if (new Set(r.entries.map(e => e.pinyin.toLowerCase())).size > 1) out.push(el('p', {className: 'hint', textContent: 'Từ này có nhiều âm; giọng máy tự chọn một âm khi đọc.'}));
    if (full && full !== r.text) out.push(el('p', {className: 'han-text'}, speaker(full), ' ', full));
    if (!r.entries.length) out.push(el('p', {className: 'hint', textContent: 'Từ điển không có chữ này.'}));
    r.entries.forEach(e => out.push(el('div', {className: 'entry'},
      el('div', {}, el('span', {className: 'py', textContent: e.pinyin}), ' · ', el('span', {className: 'hv', textContent: e.hanviet || '(không rõ Hán Việt)'}),
        e.trad !== r.text ? el('span', {className: 'han', textContent: `  (Phồn thể: ${e.trad})`}) : ''),
      el('ol', {}, ...e.defs.map(d => el('li', {textContent: d}))),
      saveButton(r.text, e, sentence, p))));
    out.push(translation);
    if (r.chars.length) out.push(el('table', {}, ...r.chars.map(c => el('tr', {},
      el('td', {}, link(c.text, sentence, p)), el('td', {}, el('b', {textContent: c.hanviet}), el('small', {textContent: c.defs.join('; ')}))))));
  } else {
    out.push(el('div', {className: 'han', style: 'font-size:20px', textContent: r.text}), el('div', {className: 'row'}, ...speakers(r.text)), translation,
      el('p', {className: 'hint', textContent: 'Ghép nghĩa từng từ, không phải bản dịch cả câu. Bấm vào từ để xem đủ nghĩa.'}));
    const hv = r.tokens.map(t => t.entries[0]?.hanviet.split('/')[0] || t.text).join(' ');
    out.push(el('p', {}, el('b', {textContent: 'Hán Việt: '}), hv));
    out.push(el('table', {}, ...r.tokens.filter(t => t.han).map(t => el('tr', {},
      el('td', {}, link(t.text, sentence, p)),
      el('td', {}, el('span', {className: 'py', textContent: t.entries[0]?.pinyin || ''}), ' · ', el('span', {className: 'hv', textContent: t.entries[0]?.hanviet || '?'}),
        el('small', {textContent: t.entries[0]?.defs.slice(0, 3).join('; ') || 'Không có trong từ điển'}))))));
  }
  if (target && view.data(p)) out.push(fixBox(p, target));
  out.push(gemini(r.text, sentence || r.text));
  $('found').replaceChildren(...out.filter(Boolean));
  $('lookup').scrollTop = 0;
}

const link = (text, sentence, p) => el('button', {className: 'han link', textContent: text, onclick: guard(() => look(text, sentence, p))});

function saveButton(word, e, sentence, p) {
  const from = p ? book.id : null; // từ tự gõ thì không gắn với trang nào
  const b = el('button', {textContent: '＋ Lưu vào sổ từ'});
  b.onclick = guard(async () => {
    await api('/vocab', 'POST', {word, pinyin: e.pinyin, hanviet: e.hanviet, meaning: e.defs.slice(0, 4).join('; '), sentence: sentence || '', book: from, page: p || null});
    b.textContent = '✓ Đã lưu'; b.disabled = true; refreshDue();
  });
  return b;
}

/* Sửa chữ nhận sai: một chữ (kèm gợi ý) hoặc cả dòng. */
function fixBox(p, {l, i}) {
  const line = view.data(p).lines[l], c = line.chars[i], at = {x: c.x + c.w / 2, y: c.y + c.h / 2};
  const url = `/books/${book.id}/pages/${p}/`, from = book.id;
  const everywhere = el('input', {type: 'checkbox'});
  const send = (kind, text) => guard(async () => {
    const d = await api(url + 'fix', 'POST', {kind, text, ...at, everywhere: kind === 'char' && everywhere.checked});
    if (from !== book.id) return;
    view.update(p, d, everywhere.checked); say('Đã sửa'); $('found').replaceChildren(el('p', {className: 'hint', textContent: 'Đã sửa. Bấm vào chữ để tra lại.'}));
  });
  const one = el('input', {maxLength: 1, size: 3, className: 'han', 'aria-label': 'Chữ đúng'});
  const whole = el('input', {className: 'fixinput', value: lineText(line), 'aria-label': 'Cả dòng'});
  const touched = line.chars.some(x => x.fixed);
  return el('details', {className: 'box', open: c.flag},
    el('summary', {textContent: c.flag ? `Chữ 「${c.c}」 có thể bị nhận sai` : `Chữ 「${c.c}」 bị nhận sai? Sửa ở đây`}),
    el('div', {className: 'row'}, c.flag ? el('button', {textContent: `「${c.c}」 đúng rồi`, onclick: send('char', c.c)}) : '',
      ...c.alts.map(a => el('button', {className: 'alt', textContent: a, onclick: send('char', a)})),
      one, el('button', {textContent: 'Sửa chữ', onclick: () => one.value.trim() ? send('char', one.value.trim())() : one.focus()})),
    c.g ? el('label', {}, everywhere, ' Sửa mọi chỗ trong sách có cùng hình chữ này') : '',
    el('p', {}, 'Hoặc sửa cả dòng:'), whole,
    el('div', {className: 'row'}, el('button', {textContent: 'Lưu dòng', onclick: () => whole.value.trim() && send('line', whole.value)()}),
      touched || c.g ? el('button', {textContent: 'Bỏ các sửa đổi của dòng', onclick: guard(async () => {
        const d = await api(url + 'undo', 'POST', {x0: Math.min(...line.chars.map(q => q.x)), x1: Math.max(...line.chars.map(q => q.x + q.w)),
          y0: Math.min(...line.chars.map(q => q.y)), y1: Math.max(...line.chars.map(q => q.y + q.h)), glyphs: c.g ? [c.g] : []});
        if (from === book.id) { view.update(p, d, true); say('Đã khôi phục'); }
      })}) : ''));
}

$('sheets').addEventListener('mouseup', guard(async ev => {
  document.querySelectorAll('.layer .word').forEach(s => s.classList.remove('word'));
  const sel = getSelection(), hit = ev.target.closest('.c');
  const place = s => ({p: +s.closest('.sheet').dataset.n, l: +s.dataset.l, i: +s.dataset.i});
  if (!sel.isCollapsed) {
    const range = sel.getRangeAt(0);
    const spans = [...document.querySelectorAll('.layer .c')].filter(s => range.intersectsNode(s) &&
      !(s.contains(range.startContainer) && range.startOffset >= s.textContent.length) && !(s.contains(range.endContainer) && range.endOffset === 0));
    if (!spans.length) return;
    const {p, l, i} = place(spans[0]);
    return look(spans.map(s => s.textContent).join(''), sentenceAt(view.data(p).lines, l, i), p, {l, i});
  }
  if (!hit) return;
  const {p, l, i} = place(hit), lines = view.data(p).lines, line = lines[l];
  const [a, b] = line.words.find(([a, b]) => a <= i && i < b) || [i, i + 1];
  if (!HAN.test(line.chars[i].c)) return;
  for (const s of hit.parentNode.children) if (+s.dataset.i >= a && +s.dataset.i < b) s.classList.add('word');
  await look(line.chars.slice(a, b).map(c => c.c).join(''), sentenceAt(lines, l, i), p, {l, i});
}));

let scanTimer;
async function watchScan() {
  clearTimeout(scanTimer);
  const b = book;
  if (!b) return;
  const p = await api(`/books/${b.id}/scan`).catch(() => null);
  if (!p || b !== book) return;
  const left = b.pages - p.done;
  $('scan').disabled = !left;
  $('scan').textContent = !left ? 'Đã quét cả sách' : p.scanning ? `Dừng quét (${p.done}/${b.pages})` : `Quét cả sách (${p.done}/${b.pages})`;
  $('scan').dataset.running = p.scanning ? '1' : '';
  if (p.pending) scanTimer = setTimeout(watchScan, 2000);
}

async function add(paths, open) {
  say('Đang thêm sách…');
  const r = await api('/books', 'POST', {paths});
  await loadBooks(open ? r.added[0] : undefined);
  say(`Đã thêm ${r.added.length} sách` + (r.skipped.length ? `, bỏ qua ${r.skipped.length}: ${r.skipped[0]}` : ''));
}
const pick = kind => guard(async () => {
  say(`Chọn ${kind === 'files' ? 'file PDF' : 'thư mục'} trong cửa sổ vừa mở…`);
  const {paths} = await api('/pick/' + kind, 'POST');
  paths.length ? await add(paths, kind === 'files') : say('');
});

$('settings').onclick = guard(openSettings);
initSearch(text => look(text, ''));
$('share').onclick = () => openShare(async () => { await loadBooks(); await refreshDue(); });
$('addfile').onclick = $('addfile2').onclick = pick('files');
$('addfolder').onclick = $('addfolder2').onclick = pick('folder');
$('pathform').onsubmit = guard(async e => { e.preventDefault(); const p = $('path').value.trim(); if (p) await add([p], true); });
$('book').onchange = guard(e => openBook(e.target.value));
$('page').onchange = e => view.go(e.target.value);
$('prev').onclick = () => view.go(view.page - 1);
$('next').onclick = () => view.go(view.page + 1);
const showMode = () => $('mode').setAttribute('aria-pressed', view.mode === 'scroll');
$('mode').onclick = () => { view.setMode(view.mode === 'scroll' ? 'page' : 'scroll'); showMode(); };
showMode();
const showSimp = () => $('simp').setAttribute('aria-pressed', view.hiding);
$('simp').onclick = () => { view.setHiding(!view.hiding); showSimp(); };
showSimp();
$('scan').onclick = guard(async () => { await api(`/books/${book.id}/scan`, $('scan').dataset.running ? 'DELETE' : 'POST'); watchScan(); });
document.addEventListener('keydown', e => {
  if (document.querySelector('dialog[open]') || e.target.closest('input,textarea,select') || e.ctrlKey || e.altKey || e.metaKey) return;
  if (e.key === 'ArrowLeft') view.go(view.page - 1);
  if (e.key === 'ArrowRight') view.go(view.page + 1);
});
document.querySelectorAll('nav button').forEach(b => b.onclick = guard(() => {
  showTab(b.dataset.tab);
  if (b.dataset.tab === 'chat') return showChat();
  if (b.dataset.tab === 'vocab') return showVocab(openBook, book);
  if (b.dataset.tab === 'drill') return showDrill(openBook, book);
  if (b.dataset.tab === 'review') return showReview(openBook);
}));
$('found').replaceChildren(el('p', {className: 'hint', textContent: 'Bấm vào một chữ để tra cả từ, hoặc bôi đen một cụm hay một câu trên trang. Từ không có trong sách thì gõ vào ô phía trên.'}));
initChat({openBook, where: () => ({book: book?.id, page: book ? view.page : null, pageText: book ? textAround(view.data(view.page), 0, Infinity) : ''})});
view.init({
  onPage(n) {
    $('page').value = n;
    $('prev').disabled = n === 1;
    $('next').disabled = n === book.pages;
    pageChanged(n);
  },
  onText: watchScan,
});
guard(loadBooks)();
guard(refreshDue)();
