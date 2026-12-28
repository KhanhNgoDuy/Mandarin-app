# Việc sẽ làm

Đã xong: ẩn khối Giản thể, luyện viết chữ.

## 1. Chữ Giản thể lẻ

- [ ] Một chữ Giản thể lẻ trong dòng Phồn thể nhiều khả năng là lỗi OCR: gạch vàng và gợi ý chữ Phồn thể.

## 2. Chế độ chỉ hiện chữ

**Hiện trạng.** Mỗi trang tải một ảnh JPEG kèm lớp chữ trong suốt có tọa độ từng chữ. Cách hiểu của mục này: giao diện chỉ nhận và hiện phần chữ, không tải ảnh trang.

- [ ] Máy chủ: thêm kiểu trả về gọn, chỉ gồm chữ của từng dòng, ranh giới từ và chữ cần kiểm tra; bỏ tọa độ khi không cần.
- [ ] Ghép các dòng thành đoạn: nối câu bị ngắt dòng, giữ tên người nói và số thứ tự câu.
- [ ] Giao diện: thêm kiểu xem **Chỉ chữ**, chữ tự xuống dòng theo độ rộng, đổi được cỡ chữ, chạy được với cả lật trang và cuộn liên tục.
- [ ] Giữ đủ thao tác: bấm từ, bôi đen, dịch câu, sửa chữ, lưu từ.
- [ ] Nút xem nhanh ảnh gốc của trang, để đối chiếu khi nghi chữ sai hoặc trang có hình, bảng.
- [ ] Tuỳ chọn hiện pinyin phía trên chữ.

**Lưu ý:** bảng, bài điền từ và sơ đồ sẽ mất bố cục, nên chế độ xem ảnh vẫn được giữ. Máy chủ vẫn phải dựng ảnh để OCR lần đầu; phần tiết kiệm là ở trình duyệt.

**Xong khi:** đọc và tra trọn bài 2-1 mà trình duyệt không tải ảnh trang nào.

**Cần quyết định:** "Chỉ chữ" là một lựa chọn bên cạnh kiểu xem ảnh (đề xuất), hay thay hẳn kiểu xem ảnh?

## 3. Tách file PDF thành từng bài

**Hiện trạng.** Cuốn đầy đủ (456 trang) có sẵn mục lục (bookmark) trong PDF: 15 bài và 2 bảng tra từ. Đã đối chiếu: mốc trang trong mục lục khớp hoàn toàn với 15 file `2-1` … `2-15` đã tách tay.

**Cách làm đề xuất: tách trong app, không tạo file PDF mới.** Một bài là một khoảng trang của sách, nên chữ đã quét, bản sửa và số trang vẫn dùng chung.

- [ ] Đọc mục lục bằng `doc.get_toc()` khi thêm sách, lưu bảng `lessons(book, title, first, last)`. Trang cuối của một bài là trang ngay trước mục kế tiếp. Tên bài lấy từ mục lục; phần đầu sách gom thành "Mở đầu".
- [ ] Sách có mục lục nhiều cấp: dùng cấp 1; nếu cấp 1 chỉ có một mục thì dùng cấp 2.
- [ ] Thêm ô **chọn bài** cạnh ô chọn sách. Chọn bài thì lật trang và cuộn chỉ trong bài đó; có mục "Cả sách".
- [ ] Nhớ trang đang đọc riêng cho từng bài. **Quét cả sách** thành **Quét bài này** khi đang chọn một bài.
- [ ] Sổ từ: lọc theo sách hoặc theo bài (dựa vào số trang đã lưu của từ); ôn tập cũng lọc được theo bài.
- [ ] PDF không có mục lục: tìm trang đầu bài bằng OCR (có `第…課` và `學習目標`), đưa danh sách cho người dùng sửa rồi mới lưu. Sách khác bố cục thì tự nhập tên bài và trang bắt đầu.
- [ ] Sách đã thêm cả bản tách tay lẫn cả quyển: vẫn là hai sách riêng, không tự gộp sổ từ hay bản sửa.
- [ ] Không bắt buộc: nút xuất một bài thành file PDF riêng.

**Xong khi:** thêm cuốn đầy đủ thì thấy ngay 15 bài với đúng số trang như các file tách tay (ví dụ bài 9: trang 238–265); chọn bài 9 thì chỉ lật trong 28 trang đó.

## 4. Phát âm

- [ ] Nút loa cho từ và câu, dùng giọng đọc `zh-TW` của trình duyệt hoặc Windows; có đọc chậm.
- [ ] Máy hiện **chỉ có giọng tiếng Anh**: app phải nhận ra và chỉ cách cài gói tiếng Trung (Đài Loan) trong cài đặt Windows, không đọc bằng giọng sai.
- [ ] Chỉ dùng giọng chạy trên máy theo mặc định; giọng online sẽ gửi chữ ra ngoài nên phải để người dùng tự bật.
- [ ] Hướng dẫn phát âm: hiện chú âm (ㄅㄆㄇ) cạnh pinyin, đường thanh điệu, ghi chú biến điệu của 不, 一 và hai thanh 3 liền nhau.
- [ ] Mở rộng: thư mục sách có 211 file mp3. Số track in trên trang (ví dụ `01-06`) có thể nối với file tương ứng để bấm nghe ngay tại chỗ.

**Xong khi:** với một từ bất kỳ trong bài 2-1, nghe được giọng Đài Loan khi đã ngắt mạng.
