import {$, api, el, guard} from './common.js';
import {speaker} from './speech.js';

/* Hộp luyện viết: xem từng nét, viết theo mẫu mờ, viết từ trí nhớ (che chữ). Chấm nét bằng Hanzi Writer. */
const HAN = /[\u3400-\u9fff\uf900-\ufaff]/;
const MODES = [['watch', 'Xem cách viết'], ['trace', 'Viết theo'], ['memory', 'Viết từ trí nhớ']];
const LEVELS = [['1.5', 'Dễ tính'], ['1.1', 'Vừa'], ['0.8', 'Khắt khe']];
const GRADES = [['again', 'Quên'], ['hard', 'Khó'], ['good', 'Được'], ['easy', 'Dễ']];
const HINT_AFTER = 3, SIZE = 300;
const box = $('writebox');
let session = 0; // bỏ mọi phản hồi của lần mở trước

/* Che chữ đang luyện. Trong nghĩa thì che mọi chữ Hán, vì có thể nhắc lại chính chữ đó. */
export const mask = (text, word) => [...(text || '')].map(c => word.includes(c) && HAN.test(c) ? '○' : c).join('');
export const maskAll = text => (text || '').replace(new RegExp(HAN, 'g'), '○');

/* Gợi ý mức cho flashcard từ số nét sai và số lần phải gợi ý. */
export function suggest(strokes, wrong, hints) {
  if (!wrong && !hints) return 'easy';
  if (hints > strokes / 4) return 'again';
  return hints || wrong > strokes / 5 ? 'hard' : 'good';
}

/* w: {word, pinyin, hanviet, meaning, sentence}; onGrade(mức) chỉ có khi mở từ flashcard;
   onNext: còn từ kế tiếp khi luyện cả danh sách; onDone(kết quả) lúc viết xong; onClose lúc đóng hộp. */
export async function practice(w, {mode = 'watch', title = 'Luyện viết', onGrade, onNext, onDone, onClose} = {}) {
  const mine = ++session;
  const all = [...w.word], data = {};
  await Promise.all([...new Set(all.filter(c => HAN.test(c)))].map(async c => {
    try { data[c] = await api('/strokes/' + encodeURIComponent(c)); } catch (e) { data[c] = {error: e.message}; }
  }));
  if (mine !== session) return;
  const chars = all.filter(c => data[c]?.strokes);
  const missing = [...new Set(all.filter(c => data[c]?.error))];
  let at = 0, done = [], stats, writer = null, stroke = 0, slow = false, finished = false;
  const word = el('div', {className: 'writeword han'}), info = el('div'), note = el('p', {className: 'writenote', role: 'status'});
  const pad = el('div', {className: 'pad'}), tools = el('div', {className: 'row center'}), end = el('div');
  const tabs = el('div', {className: 'row center'}, ...(onGrade ? [] : MODES).map(([m, t]) => {
    const b = el('button', {textContent: t, onclick: () => { mode = m; restart(0); }});
    b.dataset.m = m;
    return b;
  }));
  const hidden = () => mode === 'memory' && !finished;

  function header() {
    let k = -1;
    word.replaceChildren(...all.map(c => {
      const mineToWrite = !!data[c]?.strokes, i = mineToWrite ? ++k : -1;
      const b = el('button', {textContent: hidden() && mineToWrite && !done[i] ? '○' : c, className: i === at && !finished ? 'on' : '', disabled: !mineToWrite || hidden()});
      b.onclick = () => restart(i);
      return b;
    }));
    info.replaceChildren(el('span', {className: 'py', textContent: w.pinyin || ''}), w.pinyin && w.hanviet ? ' · ' : '', el('span', {className: 'hv', textContent: w.hanviet || ''}), ' ', speaker(w.word),
      el('div', {textContent: hidden() ? maskAll(w.meaning) : w.meaning || ''}),
      w.sentence ? el('div', {className: 'han hint', textContent: hidden() ? mask(w.sentence, w.word) : w.sentence}) : '');
    for (const b of tabs.children) b.setAttribute('aria-pressed', b.dataset.m === mode);
  }

  function restart(i) {
    at = i; done = []; finished = false;
    stats = {strokes: 0, wrong: 0, hints: 0};
    open();
  }

  /* Dựng ô viết cho chữ thứ `at`. */
  function open() {
    writer?.cancelQuiz();
    writer?.pauseAnimation();
    const c = chars[at], total = data[c].strokes.length;
    stroke = 0;
    header();
    end.replaceChildren();
    pad.replaceChildren();
    const me = writer = HanziWriter.create(pad, c, {
      width: SIZE, height: SIZE, padding: 14, showCharacter: false, showOutline: mode !== 'memory',
      strokeColor: '#1f2a2e', outlineColor: '#d3dbdc', drawingColor: '#1c6b62', highlightColor: '#e0a100', drawingWidth: 14,
      strokeAnimationSpeed: slow ? .5 : 1, delayBetweenStrokes: slow ? 700 : 250, charDataLoader: () => data[c],
    });
    const current = () => mine === session && me === writer;
    if (mode === 'watch') {
      note.textContent = `${total} nét`;
      const speed = el('input', {type: 'checkbox', checked: slow, onchange: () => { slow = speed.checked; open(); }});
      tools.replaceChildren(el('button', {textContent: 'Chạy lại', onclick: open}), el('label', {}, speed, ' Chậm'));
      me.animateCharacter();
      return;
    }
    const level = el('select', {'aria-label': 'Độ khắt khe khi chấm', onchange: () => { localStorage.leniency = level.value; restart(mode === 'memory' ? 0 : at); }},
      ...LEVELS.map(([v, t]) => el('option', {value: v, textContent: 'Chấm: ' + t})));
    level.value = LEVELS.some(l => l[0] === localStorage.leniency) ? localStorage.leniency : '1.1';
    let hinted = -1;
    const hint = () => { if (hinted !== stroke) { hinted = stroke; stats.hints++; } };
    const progress = extra => { note.textContent = `Nét ${Math.min(stroke + 1, total)}/${total}${extra ? ' · ' + extra : ''}`; };
    tools.replaceChildren(
      el('button', {textContent: 'Gợi ý nét', onclick: () => { hint(); me.highlightStroke(stroke); progress('đã gợi ý'); }}),
      el('button', {textContent: 'Viết lại', onclick: () => restart(mode === 'memory' ? 0 : at)}), level);
    if (onNext) tools.append(el('button', {textContent: 'Bỏ qua', onclick: onNext}));
    progress();
    me.quiz({
      leniency: +level.value, showHintAfterMisses: HINT_AFTER,
      onMistake(s) {
        if (!current()) return;
        stats.wrong++;
        if (s.mistakesOnStroke >= HINT_AFTER) hint();
        progress(s.isBackwards ? 'ngược chiều, viết lại' : s.mistakesOnStroke >= HINT_AFTER ? 'xem nét gợi ý màu vàng' : 'chưa đúng nét này, viết lại');
      },
      onCorrectStroke(s) { if (!current()) return; stroke = s.strokeNum + 1; stats.strokes++; if (stroke < total) progress('đúng'); },
      onComplete() {
        if (!current()) return;
        done[at] = true;
        if (at + 1 < chars.length) {
          note.textContent = 'Xong chữ này';
          header();
          setTimeout(() => { if (current()) { at++; open(); } }, 900);
        } else finish();
      },
    });
  }

  const next = text => el('button', {className: 'primary', textContent: text, onclick: onNext});

  function finish() {
    finished = true;
    header();
    onDone?.(stats);
    tools.replaceChildren(el('button', {textContent: 'Viết lại', onclick: () => restart(0)}));
    note.textContent = stats.wrong || stats.hints ? `Xong: ${stats.wrong} lần sai, ${stats.hints} nét phải gợi ý` : 'Xong, không sai nét nào!';
    if (onNext) {
      end.replaceChildren(next('Từ tiếp theo'));
      end.firstChild.focus();
    }
    if (onGrade) {
      const best = suggest(stats.strokes, stats.wrong, stats.hints);
      end.replaceChildren(el('div', {className: 'grades'}, ...GRADES.map(([g, t]) => el('button', {textContent: t, className: g === best ? 'primary' : '',
        onclick: guard(async () => { box.close(); await onGrade(g); })}))), el('p', {className: 'hint', textContent: 'Mức tô màu là gợi ý theo kết quả viết.'}));
      end.querySelector('.primary').focus();
    }
  }

  box.onclose = () => { if (mine === session) session++; writer?.cancelQuiz(); box.replaceChildren(); onClose?.(); };
  box.replaceChildren(el('div', {className: 'writehead'}, el('h2', {textContent: title}), el('button', {textContent: 'Đóng', onclick: () => box.close()})),
    tabs, word, info,
    ...(chars.length ? [pad, note, tools, end] : []),
    missing.length ? el('p', {className: 'hint', textContent: data[missing[0]].error.startsWith('Chưa có') ? `Chưa có dữ liệu nét của: ${missing.join(' ')}` : data[missing[0]].error}) : '',
    el('p', {className: 'hint small'}, 'Thứ tự nét ở vài chữ có thể khác chuẩn Đài Loan. Đối chiếu tại ',
      el('a', {href: 'https://stroke-order.learningweb.moe.edu.tw/', target: '_blank', rel: 'noopener noreferrer', textContent: 'trang nét bút của Bộ Giáo dục Đài Loan'}), '.'));
  if (!chars.length) { finished = true; mode = 'watch'; header(); if (onNext) box.append(next('Từ tiếp theo')); } else restart(0);
  if (!box.open) box.showModal();
}
