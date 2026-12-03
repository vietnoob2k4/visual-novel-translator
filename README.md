# VN Translator — Nhật → Việt / Anh

Ứng dụng desktop Python nhận câu thoại tiếng Nhật từ **Textractor qua clipboard**, dịch sang tiếng Việt hoặc tiếng Anh và hiển thị trong cửa sổ nổi. Textractor thực hiện hook vào game; dự án này không kèm bộ chèn DLL, model dịch hay API key.

## Chạy bằng SH trên Linux / macOS

Mở terminal trong thư mục dự án rồi chạy:

```sh
sh run.sh
```

Script tự kiểm tra **Python 3.10 trở lên** và **Tkinter**. Nếu thiếu, script tự cài bằng trình quản lý gói hệ thống rồi mở ứng dụng:

- Ubuntu/Debian: `apt-get` với gói `python3`, `python3-tk`.
- Fedora và các bản dùng `dnf`: gói `python3`, `python3-tkinter`.
- Arch và các bản dùng `pacman`: gói `python`, `tk`.

Chỉ cài thành phần còn thiếu; lần chạy sau sẽ bỏ qua cài đặt khi đã đủ. Cần mạng khi tải gói. Script gọi `sudo` nếu cần quyền quản trị và có thể yêu cầu bạn nhập mật khẩu trong terminal; không chạy toàn bộ ứng dụng bằng `sudo`. Nếu cài đặt lỗi, script dừng và báo nguyên nhân để bạn xử lý rồi chạy lại.

Ứng dụng cần môi trường desktop có màn hình. Cơ chế tự cài chỉ chuẩn bị Python/Tkinter; Textractor, Ollama/model hoặc API dịch vẫn được thiết lập riêng theo hướng dẫn bên dưới.

Hoặc chạy trực tiếp:

```sh
chmod +x run.sh
./run.sh
```

Script tự chuyển về thư mục ứng dụng, nên có thể gọi từ bất kỳ thư mục nào:

```sh
sh /home/pc/Downloads/visual-novel-translator/run.sh
```

Mặc định script dùng `python3`. Nếu muốn chọn bản Python khác (kể cả môi trường ảo), truyền đường dẫn qua `PYTHON_BIN`:

```sh
PYTHON_BIN=/usr/bin/python3 sh run.sh
```

Gói Tkinter của hệ thống có thể không dùng được với Python tự biên dịch hoặc môi trường ảo từ một bản Python khác. Script kiểm tra lại sau khi cài và báo lỗi nếu vẫn thiếu; không tự thay thế bản Python bạn đã chỉ định. Nếu `PYTHON_BIN` không tồn tại hoặc cũ hơn 3.10, bỏ biến này để dùng cơ chế tự cài Python hệ thống.

Trên macOS, cơ chế tự cài chưa được hỗ trợ. Dùng bản Python 3.10+ có Tcl/Tk; có thể kiểm tra bằng `python3 -m tkinter` trước khi chạy `sh run.sh`. Không cần `pip install` để chạy ứng dụng.

Sau khi mở giao diện:

1. Vào **Cấu hình**, chọn dịch vụ dịch. Với Ollama cục bộ, cài Ollama, chạy `ollama pull qwen2.5:7b` và bảo đảm dịch vụ Ollama đang chạy.
2. Giữ URL `http://localhost:11434/v1`, model `qwen2.5:7b`, để trống key nếu dùng Ollama cục bộ, rồi bấm **Áp dụng và lưu cấu hình**.
3. Vào **Bản dịch → Chèn câu thử → Dịch ngay**. Chọn **Tiếng Việt** hoặc **English** để đổi ngôn ngữ đích.
4. Bấm **Cửa sổ nổi** nếu muốn xem bản dịch trong cửa sổ riêng.

Trên Linux/macOS, ứng dụng hỗ trợ nhập tay và nhận clipboard. **Nút mở Textractor và quy trình hook game bên dưới dành cho Windows**; chạy qua SH không bổ sung hook native Linux/macOS hoặc tích hợp Wine.

### Lỗi thường gặp khi chạy SH

- **Cài thư viện thất bại**: kiểm tra mạng, quyền `sudo` và lỗi của trình quản lý gói trong terminal, rồi chạy lại `sh run.sh`.
- **Python vẫn quá cũ sau khi cài**: kho gói của hệ điều hành phải có Python 3.10 trở lên; chọn bản mới hơn bằng `PYTHON_BIN` nếu cần.
- **Python vẫn thiếu Tkinter sau khi cài**: nếu dùng Python tự cài hoặc môi trường ảo, chọn bản Python hệ thống có Tkinter tương ứng, ví dụ `PYTHON_BIN=/usr/bin/python3 sh run.sh` trên Ubuntu/Debian.
- **Không mở được màn hình / lỗi DISPLAY**: chạy terminal trong phiên desktop. Ứng dụng GUI không mở trực tiếp trong SSH không có chuyển tiếp màn hình hoặc máy chủ không có desktop.
- **Không kết nối được API**: kiểm tra dịch vụ đang chạy, model đã tải, URL và key trong tab **Cấu hình**. Xem phần **Dịch vụ dịch** bên dưới.

## Chạy trên Windows

1. Cài **Python 3.10 trở lên** từ [python.org](https://www.python.org/downloads/), bật **Tcl/Tk** và **Python launcher**. Không cần cài thư viện Python ngoài để chạy ứng dụng.
2. Bấm `run.bat`, hoặc chạy `py -3 main.py` trong thư mục dự án.
3. Chọn một dịch vụ dịch trong tab **Cấu hình**, rồi **Áp dụng và lưu cấu hình**.
4. Trong **Bản dịch**, bấm **Chèn câu thử → Dịch ngay** để kiểm tra kết nối API.
5. Thiết lập Textractor như bên dưới, bấm **Bắt đầu nhận hook** rồi chuyển sang câu mới trong game.

### Hook game

1. Tải và giải nén [Textractor bản chính thức](https://github.com/Artikash/Textractor/releases).
2. Dùng Textractor x86 cho game 32-bit hoặc x64 cho game 64-bit. Mở game trước.
3. Chọn `Textractor.exe` trong ứng dụng rồi bấm **Mở Textractor**. Có thể nhập PID game từ Task Manager; nếu để trống, dùng **Attach to game** trong Textractor. Không tự động yêu cầu quyền quản trị; game và Textractor nên chạy cùng mức quyền.
4. Cho game hiện câu thoại và **chọn đúng luồng tiếng Nhật** trong Textractor. Nếu cần hook code riêng, thêm trong Textractor.
5. Trong danh sách Extensions, bật **Copy to Clipboard**. Đặt extension này sau bộ lọc chữ và trước các extension dịch khác, hoặc tắt các extension dịch khác. [Mã nguồn extension](https://github.com/Artikash/Textractor/blob/master/extensions/copyclipboard.cpp) chỉ sao chép câu thuộc luồng game đang được chọn.
6. Bấm **Bắt đầu nhận hook** trong VN Translator. Clipboard có sẵn lúc bắt đầu bị bỏ qua; chuyển sang câu tiếp theo để nhận chữ.
7. Bấm **Cửa sổ nổi**. Có thể đổi cỡ chữ, độ trong suốt và ghim trên cùng. Dùng game ở chế độ cửa sổ/borderless; cửa sổ nổi không đảm bảo hiển thị trên fullscreen độc quyền.

Nếu chưa nhận chữ: kiểm tra luồng câu thoại, Copy to Clipboard, đúng x86/x64 và quyền chạy. Xem [FAQ Textractor](https://github.com/Artikash/Textractor/wiki/FAQ). Mức tương thích với từng engine tùy Textractor; không đảm bảo mọi game đều hook được.

## Dịch vụ dịch

### Ollama cục bộ (mặc định)

Cài [Ollama](https://ollama.com), tải một model có khả năng Nhật/Việt/Anh, ví dụ:

```sh
ollama pull qwen2.5:7b
```

Bảo đảm Ollama đang chạy, dùng `ollama serve` nếu chưa có dịch vụ chạy nền. Cấu hình:

- Dịch vụ: **Ollama / API tương thích**
- URL gốc API: `http://localhost:11434/v1`
- Model: `qwen2.5:7b` (phải trùng model đã cài)
- API key: để trống

Ứng dụng gọi `/chat/completions` theo [tài liệu tương thích của Ollama](https://docs.ollama.com/api/openai-compatibility). Model được tải riêng; chất lượng, bộ nhớ và tốc độ phụ thuộc model/phần cứng. Cấu hình mặc định dùng model cục bộ; khi model đã tải xong thì dịch không cần kết nối dịch vụ đám mây. Có thể đổi sang máy chủ API tương thích khác bằng URL gốc, model và key do nhà cung cấp cấp.

### LibreTranslate

Nhập URL gốc máy chủ (ví dụ `http://localhost:5000` cho bản tự chạy) và key nếu máy chủ yêu cầu. Ứng dụng gọi [POST /translate](https://docs.libretranslate.com/api/operations/translate/) với `source=ja`, `target=vi` hoặc `en`. Kiểm tra `/languages` của máy chủ để bảo đảm có cặp ngôn ngữ cần dùng; không phải máy chủ nào cũng hỗ trợ tiếng Việt hoặc tiếng Nhật.

### Google Cloud Translation

Bật Cloud Translation API trong dự án Google Cloud và nhập API key hợp lệ. Ứng dụng dùng [Cloud Translation Basic v2](https://cloud.google.com/translate/docs/reference/rest/v2/translate), địa chỉ API cố định. Dịch vụ này có thể phát sinh phí; dự án không cung cấp key. Giới hạn key cho API thích hợp trong Google Cloud.

## Tính năng và lưu ý

- Nhật → Việt / Anh, đổi ngôn ngữ ngay trên màn hình chính.
- Cửa sổ dịch nổi có thể di chuyển/đổi kích thước, cỡ chữ 14–44, độ rõ 45–100%, tùy chọn hiện câu gốc.
- Lọc clipboard có kana/kanji (bộ lọc này cũng có thể nhận tiếng Trung), chờ câu ổn định 150–3000 ms. Không tự xóa ký tự lặp để tránh làm sai câu Nhật.
- Bỏ qua câu lặp liên tiếp; nhập tay vẫn dịch lại được khi lỗi. Mỗi lượt tối đa 6000 ký tự.
- Chỉ giữ câu mới nhất đang chờ. Yêu cầu đang chạy không bị hủy mạng; có thể mất tối đa 60 giây. Kết quả cũ không ghi đè bản dịch của câu mới hoặc ngôn ngữ mới. Lịch sử chỉ chứa kết quả đã được hiển thị.
- Bộ nhớ đệm 256 bản dịch trong phiên. Lịch sử tối đa 200 câu; xuất JSON bằng nút **Xuất JSON**. Không tự động lưu câu thoại.
- Cấu hình không chứa key được lưu tại `%APPDATA%/VNTranslator/settings.json` (Windows), hoặc `~/.config/VNTranslator/settings.json` (Linux). API key chỉ giữ trong bộ nhớ phiên; có thể cấp qua biến môi trường `VN_TRANSLATOR_API_KEY`. Key không được ghi vào lịch sử hay cấu hình. Đổi dịch vụ sẽ xóa key trong ô nhập.
- **Khi nhận hook, clipboard hệ thống được đọc định kỳ.** Văn bản khớp bộ lọc được gửi đến dịch vụ đang cấu hình. Dừng nhận hook khi sao chép nội dung riêng tư. Không có máy chủ trung gian của ứng dụng.
- URL từ xa cần HTTPS; HTTP chỉ cho `localhost`, `127.0.0.1`, `::1`.
- `Ctrl+Enter`: dịch nhập tay. `F8`: bắt đầu/dừng nhận hook khi cửa sổ ứng dụng có focus. Không có phím tắt toàn hệ thống.

## Đóng gói EXE trên Windows

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build-windows.ps1
```

Script tạo môi trường `.venv`, cài PyInstaller 6.x, tạo `dist/VNTranslator.exe`. Cần mạng để cài công cụ build. Build trên Windows; không build chéo từ Linux. Textractor và model dịch vẫn cần cài riêng.

## Kiểm tra

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q main.py vntranslator tests
```

Các kiểm thử tự động dùng API giả lập, kiểm tra định dạng yêu cầu của ba dịch vụ, lỗi mạng, bộ đệm clipboard, hàng đợi câu mới, kết quả cũ và cấu hình không lưu key. Chúng không thay thế việc thử hook trên game Windows thật hoặc đánh giá chất lượng model dịch.

`tests/test_launcher.py` kiểm tra cơ chế tự cài bằng trình quản lý gói và `sudo` giả lập: đã đủ thư viện, thiếu Python/Tkinter, lỗi cài đặt, thiếu quyền và kiểm tra lại sau khi cài. Các kiểm thử này không cài gói hay thay đổi hệ thống thật.

`tests/test_gui.py` kiểm tra thêm nhập tay, nhận clipboard, đổi ngôn ngữ, cửa sổ nổi và xuất lịch sử khi có Tkinter cùng màn hình desktop; tự bỏ qua nếu thiếu Tkinter/màn hình. Đã chạy thành công 14 kiểm thử, gồm kiểm thử giao diện trên màn hình ảo Linux. Chưa kiểm thử hook với game Windows thật hoặc build EXE trên Windows.
