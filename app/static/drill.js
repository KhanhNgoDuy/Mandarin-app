import {$, api, el, guard} from './common.js';
import {bookFilter} from './vocab.js';
import {mask, maskAll, practice} from './write.js';

/* Tab Luyện viết: các từ đã lưu, mặc định giấu chữ Hán, để không nhìn thấy đáp án trước khi viết. */
let latest = 0;
const results = new Map(); // kết quả trong lần mở app này
const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

export async function showDrill(openBook, book) {
  const mine = ++latest, all = await api('/vocab');
  if (mine !== latest) return;
  const again = () => showDrill(openBook, book);
  const {words, only, control} = bookFilter(all, book, again);
  const hide = localStorage.drillShow !== '1';
  const cover = el('input', {type: 'checkbox', checked: hide, onchange: guard(() => { localStorage.drillShow = cover.checked ? '' : '1'; return again(); })});
  const run = (list, i = 0) => practice(list[i], {
    mode: 'memory', title: list.length > 1 ? `Luyện viết · ${i + 1}/${list.length}` : 'Luyện viết',
    onNext: i + 1 < list.length ? guard(() => run(list, i + 1)) : null,
    onDone: s => results.set(list[i].id, s), onClose: guard(again),
  });
  const result = v => {
    const s = results.get(v.id);
    return !s ? '' : s.wrong || s.hints ? `${s.wrong} lần sai, ${s.hints} gợi ý` : '✓ không sai';
  };
  $('drill').replaceChildren(
    el('div', {className: 'row'}, el('b', {textContent: only ? `${words.length}/${all.length} từ` : `${words.length} từ`}),
      words.length ? el('button', {className: 'primary', textContent: 'Luyện lần lượt', title: 'Viết hết các từ bên dưới, thứ tự ngẫu nhiên', onclick: guard(() => run(shuffle([...words])))}) : ''),
    control, all.length ? el('label', {className: 'line'}, cover, ' Ẩn chữ Hán') : '',
    words.length ? el('table', {}, ...words.map(v => el('tr', {},
      el('td', {}, el('div', {}, hide ? '' : el('span', {className: 'han', textContent: v.word + ' '}), el('span', {className: 'py', textContent: v.pinyin}), v.pinyin && v.hanviet ? ' · ' : '', el('span', {className: 'hv', textContent: v.hanviet})),
        el('div', {textContent: hide ? maskAll(v.meaning) : v.meaning}),
        v.sentence ? el('small', {className: 'han-text', textContent: hide ? mask(v.sentence, v.word) : v.sentence}) : ''),
      el('td', {className: 'right'}, el('button', {textContent: 'Viết', 'aria-label': `Viết từ ${v.pinyin || v.meaning}`, onclick: guard(() => run([v]))}), el('small', {textContent: result(v)})))))
      : el('p', {className: 'hint', textContent: only && all.length ? 'Chưa lưu từ nào từ sách này.' : 'Chưa có từ nào. Tra một từ rồi bấm “Lưu vào sổ từ”.'}));
}
