import {$, api, el, guard, showTab} from './common.js';

/* Hỏi đáp qua Gemini API. where() cho biết sách, trang và chữ đang mở; do reader.js cung cấp. */
let where = () => ({}), openBook, chat = null, picked = '', busy = false, ready = false, error = '', draft = '';
const box = $('chat');

export function initChat(opts) { ({where, openBook} = opts); }
export function pageChanged(n) { if ($('chatpage')) $('chatpage').textContent = n; }
export function setPicked(text) { picked = text; }

/* Hiển thị câu trả lời: chỉ hỗ trợ chữ đậm, gạch đầu dòng, xuống dòng. Không ghép HTML. */
function rich(text) {
  return el('div', {className: 'answer'}, ...text.split(/\n+/).filter(l => l.trim() && !/^\s*([-*_]\s*){3,}$/.test(l)).map(line => {
    const item = /^\s*[-*•]\s+/.test(line);
    const parts = line.replace(/^\s*(?:[-*•]\s+|#+\s+)/, '').split(/\*\*(.+?)\*\*/);
    return el('p', {className: item ? 'item' : ''}, ...parts.map((p, i) => i % 2 ? el('b', {textContent: p}) : p));
  }));
}

export async function showChat() {
  showTab('chat');
  ready = (await api('/gemini')).ready;
  const last = +localStorage.chat;
  if (!chat && last) chat = await api('/chats/' + last).catch(() => null);
  await draw();
}

async function openChat(id) {
  chat = id ? await api('/chats/' + id) : null;
  localStorage.chat = id || '';
  error = '';
  await draw();
}

function keyForm() {
  const input = el('input', {type: 'password', autocomplete: 'off', placeholder: 'Dán API key vào đây', 'aria-label': 'API key', className: 'wide'});
  const note = el('p', {className: 'error', role: 'alert'});
  const save = el('button', {className: 'primary', textContent: 'Lưu key'});
  return el('form', {className: 'box', onsubmit: async e => {
    e.preventDefault();
    save.disabled = true; note.textContent = 'Đang kiểm tra…';
    try { await api('/gemini', 'POST', {key: input.value}); await showChat(); }
    catch (err) { note.textContent = err.message; save.disabled = false; }
  }}, el('h3', {textContent: 'Kết nối Gemini'}),
  el('p', {}, 'Tạo key miễn phí ở ', el('a', {href: 'https://aistudio.google.com/apikey', target: '_blank', rel: 'noopener', textContent: 'Google AI Studio'}), ' rồi dán vào đây. Key chỉ lưu trên máy này.'),
  input, el('div', {className: 'row'}, save), note,
  el('p', {className: 'hint', textContent: 'Câu hỏi và chữ gửi kèm sẽ tới Google. Ở bậc miễn phí, Google có thể dùng chúng để cải thiện sản phẩm.'}));
}

function composer() {
  const w = where();
  const area = el('textarea', {placeholder: chat ? 'Hỏi tiếp…' : 'Hỏi về bài đang đọc…', 'aria-label': 'Câu hỏi', value: draft, disabled: busy, oninput: () => { draft = area.value; }});
  const withPage = el('input', {type: 'checkbox', checked: localStorage.withPage !== '0', onchange: () => { localStorage.withPage = withPage.checked ? '1' : '0'; }});
  const send = guard(async () => {
    const question = area.value.trim();
    if (!question || busy) return;
    const from = chat, selection = picked, now = where();
    busy = true; error = ''; draft = question;
    await draw({question, selection});
    try {
      const r = await api('/ask', 'POST', {chat: from?.id, question, selection, context: withPage.checked ? now.pageText : '', book: now.book, page: now.page});
      draft = '';
      if (picked === selection) picked = '';
      if (chat === from) { chat = r; localStorage.chat = r.id; }
    } catch (e) { error = e.message; }
    busy = false;
    await draw();
    box.querySelector('.compose textarea')?.focus();
  });
  area.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); } };
  return el('div', {className: 'compose'},
    picked ? el('div', {className: 'chip'}, 'Về: ', el('span', {className: 'han', textContent: picked.length > 40 ? picked.slice(0, 40) + '…' : picked}),
      el('button', {className: 'link', textContent: 'bỏ', disabled: busy, onclick: () => { picked = ''; draw(); }})) : '',
    area,
    el('div', {className: 'row'}, el('button', {className: 'primary', textContent: busy ? 'Đang trả lời…' : 'Gửi', disabled: busy, onclick: send}),
      w.page ? el('label', {}, withPage, ' Gửi kèm chữ của trang ', el('span', {id: 'chatpage', textContent: w.page})) : ''));
}

const turnView = t => el('div', {className: 'turn'},
  el('div', {className: 'ask'}, t.selection ? el('div', {className: 'han quote', textContent: t.selection}) : '', t.kind === 'translate' ? 'Dịch câu này' : t.question),
  t.answer ? rich(t.answer) : el('p', {className: 'hint', textContent: 'Đang trả lời…'}));

async function draw(waiting) {
  const list = await api('/chats');
  const pick = el('select', {'aria-label': 'Hội thoại', disabled: busy, onchange: guard(() => openChat(+pick.value))},
    el('option', {value: '', textContent: 'Hội thoại mới'}),
    ...list.map(c => el('option', {value: c.id, textContent: c.title + (c.book_title ? ` · ${c.book_title} tr.${c.page}` : '')})));
  pick.value = chat?.id || '';
  const turns = [...(chat?.turns || []), ...(waiting ? [waiting] : [])];
  box.replaceChildren(
    el('div', {className: 'chathead'}, pick,
      el('button', {textContent: 'Mới', title: 'Bắt đầu hội thoại mới', disabled: busy || !chat, onclick: guard(() => openChat(null))}),
      chat ? el('button', {textContent: 'Xóa', disabled: busy, onclick: guard(async () => {
        if (!confirm('Xóa hội thoại này?')) return;
        await api('/chats/' + chat.id, 'DELETE'); await openChat(null);
      })}) : ''),
    el('div', {className: 'turns'},
      chat?.book_title ? el('button', {className: 'link', textContent: `Mở ${chat.book_title} tr.${chat.page}`, onclick: guard(() => openBook(chat.book, chat.page))}) : '',
      ...turns.map(turnView),
      turns.length ? '' : el('p', {className: 'hint', textContent: 'Hỏi về từ, ngữ pháp hay nội dung trang đang mở. Bôi đen một câu trước để hỏi riêng về câu đó.'})),
    error ? el('p', {className: 'error', role: 'alert', textContent: error}) : '',
    ready ? composer() : keyForm(),
    ready ? el('button', {className: 'link small', textContent: 'Xóa API key khỏi máy', disabled: busy, onclick: guard(async () => {
      if (!confirm('Xóa API key khỏi máy này? Các hội thoại vẫn được giữ.')) return;
      await api('/gemini', 'DELETE'); await showChat();
    })}) : '');
  const t = box.querySelector('.turns');
  t.scrollTop = t.scrollHeight;
}

/* Khối dịch câu trong tab Từ điển. Câu đã dịch thì hiện lại ngay, không gọi mạng. */
export function translateBox(sentence, context, page) {
  const {book} = where(), body = {sentence, context, book, page};
  const root = el('div', {className: 'box'});
  const show = r => root.replaceChildren(el('h3', {textContent: 'Bản dịch (Gemini)'}), rich(r.turns[0].answer),
    el('button', {textContent: 'Hỏi tiếp về câu này', onclick: guard(async () => { picked = ''; chat = r; await openChat(r.id); await showChat(); box.querySelector('.compose textarea')?.focus(); })}));
  const ask = msg => {
    const b = el('button', {className: 'primary', textContent: 'Dịch câu', onclick: async () => {
      b.disabled = true; b.textContent = 'Đang dịch…';
      try { show(await api('/translate', 'POST', body)); } catch (e) { ask(e.message); }
    }});
    root.replaceChildren(el('div', {className: 'han', textContent: sentence}), el('div', {className: 'row'}, b,
      msg ? el('button', {textContent: 'Mở tab Hỏi đáp', onclick: guard(showChat)}) : ''),
      msg ? el('p', {className: 'error', role: 'alert', textContent: msg}) : '');
  };
  ask();
  api('/translate', 'POST', {...body, context: '', saved_only: true}).then(r => r && show(r)).catch(() => {});
  return root;
}
