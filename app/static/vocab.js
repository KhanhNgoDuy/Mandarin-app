import {$, api, el, guard} from './common.js';
import {speaker} from './speech.js';
import {refreshDue} from './review.js';
let latest = 0;
/* Lọc "chỉ từ trong sách đang mở"; Sổ từ và Luyện viết dùng chung lựa chọn này. */
export function bookFilter(all, book, redraw) {
  const only = !!book && localStorage.vocabHere === '1';
  const here = el('input', {type: 'checkbox', checked: only, onchange: guard(() => { localStorage.vocabHere = here.checked ? '1' : ''; return redraw(); })});
  return {only, words: only ? all.filter(v => v.book === book.id) : all,
    control: book && all.length ? el('label', {className: 'line'}, here, ` Chỉ từ trong sách đang mở (${book.title})`) : ''};
}
export async function showVocab(openBook, book) {
  const mine = ++latest, all = await api('/vocab');
  if (mine !== latest) return;
  const {words, only, control} = bookFilter(all, book, () => showVocab(openBook, book));
  $('vocab').replaceChildren(
    el('div', {className: 'row'}, el('b', {textContent: only ? `${words.length}/${all.length} từ` : `${words.length} từ`}),
      words.length ? el('a', {href: '/api/vocab.csv' + (only ? '?book=' + book.id : ''), textContent: 'Xuất CSV cho Anki'}) : ''),
    control,
    words.length ? el('table', {}, ...words.map(v => el('tr', {},
      el('td', {}, el('span', {className: 'han', textContent: v.word}), el('div', {}, speaker(v.word))),
      el('td', {}, el('span', {className: 'py', textContent: v.pinyin}), ' · ', el('span', {className: 'hv', textContent: v.hanviet}), el('div', {textContent: v.meaning}),
        el('small', {className: 'hint', textContent: v.sentence}),
        v.title ? el('button', {className: 'link', textContent: `${v.title} tr.${v.page}`, onclick: guard(() => openBook(v.book, v.page))}) : '',
        el('button', {className: 'link', textContent: 'Xoá', onclick: guard(async () => {
          if (!confirm(`Xoá 「${v.word}」 khỏi sổ từ?`)) return;
          await api('/vocab/' + v.id, 'DELETE'); await showVocab(openBook, book); refreshDue();
        })})))))
      : el('p', {className: 'hint', textContent: only && all.length ? 'Chưa lưu từ nào từ sách này.' : 'Chưa có từ nào. Tra một từ rồi bấm “Lưu vào sổ từ”.'}));
}
