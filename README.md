# Đọc tiếng Trung từ PDF

App chạy trên máy bạn, dành cho người Việt học tiếng Trung Phồn thể: nhận chữ (OCR) từ giáo trình PDF, bấm hoặc bôi đen để tra pinyin, âm Hán Việt và nghĩa Việt, lưu từ để ôn, dịch câu và hỏi đáp bằng Gemini.

## Cài đặt (Windows 10/11, 64-bit)

1. Cài [Python 3.14 bản 64-bit](https://www.python.org/downloads/).
2. Tải mã nguồn: `git clone`, hoặc **Code → Download ZIP** rồi giải nén.
3. Bấm đúp `run.bat`. Lần đầu cần mạng để tải thư viện, từ điển và model nhận chữ, có thể mất vài phút. Nếu Windows cảnh báo, chọn **More info → Run anyway**.

Trình duyệt sẽ mở `http://127.0.0.1:8765`. Đóng cửa sổ `run.bat` để tắt app. Những lần sau chỉ dịch câu, hỏi đáp Gemini và giọng đọc online cần mạng. Card đồ họa hỗ trợ DirectX 12 giúp nhận chữ nhanh hơn nhiều; không có thì app chạy bằng CPU.

Cập nhật: `git pull`, xóa `.venv\ok.txt` nếu `requirements.txt` thay đổi, rồi chạy lại `run.bat`. Repo không kèm giáo trình; bạn tự thêm file PDF của mình.

## Cách dùng

- **Thêm file**: chọn một hoặc nhiều file PDF. **Thêm thư mục**: thêm mọi PDF trong thư mục. File gốc chỉ được đọc, không bị sửa.
- **Xem**: Ctrl + lăn chuột trên trang để phóng to, hoặc chọn cỡ ở thanh trên. Nút **Cuộn liên tục** đổi giữa lật từng trang và lăn xuống. Kéo vạch giữa trang sách và khung bên phải để đổi độ rộng.
- **Tra**: bấm một chữ để tra cả từ, hoặc bôi đen cụm/câu.
- **Gạch vàng**: chữ OCR chưa chắc. Bấm vào để xác nhận hoặc sửa.
- **Ẩn Giản thể**: bỏ phần in lại bằng chữ Giản thể khỏi trang (chỉ lúc hiển thị). Bấm vạch **Đã ẩn phần Giản thể** để xem lại ở một trang, hoặc tắt nút này để xem ở mọi trang.
- **Luyện viết**: khi tra một từ, chọn **Xem cách viết** hoặc **Viết từ trí nhớ** (che chữ). App chấm từng nét về vị trí, hướng, hình dạng và thứ tự. Tab **Luyện viết** liệt kê các từ đã lưu nhưng giấu chữ Hán; viết từng từ hoặc **Luyện lần lượt** theo thứ tự ngẫu nhiên. Tab Ôn tập có kiểu **Nhìn nghĩa, viết chữ**.
- **File nghe**: file mp3 nằm cạnh PDF hoặc trong thư mục con được tìm tự động. Số track in trên trang (ví dụ `09-01`) thành nút bấm nghe nếu trùng tên file; nút **File nghe** mở thanh phát với tốc độ, lùi 5 giây và lặp lại.
- **Nghe**: đọc từ hoặc câu bằng giọng Đài Loan. Nếu Windows chưa cài giọng này, app hỏi trước khi dùng giọng online của trình duyệt (Edge có sẵn), khi đó chữ được gửi tới Microsoft hoặc Google.
- **Quét cả sách**: nhận chữ trước, chạy nền.
- **Dịch câu / Hỏi đáp**: dùng Gemini API. Lần đầu, mở tab Hỏi đáp và dán key tạo ở https://aistudio.google.com/apikey. Câu đã dịch và hội thoại được lưu lại, xem không cần mạng.
- **Hỏi trên trang Gemini**: copy câu hỏi và mở Gemini, bấm Ctrl+V để dán (dùng gói trả phí của bạn).

**Chia sẻ**: nút Chia sẻ → Xuất dữ liệu tạo `chia-se.zip` gồm chữ đã quét, chữ đã sửa và (tuỳ chọn) danh sách từ; không gồm lịch ôn, hội thoại hay API key. Người nhận thêm đúng file PDF đó rồi bấm Nhập dữ liệu; dữ liệu sẵn có của họ được giữ nguyên. Đừng gửi `data/app.db`.

Dữ liệu của bạn (sổ từ, bản sửa) nằm ở `data/app.db`; sao lưu file này là đủ. API key nằm riêng ở `data/gemini.key` (chữ thường, không mã hóa); đừng chia sẻ file này.

Bộ nhận chữ chỉ nạp khi có trang cần quét và tự tắt sau 2 phút không dùng để trả RAM/VRAM; đổi bằng `MANDARIN_OCR_IDLE` (giây).

Tuỳ chọn: đặt `MANDARIN_GEMINI_MODEL` để đổi model (mặc định `gemini-helium`); đặt biến môi trường `MANDARIN_GPU=cpu` nếu GPU gây lỗi (chậm hơn khoảng 20 lần).
Chạy test: `.venv\Scripts\python -m pytest`

## Cấu trúc dữ liệu

### Thư mục sách

App đọc sách tại chỗ, không chép vào repo. Để số track in trên trang thành nút bấm nghe, đặt file nghe cạnh PDF hoặc trong thư mục con trực tiếp, tên file trùng với số in trong sách:

```
Book 2/
  2-1.pdf
  2-2.pdf
  File nghe SGK2/01-01.mp3     giáo trình in "01-01"
  File nghe SBT2/01-1.mp3      sách bài tập in "01-1"
```

Nhận `.mp3`, `.m4a`, `.wav`, `.ogg`. File nghe ở chỗ khác thì bấm **File nghe → Chọn thư mục file nghe**.

### Thư mục `data/`

Tạo ra khi chạy, không nằm trong repo.

| File | Nội dung | Mất thì sao |
|---|---|---|
| `app.db` | Dữ liệu của bạn | **Không lấy lại được**, cần sao lưu |
| `gemini.key` | API key, chữ thường | Dán lại key |
| `dict.db` | Từ điển, âm Hán Việt, tần suất từ | Chạy `.venv\Scripts\python scripts\setup_data.py` để tải |
| `strokes.db` | Nét chữ | Mở lại `run.bat` để tải |
| `models/` | Model nhận chữ PP-OCRv6 | Chạy `.venv\Scripts\python scripts\setup_data.py` để tải |

### Các bảng trong `app.db` (SQLite)

| Bảng | Mỗi dòng là | Cột chính |
|---|---|---|
| `books` | một file PDF | `path`, `title`, `pages`, `stamp` (nhận ra file đã đổi), `last_page` |
| `ocr` | chữ của một trang | `book`, `page`, `lines` (JSON) |
| `votes` | số lần một hình chữ được OCR đọc thành một chữ | `book`, `glyph`, `page`, `ch`, `n` |
| `fixes` | một chỗ sửa tay | `book`, `page`, `kind` (`char` / `line`), `x`, `y`, `text` |
| `glyph_fixes` | một hình chữ được sửa trong cả sách | `book`, `glyph`, `ch` |
| `vocab` | một từ đã lưu, kèm lịch ôn SM-2 | `word`, `pinyin`, `hanviet`, `meaning`, `sentence`, `book`, `page`, `ease`, `interval`, `reps`, `due` |
| `chats`, `turns` | một hội thoại Gemini và từng lượt hỏi | `chat`, `kind`, `question`, `selection`, `context`, `answer` |
| `audio` | thư mục file nghe tự chọn của một sách | `book`, `folder` |

`ocr.lines` là danh sách dòng, mỗi dòng là danh sách ô chữ. Tọa độ tính theo tỉ lệ trang (0–1), gốc ở góc trên bên trái:

```json
[[{"c": "起", "s": 0.99, "x": 0.31, "y": 0.42, "w": 0.02, "h": 0.02, "g": "Font#12", "old": "超"}]]
```

`c`: chữ OCR đọc được; `s`: độ tin cậy; `g`: mã hình chữ trong PDF; `old`: chữ có sẵn trong PDF, có thể sai. Hai trường cuối chỉ có khi khớp được với lớp chữ của PDF. Bản sửa lưu riêng, không ghi đè `ocr`; chữ hiển thị được chọn theo thứ tự: sửa tay, sửa theo hình chữ, đa số theo hình chữ (`votes`), rồi OCR.

### Các bảng trong `dict.db` và `strokes.db`

- `entries(trad, simp, pinyin, defs)`: từ điển Trung-Việt.
- `hanviet(char, reading, pinyin)`: âm Hán Việt theo chữ và pinyin.
- `freq(word, n)`: tần suất, dùng để tách từ.
- `strokes(ch, data)`: nét của từng chữ, JSON nén zlib.

## Nguồn và giấy phép

Nguồn: [CVDICT](https://github.com/ph0ngp/CVDICT) (CC BY-SA 4.0), [hanviet-pinyin-wordlist](https://github.com/ph0ngp/hanviet-pinyin-wordlist) (MIT), tần suất từ [jieba](https://github.com/fxsjy/jieba) (MIT), OCR [RapidOCR](https://github.com/RapidAI/RapidOCR) / PP-OCRv6, luyện viết [Hanzi Writer](https://github.com/chanind/hanzi-writer) (MIT) với dữ liệu nét [hanzi-writer-data](https://github.com/chanind/hanzi-writer-data) (từ Make Me a Hanzi, [giấy phép Arphic](https://github.com/chanind/hanzi-writer-data/blob/master/ARPHICPL.TXT)).

Mã nguồn phát hành theo giấy phép [AGPL-3.0](LICENSE).
