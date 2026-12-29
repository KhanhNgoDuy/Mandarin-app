import {$, api, el, guard} from './common.js';
import {speaker} from './speech.js';
import {mask, maskAll, practice} from './write.js';
export async function refreshDue() {
  const r = await api('/review');
  $('due').textContent = r.cards.length || '';
  return r;
}
export async function showReview(openBook) {
  const r = await refreshDue(), v = r.cards[0];
  if (!v) return $('review').replaceChildren(el('p', {className: 'hint', textContent: r.next
    ? 'Hết từ cần ôn. Lần tới: ' + new Date(r.next * 1000).toLocaleString('vi-VN') : 'Chưa có từ nào để ôn. Hãy lưu từ khi đọc.'}));
  const grade = g => guard(async () => { await api('/review/' + v.id, 'POST', {grade: g}); await showReview(openBook); });
  const writing = localStorage.review === 'write';
  const kind = el('select', {'aria-label': 'Kiểu ôn', onchange: guard(async () => { localStorage.review = kind.value; await showReview(openBook); })},
    el('option', {value: 'read', textContent: 'Nhìn chữ, nhớ nghĩa'}), el('option', {value: 'write', textContent: 'Nhìn nghĩa, viết chữ'}));
  kind.value = writing ? 'write' : 'read';
  const back = el('div', {hidden: true}, writing ? el('div', {className: 'big han', textContent: v.word}) : '', el('div', {className: 'py'}, v.pinyin + ' ', speaker(v.word)), el('div', {className: 'hv', textContent: v.hanviet}),
    el('p', {textContent: v.meaning}), v.book ? el('button', {className: 'link', textContent: `Mở ${v.title} tr.${v.page}`, onclick: guard(() => openBook(v.book, v.page))}) : '',
    el('div', {className: 'grades'}, ...[['again', 'Quên'], ['hard', 'Khó'], ['good', 'Được'], ['easy', 'Dễ']].map(([g, t]) => el('button', {textContent: t, onclick: grade(g)}))));
  const front = writing
    ? [el('div', {className: 'py', textContent: v.pinyin}), el('div', {className: 'hv', textContent: v.hanviet}), el('p', {textContent: maskAll(v.meaning)}),
      el('p', {className: 'han', textContent: mask(v.sentence, v.word)}),
      el('button', {className: 'primary', textContent: 'Viết chữ', onclick: guard(() => practice(v, {mode: 'memory', onGrade: g => grade(g)()}))}), ' ']
    : [el('div', {className: 'big han', textContent: v.word}), el('p', {className: 'han', textContent: v.sentence})];
  const show = el('button', {className: writing ? '' : 'primary', textContent: 'Xem đáp án', onclick: () => { back.hidden = false; show.hidden = true; }});
  const card = el('div', {className: 'card'}, el('div', {className: 'hint', textContent: `Còn ${r.cards.length} từ`}),
    ...front, show, back);
  $('review').replaceChildren(kind, card);
}
