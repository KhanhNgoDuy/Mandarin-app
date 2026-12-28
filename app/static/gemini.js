import {el, say} from './common.js';
const PROMPTS = {
  'Dịch câu và giải thích': (t, s) => `Tôi là người Việt học tiếng Trung Phồn thể (Đài Loan). Hãy dịch câu sau sang tiếng Việt tự nhiên, rồi giải thích ngữ pháp và từ khó:\n\n${s}`,
  'Giải thích từ trong câu': (t, s) => `Tôi là người Việt học tiếng Trung Phồn thể (Đài Loan). Giải thích nghĩa và cách dùng của 「${t}」 trong câu này:\n\n${s}`,
  'Đặt ví dụ': (t, s) => `Cho 5 câu ví dụ tiếng Trung Phồn thể (cách nói Đài Loan) dùng 「${t}」, kèm pinyin và nghĩa tiếng Việt. Ngữ cảnh tôi gặp:\n\n${s}`,
  'Phân biệt từ gần nghĩa': (t, s) => `So sánh 「${t}」 với các từ gần nghĩa trong tiếng Trung Phồn thể (Đài Loan), giải thích bằng tiếng Việt, có ví dụ. Ngữ cảnh:\n\n${s}`,
};
export function gemini(text, sentence) {
  const kind = el('select', {'aria-label': 'Loại câu hỏi'}, ...Object.keys(PROMPTS).map(k => el('option', {textContent: k})));
  const area = el('textarea', {'aria-label': 'Nội dung hỏi Gemini'});
  const fill = () => { area.value = PROMPTS[kind.value](text, sentence); };
  kind.onchange = fill;
  if (text !== sentence) kind.selectedIndex = 1;
  fill();
  const copy = async () => {
    try { await navigator.clipboard.writeText(area.value); }
    catch { area.select(); document.execCommand('copy'); }
  };
  return el('div', {className: 'box'}, el('h3', {textContent: 'Hỏi trên trang Gemini'}), kind, area,
    el('div', {className: 'row'},
      el('button', {className: 'primary', textContent: 'Copy và mở Gemini', onclick: async () => {
        await copy();
        const w = Math.min(620, Math.round(screen.availWidth * .4));
        const win = open('https://gemini.google.com/app', 'gemini', `popup,width=${w},height=${screen.availHeight},left=${screen.availWidth - w},top=0`);
        say(win ? 'Đã copy. Sang cửa sổ Gemini bấm Ctrl+V.' : 'Đã copy, nhưng trình duyệt chặn cửa sổ mới. Hãy cho phép popup.');
      }}),
      el('button', {textContent: 'Chỉ copy', onclick: async () => { await copy(); say('Đã copy câu hỏi'); }})));
}
