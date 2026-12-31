# Đọc tiếng Trung từ PDF

App chạy trên máy bạn, dành cho người Việt học tiếng Trung Phồn thể: nhận chữ (OCR) từ giáo trình PDF, bấm hoặc bôi đen để tra pinyin, âm Hán Việt và nghĩa Việt, lưu từ để ôn, dịch câu và hỏi đáp bằng Gemini.

## Cài đặt (Windows 10/11, 64-bit)

1. Cài [Python 3.14 bản 64-bit](https://www.python.org/downloads/).
2. Tải mã nguồn: `git clone`, hoặc **Code → Download ZIP** rồi giải nén.
3. Bấm đúp `run.bat`. Lần đầu cần mạng để tải thư viện, từ điển và model nhận chữ, có thể mất vài phút. Nếu Windows cảnh báo, chọn **More info → Run anyway**.

Trình duyệt sẽ mở `http://127.0.0.1:8765`. Đóng cửa sổ `run.bat` để tắt app. Những lần sau chỉ dịch câu, hỏi đáp Gemini và giọng đọc online cần mạng. Card đồ họa hỗ trợ DirectX 12 giúp nhận chữ nhanh hơn nhiều; không có thì app chạy bằng CPU.

Cập nhật: `git pull`, xóa `.venv\ok.txt` nếu `requirements.txt` thay đổi, rồi chạy lại `run.bat`. Repo không kèm giáo trình; bạn tự thêm file PDF của mình.

## Cách sắp xếp file sách và file nghe

Mỗi cuốn (giáo trình và sách bài tập đi kèm) để trong một thư mục riêng, đặt ở đâu trên máy cũng được:

```
Book 2/
├── 2-1.pdf                    từng bài, hoặc cả quyển trong một file
├── 2-2.pdf
├── Sách bài tập 2.pdf
├── File nghe SGK2/            file nghe của giáo trình
│   ├── 01-01.mp3
│   ├── 01-02.mp3
│   └── 02-01.mp3
└── File nghe SBT2/            file nghe của sách bài tập
    ├── 01-1.mp3
    └── 01-2.mp3
```

- **PDF** nằm ngay trong thư mục của cuốn sách; **Thêm thư mục** không tìm trong thư mục con. Tên file tùy ý và được dùng làm tên sách trong app.
- **File nghe** nằm cạnh PDF hoặc trong thư mục con một cấp. Tên thư mục con tùy ý. Nhận `.mp3`, `.m4a`, `.wav`, `.ogg`.
- **Tên file nghe phải trùng hẳn với số track in trên trang**, dạng hai chữ số, gạch ngang, một hoặc hai chữ số: trang in `01-01` thì file là `01-01.mp3`, in `01-1` thì là `01-1.mp3`. Tên khác (ví dụ `Track 12.mp3`) vẫn nghe được từ danh sách ở thanh phát, nhưng không có nút trên trang.
- **Không để chung hai cuốn** trong một thư mục: cuốn nào cũng có `01-01.mp3`, app sẽ phát nhầm.
- File nghe để chỗ khác thì mở sách rồi bấm **File nghe → Chọn thư mục file nghe**. Lựa chọn này lưu riêng cho từng file PDF.

## Cách dùng

- **Thêm file**: chọn một hoặc nhiều file PDF. **Thêm thư mục**: thêm mọi PDF trong thư mục. File gốc chỉ được đọc, không bị sửa.
- **Xem**: Ctrl + lăn chuột trên trang để phóng to, hoặc chọn cỡ ở thanh trên. Nút **Cuộn liên tục** đổi giữa lật từng trang và lăn xuống. Kéo vạch giữa trang sách và khung bên phải để đổi độ rộng.
- **Tra**: bấm một chữ để tra cả từ, hoặc bôi đen cụm/câu.
- **Từ điển**: gõ chữ Hán vào ô ở đầu tab để dịch từ đó. Không cần bộ gõ tiếng Trung: gõ pinyin không dấu (`hanzi`, `woxihuanni`; `nv` cho 女; thêm số thanh nếu muốn, `han4zi4`) rồi chọn chữ bằng phím mũi tên và Enter.
- **Gạch vàng**: chữ OCR chưa chắc. Bấm vào để xác nhận hoặc sửa.
- **Ẩn Giản thể**: bỏ phần in lại bằng chữ Giản thể khỏi trang (chỉ lúc hiển thị). Bấm vạch **Đã ẩn phần Giản thể** để xem lại ở một trang, hoặc tắt nút này để xem ở mọi trang.
- **Luyện viết**: khi tra một từ, chọn **Xem cách viết** hoặc **Viết từ trí nhớ** (che chữ). App chấm từng nét về vị trí, hướng, hình dạng và thứ tự. Tab **Luyện viết** liệt kê các từ đã lưu nhưng giấu chữ Hán; viết từng từ hoặc **Luyện lần lượt** theo thứ tự ngẫu nhiên. Tab Ôn tập có kiểu **Nhìn nghĩa, viết chữ**.
- **File nghe**: file mp3 nằm cạnh PDF hoặc trong thư mục con được tìm tự động. Số track in trên trang (ví dụ `09-01`) thành nút bấm nghe nếu trùng tên file; nút **File nghe** mở thanh phát với tốc độ, lùi 5 giây và lặp lại.
- **Nghe**: đọc từ hoặc câu bằng giọng Đài Loan. Nếu Windows chưa cài giọng này, app hỏi trước khi dùng giọng online của trình duyệt (Edge có sẵn), khi đó chữ được gửi tới Microsoft hoặc Google.
- **Ôn tập**: từ đến hạn hiện trước (mặc định Quên: 10 phút; Khó / Được: 1 ngày; Dễ: 4 ngày; các lần sau giãn dần). Hết từ đến hạn thì ôn thêm các từ còn lại, từ khó trước.
- **Cài đặt** (nút bánh răng ở góc trên bên phải): thời gian ôn cho từng mức, model và mức suy nghĩ của Gemini (danh sách lọc theo loại key Miễn phí / Trả phí, nút **Kiểm tra model** để xác minh bằng cách gọi thử, nút **Thử** để so tốc độ và chất lượng), thời gian giữ bộ nhận chữ. Lưu trong `data/app.db`, không nằm trong gói chia sẻ.
- **Quét cả sách**: nhận chữ trước, chạy nền.
- **Dịch câu / Hỏi đáp**: dùng Gemini API. Lần đầu, mở tab Hỏi đáp và dán key tạo ở https://aistudio.google.com/apikey. Câu đã dịch và hội thoại được lưu lại, xem không cần mạng.
- **Hỏi trên trang Gemini**: copy câu hỏi và mở Gemini, bấm Ctrl+V để dán (dùng gói trả phí của bạn).

**Chia sẻ**: nút Chia sẻ → Xuất dữ liệu tạo `chia-se.zip` gồm chữ đã quét, chữ đã sửa và (tuỳ chọn) danh sách từ; không gồm lịch ôn, hội thoại hay API key. Người nhận thêm đúng file PDF đó rồi bấm Nhập dữ liệu; dữ liệu sẵn có của họ được giữ nguyên. Đừng gửi `data/app.db`.

Dữ liệu của bạn (sổ từ, bản sửa) nằm ở `data/app.db`; sao lưu file này là đủ. API key nằm riêng ở `data/gemini.key` (chữ thường, không mã hóa); đừng chia sẻ file này.

Bộ nhận chữ chỉ nạp khi có trang cần quét và tự tắt sau 2 phút không dùng để trả RAM/VRAM; đổi trong **Cài đặt**.

Tuỳ chọn: đặt biến môi trường `MANDARIN_GPU=cpu` nếu GPU gây lỗi (chậm hơn khoảng 20 lần).
Chạy test: `.venv\Scripts\python -m pytest`

## Nguồn và giấy phép

Nguồn: [CVDICT](https://github.com/ph0ngp/CVDICT) (CC BY-SA 4.0), [hanviet-pinyin-wordlist](https://github.com/ph0ngp/hanviet-pinyin-wordlist) (MIT), tần suất từ [jieba](https://github.com/fxsjy/jieba) (MIT), OCR [RapidOCR](https://github.com/RapidAI/RapidOCR) / PP-OCRv6, luyện viết [Hanzi Writer](https://github.com/chanind/hanzi-writer) (MIT) với dữ liệu nét [hanzi-writer-data](https://github.com/chanind/hanzi-writer-data) (từ Make Me a Hanzi, [giấy phép Arphic](https://github.com/chanind/hanzi-writer-data/blob/master/ARPHICPL.TXT)).

Mã nguồn phát hành theo giấy phép [AGPL-3.0](LICENSE).
