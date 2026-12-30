import {$, api, el, guard} from './common.js';
import {speaker} from './speech.js';
import {mask, maskAll, practice} from './write.js';
/* Các từ đã ôn trong vòng này, để mỗi từ chỉ hiện một lần rồi mới quay lại từ đầu. */
const seen = new Set();
export async function refreshDue() {
  const r = await api('/review');
  $('due').textContent = r.cards.length || '';
  return r;
}
export async function showReview(openBook) {
  const r = await refreshDue(), extra = r.extra.filter(c => !seen.has(c.id)), more = !r.cards.length, v = r.cards[0] || extra[0];
  if (!v) return $('review').replaceChildren(el('p', {className: 'hint', textContent: r.next
    ? 'Đã ôn hết mọi từ một vòng. Từ đến hạn tiếp theo: ' + new Date(r.next * 1000).toLocaleString('vi-VN') : 'Chưa có từ nào để ôn. Hãy lưu từ khi đọc.'}),
    r.next ? el('button', {className: 'primary', textContent: 'Ôn vòng nữa', onclick: guard(() => { seen.clear(); return showReview(openBook); })}) : '');
  const grade = g => guard(async () => { await api('/review/' + v.id, 'POST', {grade: g}); seen.add(v.id); await showReview(openBook); });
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
  const card = el('div', {className: 'card'}, el('div', {className: 'hint', textContent: more ? `Ôn thêm · còn ${extra.length} từ, khó trước` : `Đến hạn · còn ${r.cards.length} từ`}),
    more ? el('div', {className: 'hint small', textContent: `Được / Dễ không đổi lịch ôn. Khó: lần sau hiện sớm hơn. Quên: ôn lại sau ${r.again} phút.`}) : '',
    ...front, show, back);
  $('review').replaceChildren(kind, card);
}
