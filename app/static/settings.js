import {$, api, el} from './common.js';

/* Hộp Cài đặt: lịch ôn, Gemini, nhận chữ. Chỉ lưu khi bấm Lưu. */
const THINK = [['minimal', 'Gần như không'], ['low', 'Ít'], ['medium', 'Vừa'], ['high', 'Nhiều']];
/* Model dùng được với key miễn phí, theo bảng giá của Google và gọi thử, tháng 12/2026. Model lạ thì xếp vào "Chưa rõ". */
const FREE = new Set(['gemini-helium', 'gemini-4-hydrogen', 'gemini-3.8-flash', 'gemini-3.6-flash', 'gemini-3.5-flash', 'gemini-3.5-flash-lite',
  'gemini-3.1-flash-lite', 'gemini-3.1-flash-lite-preview', 'gemini-3-flash-preview', 'gemini-flash-lite-latest']);
const NOT_FREE = /neon|carbon|argon|decision|-pro\b|-2\.5-/;
const NAMES = {hard: 'Khó', good: 'Được', easy: 'Dễ'};

export async function openSettings() {
  const {values, defaults} = await api('/settings'), {ready} = await api('/gemini');
  const box = $('settingsbox'), fields = {}, note = el('p', {role: 'status'});
  const put = (path, input) => { fields[path] = input; return input; };
  const number = (path, min, max, label) => put(path, el('input', {type: 'number', min, max, step: 1, required: true, 'aria-label': label}));
  const field = (text, ...inputs) => el('div', {className: 'field'}, el('span', {textContent: text}), el('span', {}, ...inputs));
  const fill = v => { for (const [p, i] of Object.entries(fields)) { const [g, k] = p.split('.'); i.value = v[g][k]; if (k.endsWith('_model')) { i.replaceChildren(el('option', {value: v[g][k]})); offer(i, list); } } };
  // Kết quả kiểm tra thật (nếu có) được tin hơn bảng có sẵn.
  const usable = m => {
    const s = JSON.parse(localStorage.models || '{}')[m];
    if (s === 'ok' || s === 'no') return s;
    return tier.value === 'paid' || FREE.has(m) ? 'ok' : NOT_FREE.test(m) ? 'no' : 'unknown';
  };
  // Thêm model vào ô chọn theo loại key, giữ nguyên model đang chọn.
  const offer = (select, names) => {
    const now = select.value || names[0], all = [...new Set([now, ...names])].sort();
    const group = (label, want) => {
      const some = all.filter(m => usable(m) === want && (want !== 'no' || m === now)); // không dùng được thì ẩn, trừ model đang chọn
      return some.length ? el('optgroup', {label}, ...some.map(m => el('option', {value: m, textContent: m}))) : '';
    };
    select.replaceChildren(...[group('Dùng được', 'ok'), group('Chưa rõ', 'unknown'), group('Đang chọn nhưng key này không dùng được', 'no')].filter(Boolean));
    select.value = now;
  };
  const read = () => {
    const out = {review: {}, gemini: {}, ocr: {}};
    for (const [p, i] of Object.entries(fields)) { const [g, k] = p.split('.'); out[g][k] = i.type === 'number' ? +i.value : i.value.trim(); }
    return out;
  };

  const plan = el('p', {className: 'hint'});
  let asked = 0;
  const preview = async () => {
    const fixed = +fields['review.spread'].value === 0 && fields['review.spread'].value !== '';
    review.querySelectorAll('tr > :nth-child(3)').forEach(n => { n.hidden = fixed; });
    review.querySelector('th:nth-child(2)').textContent = fixed ? 'Lặp lại sau mỗi' : 'Lần đầu';
    const mine = ++asked;
    let text;
    try {
      const r = await api('/settings/preview', 'POST', read().review);
      text = 'Nếu luôn chọn cùng một mức, từ mới sẽ hiện lại sau: ' + Object.entries(r).map(([g, d]) => `${NAMES[g]} ${d.join(' → ')} ngày`).join('; ') + '.';
    } catch (e) { text = e.message; }
    if (mine === asked) plan.textContent = text;
  };
  const row = g => el('tr', {}, el('td', {textContent: NAMES[g]}), ...[1, 2].map(n => el('td', {}, number(`review.${g}${n}`, 1, 365, `${NAMES[g]}, lần ${n}`), ' ngày')));
  const review = el('div', {className: 'box', oninput: preview}, el('h3', {textContent: 'Lịch ôn tập'}),
    field('Quên: ôn lại sau', number('review.again', 1, 1440, 'Quên, số phút'), 'phút'),
    el('table', {}, el('tr', {}, ...['Mức', 'Lần đầu', 'Lần hai'].map(t => el('th', {textContent: t}))), ...Object.keys(NAMES).map(row)),
    field('Tốc độ giãn cách, kể từ lần ôn thứ ba', number('review.spread', 0, 200, 'Độ giãn'), '%'),
    el('p', {className: 'hint', textContent: '100% là chuẩn, nhỏ hơn thì ôn dày hơn, 0% là chu kỳ cố định: đặt 3 ngày thì gặp lại vào ngày 3, 6, 9…'}),
    field('Lâu nhất phải ôn lại sau', number('review.longest', 1, 3650, 'Khoảng cách dài nhất'), 'ngày'),
    plan, el('p', {className: 'hint', textContent: 'Áp dụng từ lần chấm tiếp theo; hạn đã xếp của các từ không đổi.'}));

  const listing = el('p', {className: 'hint', role: 'status'});
  let list = [defaults.gemini.translate_model, defaults.gemini.ask_model];
  const tier = put('gemini.tier', el('select', {'aria-label': 'Loại API key', onchange: () => { localStorage.removeItem('models'); refresh(); }},
    el('option', {value: 'free', textContent: 'Miễn phí (Free Tier)'}), el('option', {value: 'paid', textContent: 'Trả phí (Tier 1, 2, 3)'})));
  const refresh = () => { for (const k of ['translate', 'ask']) offer(fields[`gemini.${k}_model`], list); };
  const check = el('button', {type: 'button', textContent: 'Kiểm tra model', title: 'Hỏi thử từng model một câu rất ngắn', disabled: true, onclick: async () => {
    const queue = [...list], state = {};
    let done = 0;
    check.disabled = true;
    try {
      await Promise.all([1, 2, 3, 4].map(async () => {
        for (let m; (m = queue.shift());) {
          listing.textContent = `Đang kiểm tra ${done}/${list.length}…`;
          try { state[m] = (await api('/gemini/check', 'POST', {model: m})).state; } catch (e) { queue.length = 0; throw e; }
          done++;
        }
      }));
      localStorage.models = JSON.stringify(state);
      refresh();
      const n = s => Object.values(state).filter(x => x === s).length;
      listing.textContent = `Dùng được ${n('ok')}, không dùng được ${n('no')}` + (n('unknown') ? `, chưa rõ ${n('unknown')} (Google đang chậm)` : '') + '.';
    } catch (e) { listing.textContent = e.message; }
    check.disabled = false;
  }});
  const model = (kind, title) => {
    const name = put(`gemini.${kind}_model`, el('select', {'aria-label': `Model ${title}`}));
    const level = put(`gemini.${kind}_thinking`, el('select', {'aria-label': `Suy nghĩ ${title}`}, ...THINK.map(([v, t]) => el('option', {value: v, textContent: t}))));
    const out = el('p', {className: 'hint', role: 'status'});
    const test = el('button', {type: 'button', textContent: 'Thử', title: 'Dịch thử một câu, tốn một lượt', disabled: !ready, onclick: async () => {
      test.disabled = true; out.textContent = 'Đang thử…';
      try { const r = await api('/gemini/try', 'POST', {model: name.value, thinking: level.value}); out.textContent = `${r.seconds} giây · ${r.answer.split('\n')[0]}`; }
      catch (e) { out.textContent = e.message; }
      test.disabled = false;
    }});
    return [el('h4', {textContent: title}), field('Model', name, test), field('Suy nghĩ trước khi trả lời', level), out];
  };
  const key = el('input', {type: 'password', autocomplete: 'off', placeholder: ready ? 'Đã có key; dán key mới để thay' : 'Dán API key vào đây', 'aria-label': 'API key', className: 'wide'});
  const gemini = el('div', {className: 'box'}, el('h3', {textContent: 'Gemini'}), key,
    field('Loại API key', tier), el('p', {className: 'hint', textContent: 'Key tạo ở AI Studio mà chưa bật thanh toán là Miễn phí. Gói Gemini Pro / Google One không tính.'}),
    el('div', {className: 'row'}, check), listing,
    ...model('translate', 'Dịch câu'), ...model('ask', 'Hỏi đáp'),
    field('Dịch câu: gửi yêu cầu dự phòng sau (hỏi đáp gấp 3)', number('gemini.patience', 3, 60, 'Giây chờ'), 'giây'),
    field('Hỏi đáp: số lượt gần nhất gửi kèm', number('gemini.history', 2, 50, 'Số lượt'), 'lượt'),
    el('p', {className: 'hint', textContent: 'Model lớn hoặc suy nghĩ nhiều thì trả lời kỹ hơn nhưng chậm hơn. Bấm Thử để so tốc độ và chất lượng.'}));

  const scan = el('div', {className: 'box'}, el('h3', {textContent: 'Nhận chữ'}),
    field('Tắt bộ nhận chữ để trả bộ nhớ sau', number('ocr.idle', 10, 3600, 'Giây chờ tắt'), 'giây'),
    field('Quét trước khi đang đọc', number('ocr.ahead', 0, 20, 'Số trang quét trước'), 'trang'));

  const save = el('button', {className: 'primary', textContent: 'Lưu'});
  box.replaceChildren(el('form', {oninput: () => { note.textContent = ''; }, onsubmit: async e => {
    e.preventDefault();
    save.disabled = true; note.className = ''; note.textContent = 'Đang lưu…';
    try {
      if (key.value.trim()) { await api('/gemini', 'POST', {key: key.value}); localStorage.removeItem('models'); }
      await api('/settings', 'PUT', read());
      box.close();
    } catch (err) { note.className = 'error'; note.textContent = err.message; }
    save.disabled = false;
  }}, el('h2', {textContent: 'Cài đặt'}), review, gemini, scan,
  el('div', {className: 'row foot'}, save, el('button', {type: 'button', textContent: 'Đóng', onclick: () => box.close()}),
    el('button', {type: 'button', textContent: 'Điền giá trị mặc định', onclick: () => { fill(defaults); preview(); note.textContent = 'Đã điền mặc định, bấm Lưu để áp dụng.'; }}), note)));
  fill(values);
  preview();
  box.showModal();
  if (!ready) { listing.textContent = 'Lưu API key rồi mở lại Cài đặt để thấy đủ các model.'; return; }
  listing.textContent = 'Đang tải danh sách model…';
  try {
    list = await api('/gemini/models');
    refresh();
    check.disabled = false;
    listing.textContent = 'Danh sách lọc theo loại key. Bấm Kiểm tra model nếu muốn xác minh bằng cách gọi thử (khoảng 1 phút, tốn một lượt mỗi model).';
  } catch (e) { listing.textContent = 'Chưa tải được danh sách model: ' + e.message; }
}
