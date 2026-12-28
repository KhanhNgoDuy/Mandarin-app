import {$, el} from './common.js';

/* Hộp thoại xuất / nhập gói chia sẻ. done() được gọi sau khi nhập để tải lại sách và số từ cần ôn. */
export function openShare(done) {
  const box = $('sharebox');
  const words = el('input', {type: 'checkbox', checked: true});
  const file = el('input', {type: 'file', accept: '.zip', 'aria-label': 'File chia sẻ'});
  const out = el('div', {role: 'status'}), note = (...lines) => out.replaceChildren(...lines.map(t => el('p', {textContent: t})));
  const read = async r => {
    if (r.ok) return r;
    const e = await r.json().catch(() => ({}));
    throw new Error(typeof e.detail === 'string' ? e.detail : 'Có lỗi, thử lại sau');
  };
  const run = (button, busy, job) => async () => {
    button.disabled = true; note(busy);
    try { await job(); } catch (e) { note(e.message); }
    button.disabled = false;
  };
  const save = el('button', {className: 'primary', textContent: 'Xuất dữ liệu'});
  save.onclick = run(save, 'Đang tạo file…', async () => {
    const r = await read(await fetch('/api/share?words=' + words.checked)), skipped = +r.headers.get('X-Skipped');
    const url = URL.createObjectURL(await r.blob());
    el('a', {href: url, download: 'chia-se.zip'}).click();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    note('Đã tạo chia-se.zip trong thư mục tải xuống.', ...(skipped ? [`Bỏ qua ${skipped} sách vì file PDF đã dời chỗ hoặc đã thay đổi.`] : []));
  });
  const load = el('button', {textContent: 'Nhập dữ liệu'});
  load.onclick = run(load, 'Đang nhập…', async () => {
    if (!file.files[0]) return note('Hãy chọn file chia-se.zip trước.');
    const r = await (await read(await fetch('/api/share', {method: 'POST', body: file.files[0]}))).json();
    const sum = k => r.books.reduce((n, b) => n + b[k], 0);
    note(`Đã nhập ${sum('pages')} trang đã quét, ${sum('fixes')} chỗ sửa và ${r.words} từ mới.`,
      ...(r.missing.length ? [`Chưa khớp ${r.missing.length} sách: ${r.missing.join(', ')}. Hãy thêm đúng file PDF của người gửi rồi nhập lại file này.`] : []));
    await done();
  });
  box.replaceChildren(el('h2', {textContent: 'Chia sẻ dữ liệu'}),
    el('div', {className: 'box'}, el('h3', {textContent: 'Gửi cho người khác'}),
      el('p', {textContent: 'Gồm chữ đã quét và chữ đã sửa của mọi sách. Không gồm file PDF, lịch ôn, hội thoại Gemini hay API key.'}),
      el('label', {}, words, ' Kèm danh sách từ (nghĩa và câu gốc)'), el('div', {className: 'row'}, save)),
    el('div', {className: 'box'}, el('h3', {textContent: 'Nhận từ người khác'}),
      el('p', {textContent: 'Thêm file PDF vào app trước, rồi chọn file chia-se.zip. Từ và bản sửa bạn đang có được giữ nguyên.'}),
      file, el('div', {className: 'row'}, load)),
    out, el('div', {className: 'row'}, el('button', {textContent: 'Đóng', onclick: () => box.close()})));
  box.showModal();
}
