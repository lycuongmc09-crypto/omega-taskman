# omega-taskman

CLI task manager viết bằng Omega (`src/main.om`), chạy theo mô hình
**stdin → stdout filter**: đọc trạng thái từ stdin, in trạng thái mới ra stdout.
App chính **không cần** ComfyUI hay GFlow — các module tích hợp trong
`integrations/` là tùy chọn, thiếu chúng app vẫn chạy nguyên.

## Build bằng omc (từ omegese.com)

1. Tải `omc` (Omega compiler) từ trang chủ **omegese.com** (link tải chính thức
   trên trang đó). Đừng tải từ nguồn lạ.
2. **Verify SHA-256 trước khi chạy** — đối chiếu hash của file vừa tải với
   SHA-256 được công bố kèm bản release trên omegese.com:

   ```powershell
   # Windows
   certutil -hashfile omc.exe SHA256
   ```

   ```bash
   # Linux / macOS
   sha256sum omc        # hoặc: shasum -a 256 omc
   ```

   Hash tính được phải khớp đúng chuỗi công bố. Lệch dù 1 ký tự = file hỏng
   hoặc bị thay đổi: xóa, tải lại, tuyệt đối không chạy.
3. Build binary `taskman` từ source:

   ```bash
   omc src/main.om -o taskman
   chmod +x taskman   # POSIX
   ```

   (Nếu bản omc của bạn dùng cú pháp output khác, xem `omc --help`.)

## Dùng CLI

> **Giới hạn của Omega:** Omega không có sẵn cơ chế mở file để lưu persistence.
> Vì vậy trạng thái được truyền qua stdin/stdout ở mỗi lần chạy — bạn tự nối
> file bằng redirect của shell:
>
> ```bash
> taskman list < tasks.txt > new.txt
> ```

Định dạng mỗi dòng trạng thái trên stdin:

```text
<id> <priority> <done: 0|1> <nội dung>
1 5 0 Buy milk
2 1 1 Ship release
```

| Lệnh | Ý nghĩa |
|---|---|
| `taskman list` | In toàn bộ task + tổng số task |
| `taskman add <id> <priority> <text...>` | Thêm task mới, in trạng thái đầy đủ |
| `taskman done <id>` | Đánh dấu task thành done |
| `taskman pending` | Chỉ in task chưa done |

Ví dụ:

```bash
taskman list    < tasks.txt > new.txt
taskman add 3 2 "Call mom" < tasks.txt > new.txt
taskman done 1  < tasks.txt > new.txt && mv new.txt tasks.txt
taskman pending < tasks.txt
```

Kiểm tra nhanh sau khi build (nếu có `scripts/smoke.sh`):

```bash
bash scripts/smoke.sh ./taskman
```

## Tích hợp tùy chọn

### ComfyUI — `integrations/comfyui.py`

Client stdlib gọi ComfyUI local qua HTTP API, workflow text2image tối giản:

```bash
# Mặc định http://127.0.0.1:8188 — ghi đè bằng COMFYUI_URL
python integrations/comfyui.py "a red fox in snow" --output-dir ./out
COMFYUI_URL=http://127.0.0.1:8188 python integrations/comfyui.py "..." --seed 7 --steps 25
```

- `POST /prompt` → poll `GET /history/<prompt_id>` → tải ảnh output về thư mục đích.
- Checkpoint mặc định `v1-5-pruned-emaonly.safetensors` — đổi bằng `--ckpt` nếu
  ComfyUI của bạn dùng model khác.
- Mạng lỗi / server không chạy: in lỗi rõ ràng ra stderr, **exit 2**, không crash lan.
- Import module không gọi mạng; chỉ chạy khi gọi CLI tường minh như trên.

### GFlow — `integrations/gflow.py`

Wrapper an toàn quanh CLI `gflow`. **Mặc định tắt**, không tốn credit:

```bash
python integrations/gflow.py status          # chưa bật: in "disabled", exit 0
GFLOW_ENABLED=1 python integrations/gflow.py status   # chỉ đọc: gflow auth status
```

Mọi lệnh sinh image/video đều bị chặn trừ khi đủ **cả ba**: `GFLOW_ENABLED=1`,
`--yes` (xác nhận tường minh), và `--max-credits N` với N > 0. Trước khi sinh,
wrapper kiểm tra `gflow auth status`; auth lỗi thì từ chối chạy.

```bash
GFLOW_ENABLED=1 python integrations/gflow.py image "a fox" --max-credits 1 --yes
GFLOW_ENABLED=1 python integrations/gflow.py video "fox running" --aspect 16:9 --max-credits 10 --yes
GFLOW_ENABLED=1 python integrations/gflow.py video "fox running" --max-credits 10 --yes --dry-run  # chỉ in lệnh, không chạy
```

## Test local nhẹ

```bash
python -m py_compile integrations/comfyui.py integrations/gflow.py
python integrations/gflow.py status   # phải in trạng thái disabled và exit 0
```

Không gọi ComfyUI thật và không chạy `gflow` tốn credit trong các test này.

## Cấu trúc

```text
src/main.om            # app Omega chính (list/add/done/pending, stdin filter)
integrations/comfyui.py  # tùy chọn: ComfyUI text2image client
integrations/gflow.py    # tùy chọn: wrapper gflow có khóa an toàn
scripts/smoke.sh         # smoke test cho ./taskman
```
