# V6Gate

**Tác giả: Claude - Duyhaommo**

## Cách 1: Tải bản .exe (không cần cài Python)

1. Vào mục **Releases** của repo, tải file **`V6Gate_<phiên bản>_win64.zip`** rồi giải nén.
2. Tải **3proxy bản x64** tại https://github.com/3proxy/3proxy/releases, chọn file **`3proxy-x.y.z-x64.zip`**. Không tải bản `arm64`, vì bản đó không chạy được trên máy Intel/AMD. Giải nén rồi chép `3proxy.exe` vào thư mục `bin\` cạnh `V6Gate.exe`.
3. Nhấp đúp **`V6Gate.exe`** và chọn **Yes** khi Windows hỏi quyền Administrator.

```
V6Gate\
├─ V6Gate.exe            ← bấm vào đây
├─ *.dll, PySide6\ ...   ← thư viện đi kèm, không xoá
├─ v6gate\icons\
├─ bin\3proxy.exe        ← bạn tự chép vào
└─ data\                 ← tool tự tạo: nhóm, proxy, nhật ký
```
Khi lên bản mới, chép đè thư mục mới lên thư mục cũ. Giữ lại `data\`, `settings.json` và `bin\3proxy.exe`.

## Cách 2: Chạy từ mã nguồn

1. **Python 3.10 trở lên** (chỉ để chạy mã nguồn; muốn build .exe thì dùng **Python 3.11 hoặc 3.12 bản 64-bit**, xem phần Build).
2. **3proxy bản x64:** như bước 2 ở trên, chép `3proxy.exe` vào thư mục `bin\` của dự án. Tool tự kiểm tra kiến trúc và báo đỏ nếu bạn chép nhầm bản.
3. **PySide6:** cài một lần bằng `python -m pip install -r requirements.txt`.

## Mở tool

Bản .exe: nhấp đúp `V6Gate.exe`. Mã nguồn: chạy `python app.py`. **Tool bắt buộc chạy bằng quyền Administrator**, vì phải gán và gỡ IPv6 trên card mạng và cấu hình Windows Firewall.

- Bản .exe tự hỏi quyền Admin ngay khi mở.
- Bản mã nguồn nếu chưa có quyền Admin sẽ hiện ô xác nhận với 2 nút **Mở bằng quyền Admin** và **Thoát**. Bấm **Mở bằng quyền Admin**, rồi chọn **Yes** ở hộp thoại của Windows. Nếu chọn **No**, tool hỏi lại để bạn thử lại hoặc thoát.

## Giao diện

- **Thanh cam bên trái:** logo, nút ẩn/hiện danh sách nhóm, ẩn/hiện nhật ký, **Gộp nhóm**; phía dưới là **Cài đặt chung** và nút **sáng/tối** (tool nhớ lựa chọn).
- **Cột nhóm:** tên tool và tác giả, nút **Tạo nhóm** + **Gộp**. Nhóm được chia mục **Đang chạy / Cần xử lý / Đã tắt**, mỗi nhóm có chấm màu, số proxy, tỷ lệ sống (vd 45/47). Chuột phải để mở menu nhanh.
- **Phía trên bên phải:** card mạng + dải IPv6 /64 của bạn (phần "số nhà" chung), nhãn quyền Admin.
- **Thẻ tổng quan nhóm:** vòng tròn tỷ lệ proxy sống, tên + trạng thái, giao thức · ai được dùng · dải cổng, độ trễ trung bình và giờ check. Nút **Check live** lớn, bên dưới là Bật/Tắt, sao chép, xoá.
- **Bảng proxy:** bộ lọc **Tất cả / Sống / Chết / Chưa kiểm tra** kèm số lượng, dòng xen màu. Cột "IPv6 đi ra" in **mờ phần dải chung**, **đậm phần riêng**. Di chuột lên nhãn trạng thái để xem giờ check của dòng đó.
- **Chân trang:** dòng nhật ký mới nhất và ghi công © Claude - Duyhaommo. Cửa sổ hẹp thì vòng tròn tự ẩn để nhường chỗ.

## Chức năng

| Nút | Việc làm |
|---|---|
| **Tạo nhóm** | Đặt tên, số lượng proxy (1–1000), giao thức **HTTP/HTTPS** hoặc **SOCKS5**, cổng bắt đầu, ai được dùng (chỉ máy này / cả mạng LAN), user/pass. Nhóm được lưu lại, lần sau mở tool vẫn còn. |
| **Bật nhóm / Tắt nhóm** | Bật: gán IPv6, sinh cấu hình, chạy 3proxy riêng cho nhóm. Bật lại nhóm cũ sẽ **giữ nguyên cổng và IPv6**. Tắt: dừng 3proxy, gỡ IPv6, nhóm vẫn được lưu. |
| **Check live** | Gửi request qua từng proxy tới `api64.ipify.org`. Bảng cập nhật từng dòng: Sống / Chết / Sai IP, kèm độ trễ. |
| **Sao chép proxy** | Chép cả nhóm dạng `host:port` (hoặc `host:port:user:pass`). **Nhấp đúp một dòng** để chép riêng proxy đó, chuột phải để chép IPv6. |
| **Gộp nhóm** | Chọn từ 2 nhóm trở lên, tích những proxy muốn giữ (hoặc dán danh sách proxy đang dùng rồi bấm **Tích theo danh sách**), đặt tên nhóm mới và chọn nhóm lấy cấu hình (giao thức, ai được dùng, user/pass). Proxy được giữ **giữ nguyên cổng và IPv6**, nên profile trong GPM/FPlus không phải sửa. Proxy không giữ bị gỡ IPv6 và xoá, nhóm cũ bị xoá. Nếu nhóm khác kiểu với nhóm lấy cấu hình, hộp thoại sẽ cảnh báo. **Không thể hoàn tác.** |
| **Xóa nhóm** | Có hỏi xác nhận. Tắt nhóm, gỡ IPv6, xoá khỏi dữ liệu. **Không thể hoàn tác.** |

Nhãn trạng thái **Lỗi** nghĩa là bạn muốn nhóm bật nhưng 3proxy không chạy. Di chuột lên nhãn để xem lỗi gần nhất. Nút lúc này đổi thành **Bật lại**.

## Cài đặt chung (nút bánh răng trên thanh cam)

- **Tự động bật nhóm proxy khi mở tool:** mặc định **tắt**, tức mở tool lên thì không nhóm nào tự bật. Bật công tắc này rồi **tích chọn đúng những nhóm cần tự bật**. Các nhóm không được chọn giữ trạng thái tắt. Nhóm có đánh dấu tự bật sẽ hiện chữ "tự bật" ở cột bên trái.
- **Check live:** thời gian chờ mỗi proxy (3–120 giây) và số proxy check cùng lúc (1–200).
- Mỗi lần mở tool, kết quả check live của lần trước được xoá, mọi proxy về "Chưa kiểm tra".

**Khi đóng cửa sổ, các nhóm đang bật vẫn chạy nền**, vì 3proxy độc lập với cửa sổ (tool khác như trình tự động hoá vẫn dùng được proxy). Lần mở sau, tool **để nguyên** những nhóm đang chạy này, không tắt ngang. Sau khi khởi động lại máy, IPv6 và 3proxy đều mất. Khi mở tool, chỉ các nhóm được chọn tự bật mới được bật lại, các nhóm khác về trạng thái **Đã tắt**.

## Cấu trúc mã nguồn

| File | Việc |
|---|---|
| `app.py` | Giao diện PySide6, chạy việc nặng ở luồng nền |
| `v6gate/theme.py` | Bảng màu sáng/tối và stylesheet |
| `v6gate/service.py` | Vòng đời nhóm: tạo → bật ⇄ tắt → xoá |
| `v6gate/ipv6.py` | Dò dải /64, gán/gỡ IPv6 |
| `v6gate/cfgwriter.py` | Sinh cấu hình 3proxy |
| `v6gate/process.py` | Mỗi nhóm một tiến trình 3proxy |
| `v6gate/store.py` | SQLite: bảng `groups` và `proxies` |
| `v6gate/checker.py` | Check live HTTP (CONNECT) và SOCKS5 |
| `main.py` | Bản dòng lệnh để gỡ lỗi |
| `build.ps1`, `build_exe.bat`, `.github/workflows/build.yml` | Build bản .exe bằng Nuitka và đăng lên Releases |
| `assets/icon.ico` | Icon của file .exe |

Dữ liệu nằm trong `data\`: `v6gate.db`, `app.log` (nhật ký, xem khi có lỗi) và `groups\<id>\` (cấu hình và log của 3proxy cho từng nhóm).

## Các quyết định thiết kế đáng chú ý

- **`-SkipAsSource`:** Windows không dùng các IPv6 mới gán cho lưu lượng bình thường của máy, chỉ 3proxy dùng chúng.
- **`ActiveStore`:** IPv6 gán tự mất khi khởi động lại máy, nên máy luôn tự sạch. Khi mở tool, chỉ các nhóm được chọn trong Cài đặt chung mới được bật lại.
- **Nhà mạng đổi dải /64** (thường xảy ra khi modem khởi động lại): khi bật nhóm, tool tự sinh IPv6 mới trong dải mới và **giữ nguyên cổng**.
- **DNS cho 3proxy là IPv4** (`8.8.8.8`, `1.1.1.1`): cú pháp `nserver <ip>[:port]` của 3proxy đọc nhầm địa chỉ IPv6 vì dấu `:`, khiến mọi request lỗi mã 100 (không phân giải được tên miền). Dùng DNS server IPv4 vẫn lấy được bản ghi IPv6 (AAAA), nên proxy vẫn đi ra bằng IPv6. Nếu `settings.json` có DNS IPv6, tool tự bỏ qua các mục đó.
- **Watchdog:** trong lúc tool đang mở, nhóm đang bật mà 3proxy chết bất ngờ thì tool tự khởi động lại, tối đa 3 lần trong 10 phút. Khi mở tool, nhóm nào đang chạy với cấu hình cũ (vừa cập nhật tool) cũng được tự khởi động lại.
- **Check live tự nói chuyện với proxy bằng socket**, không dùng `urllib`. Lý do: cài đặt proxy của Windows hoặc biến môi trường `NO_PROXY` có thể khiến `urllib` bỏ qua proxy và báo "sống" sai.
- **Chặn open proxy:** mở cho cả mạng LAN thì bắt buộc có user/pass. Windows Firewall sẽ hỏi cho phép 3proxy ở lần đầu, hãy cho phép mạng Private.
- **Mỗi nhóm một tiến trình 3proxy:** bật/tắt nhóm này không ảnh hưởng nhóm khác, và một nhóm lỗi không kéo theo nhóm khác.

## Giới hạn đã biết

- Chỉ vào được **website có hỗ trợ IPv6**, vì cờ `-6` buộc phân giải tên miền sang IPv6.
- Router phải chuyển tiếp cả dải /64 tới máy. Một số router giới hạn số địa chỉ trên mỗi máy: nếu check live báo chết hàng loạt khi tạo nhiều proxy, hãy giảm số lượng.
- Các IPv6 cùng một dải /64, nên website có thể nhận ra chúng cùng một chủ.

## Dòng lệnh (gỡ lỗi)

```powershell
python main.py env                  # card mạng, dải /64, quyền Admin, 3proxy.exe có đúng bản không
python main.py groups               # liệt kê nhóm
python main.py show <nhóm>          # proxy trong nhóm
python main.py create "Ten" 5 [--socks] [--lan --user U --password P] [--port N] [--off]
python main.py on|off|check|delete <nhóm>    # <nhóm> = ID hoặc tên
```

Chạy thử không đụng vào hệ thống: `$env:V6GATE_DRY_RUN=1` rồi chạy như bình thường.

## Build bản .exe (Nuitka, dạng thư mục)

Tool được build bằng **Nuitka `--standalone`**: ra một thư mục gồm `V6Gate.exe` cùng các file `.dll`, mở nhanh và ít bị antivirus báo nhầm hơn kiểu gói một file. Giao diện dùng **PySide6** vì Nuitka hỗ trợ đầy đủ luồng nền của Qt với PySide6.

**Tự động trên GitHub:** file `.github/workflows/build.yml` build trên máy Windows của GitHub.
- Đẩy tag phiên bản, ví dụ `git tag v3.0.0` rồi `git push origin v3.0.0`: GitHub tự build và đăng `V6Gate_3.0.0_win64.zip` lên mục **Releases**.
- Hoặc vào tab **Actions** → **Build Windows** → **Run workflow** để build thử, rồi tải file zip ở mục **Artifacts**.

**Build trên máy mình** cần **Python 3.11 hoặc 3.12 bản 64-bit**. Python 3.13 trở lên không dùng được trình biên dịch MinGW mà Nuitka tự tải, khi đó phải cài thêm Visual Studio Build Tools (C++).

- **Cách nhanh:** nhấp đúp **`build_exe.bat`**. File này tự tìm Python phù hợp, tạo môi trường riêng tại `%LOCALAPPDATA%\V6Gate_buildenv` (không đụng tới Python chung của máy), cài thư viện rồi build. Toàn bộ quá trình ghi vào `build_log.txt`; dòng cuối là `SUCCESS` hoặc `FAILED`. Lần đầu mất 5–15 phút vì Nuitka tải MinGW.
- **Cách thủ công** (PowerShell):

```powershell
python -m pip install -r requirements.txt nuitka
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Version 3.0.0
```

Kết quả nằm ở `dist\V6Gate\` và `dist\V6Gate_3.0.0_win64.zip`.

Các file sau **không bao giờ đẩy lên GitHub** (đã chặn trong `.gitignore`): `data\` (IPv6 thật, user/pass, nhật ký), `settings.json`, `bin\3proxy.exe`, các thư mục build và `build_log.txt`.

