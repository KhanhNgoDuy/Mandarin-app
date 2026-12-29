import {el, guard, say} from './common.js';

/* Đọc chữ bằng giọng Đài Loan của Windows / trình duyệt. Không bao giờ dùng giọng khác thay thế. */
const synth = window.speechSynthesis, box = document.getElementById('speechbox');
let before = () => {}, turn = 0;
export const onSpeak = fn => { before = fn; };
export const hush = () => { turn++; synth?.cancel(); };

async function voices() {
  if (!synth) return [];
  if (!synth.getVoices().length) await new Promise(done => { synth.addEventListener('voiceschanged', done, {once: true}); setTimeout(done, 1500); });
  return synth.getVoices().filter(v => /^(zh|cmn)([-_]hant)?[-_]tw/i.test(v.lang));
}

function ask(...body) {
  return new Promise(done => {
    const close = ok => () => { box.onclose = null; box.close(); done(ok); };
    box.replaceChildren(...body, el('div', {className: 'row'}, el('button', {className: 'primary', textContent: 'Dùng giọng online', onclick: close(true)}), el('button', {textContent: 'Không', onclick: close(false)})));
    box.onclose = () => done(false);
    box.showModal();
  });
}
const steps = () => [el('p', {}, 'Để có giọng chạy trên máy: mở ', el('b', {textContent: 'Settings → Time & Language → Language → Add a language'}),
  ', chọn ', el('b', {textContent: 'Chinese (Traditional, Taiwan)'}), ', nhớ chọn ', el('b', {textContent: 'Text-to-speech'}), '. Cài xong thì mở lại trình duyệt.')];

async function choose() {
  const all = await voices(), local = all.find(v => v.localService);
  if (local) return local;
  if (!all.length) {
    box.onclose = null;
    box.replaceChildren(el('h2', {textContent: 'Chưa có giọng đọc Đài Loan'}), ...steps(),
      el('p', {textContent: 'Hoặc mở app này bằng Microsoft Edge khi có mạng: Edge có sẵn giọng Đài Loan online.'}),
      el('button', {textContent: 'Đóng', onclick: () => box.close()}));
    box.showModal();
    return null;
  }
  if (localStorage.onlineVoice !== '1') {
    if (!await ask(el('h2', {textContent: 'Dùng giọng đọc online?'}),
      el('p', {textContent: 'Máy chưa cài giọng Đài Loan. Trình duyệt có giọng online: chữ bạn bấm nghe sẽ được gửi tới Microsoft hoặc Google để đọc, và cần có mạng.'}), ...steps())) return null;
    localStorage.onlineVoice = '1';
  }
  return all.find(v => /natural/i.test(v.name)) || all[0];
}

export async function speak(text, slow = false) {
  hush();
  const mine = turn, voice = await choose();
  if (!voice || mine !== turn) return;
  before();
  // Đọc từng câu: đoạn dài dễ bị trình duyệt ngắt giữa chừng.
  for (const part of text.match(/[^。？！?!]+[。？！?!]*/g) || [text]) {
    const u = new SpeechSynthesisUtterance(part);
    u.voice = voice; u.lang = 'zh-TW'; u.rate = slow ? .6 : 1;
    u.onerror = e => { if (!['canceled', 'interrupted'].includes(e.error)) say(voice.localService ? 'Không đọc được' : 'Không đọc được. Giọng online cần có mạng.'); };
    synth.speak(u);
  }
}

export const speaker = text => el('button', {className: 'speaker', textContent: '🔊', title: 'Nghe', 'aria-label': 'Nghe', onclick: guard(() => speak(text))});
export const speakers = text => [el('button', {textContent: '🔊 Nghe', onclick: guard(() => speak(text))}), el('button', {textContent: 'Nghe chậm', onclick: guard(() => speak(text, true))})];
