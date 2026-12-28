import {$, api, el, guard} from './common.js';
import {refreshDue} from './review.js';
export async function showVocab(openBook) {
  const words = await api('/vocab');
  $('vocab').replaceChildren(
    el('div', {className: 'row'}, el('b', {textContent: `${words.length} từ`}),
      words.length ? el('a', {href: '/api/vocab.csv', textContent: 'Xuất CSV cho Anki'}) : ''),
    words.length ? el('table', {}, ...words.map(v => el('tr', {},
      el('td', {}, el('span', {className: 'han', textContent: v.word})),
      el('td', {}, el('span', {className: 'py', textContent: v.pinyin}), ' · ', el('span', {className: 'hv', textContent: v.hanviet}), el('div', {textContent: v.meaning}),
        el('small', {className: 'hint', textContent: v.sentence}),
        v.title ? el('button', {className: 'link', textContent: `${v.title} tr.${v.page}`, onclick: guard(() => openBook(v.book, v.page))}) : '',
        el('button', {className: 'link', textContent: 'Xoá', onclick: guard(async () => {
          if (!confirm(`Xoá 「${v.word}」 khỏi sổ từ?`)) return;
          await api('/vocab/' + v.id, 'DELETE'); await showVocab(openBook); refreshDue();
        })})))))
      : el('p', {className: 'hint', textContent: 'Chưa có từ nào. Tra một từ rồi bấm “Lưu vào sổ từ”.'}));
}
