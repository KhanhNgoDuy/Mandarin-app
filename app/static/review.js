import {$, api, el, guard} from './common.js';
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
  const back = el('div', {hidden: true}, el('div', {className: 'py', textContent: v.pinyin}), el('div', {className: 'hv', textContent: v.hanviet}),
    el('p', {textContent: v.meaning}), v.book ? el('button', {className: 'link', textContent: `Mở ${v.title} tr.${v.page}`, onclick: guard(() => openBook(v.book, v.page))}) : '',
    el('div', {className: 'grades'}, ...[['again', 'Quên'], ['hard', 'Khó'], ['good', 'Được'], ['easy', 'Dễ']].map(([g, t]) => el('button', {textContent: t, onclick: grade(g)}))));
  const show = el('button', {className: 'primary', textContent: 'Xem đáp án', onclick: () => { back.hidden = false; show.hidden = true; }});
  $('review').replaceChildren(el('div', {className: 'card'}, el('div', {className: 'hint', textContent: `Còn ${r.cards.length} từ`}),
    el('div', {className: 'big han', textContent: v.word}), el('p', {className: 'han', textContent: v.sentence}), show, back));
}
