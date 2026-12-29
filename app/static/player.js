import {$, api, el, guard, say} from './common.js';
import {hush, onSpeak} from './speech.js';

/* Thanh phát file nghe của sách. */
const audio = $('audio'), list = $('track');
let book = null, playing = '', reload = () => {};
onSpeak(() => audio.pause());
audio.onplay = hush;
audio.onerror = () => { if (audio.getAttribute('src')) say('Không phát được file nghe này'); };

function load(key, start) {
  const src = `/api/books/${book.id}/audio/file?key=${encodeURIComponent(key)}`;
  if (audio.getAttribute('src') !== src) { audio.src = src; audio.playbackRate = +$('speed').value; }
  playing = list.value = key;
  if (start) audio.play().catch(() => {});
}
export function play(key) {
  $('player').hidden = false;
  load(key, true);
  mark();
}
const mark = () => $('listen').setAttribute('aria-pressed', !$('player').hidden);

export async function setBook(b, again) {
  reload = again;
  const r = await api(`/books/${b.id}/audio`);
  if (book?.id !== b.id) { audio.pause(); audio.removeAttribute('src'); playing = ''; }
  book = b;
  const groups = Map.groupBy(r.keys, k => k.includes('/') ? k.slice(0, k.indexOf('/')) : '');
  list.replaceChildren(...[...groups].map(([g, keys]) => el('optgroup', {label: g || 'File nghe'}, ...keys.map(k => el('option', {value: k, textContent: k.split('/').pop().replace(/\.\w+$/, '')})))));
  const none = !r.keys.length;
  for (const n of [list, audio, $('back5'), $('speed'), $('repeat').parentNode]) n.hidden = none;
  $('noaudio').hidden = !none;
  if (playing && r.keys.includes(playing)) list.value = playing;
}

$('listen').onclick = () => {
  const p = $('player');
  p.hidden = !p.hidden;
  if (p.hidden) audio.pause();
  else if (!playing && book && list.value) load(document.querySelector('.track')?.dataset.key || list.value, false);
  mark();
};
list.onchange = () => load(list.value, true);
$('back5').onclick = () => { audio.currentTime = Math.max(0, audio.currentTime - 5); };
$('speed').onchange = () => { audio.playbackRate = +$('speed').value; };
$('repeat').onchange = () => { audio.loop = $('repeat').checked; };
$('audiofolder').onclick = guard(async () => {
  if (!book) return say('Hãy thêm sách trước');
  const b = book;
  say('Chọn thư mục trong cửa sổ vừa mở…');
  const {paths} = await api('/pick/audio', 'POST');
  if (!paths.length) return say('');
  const r = await api(`/books/${b.id}/audio`, 'POST', {folder: paths[0]});
  await reload();
  say(r.keys.length ? `Tìm thấy ${r.keys.length} file nghe` : 'Thư mục này không có file nghe');
});
