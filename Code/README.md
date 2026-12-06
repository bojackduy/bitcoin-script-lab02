# Lab 02 - Bitcoin Script (P2PKH và multisig 2-of-2 trên testnet4)

Bộ script Python khóa và mở khóa coin Bitcoin testnet4 bằng hai loại script:

- **Task 1 - P2PKH**: khóa tiền vào hash của một public key, mở bằng một chữ ký.
- **Task 2 - Multisig 2-of-2 (P2SH)**: khóa tiền vào hash của một redeem script, mở bằng hai chữ ký.

Mọi giao dịch được dựng, ký và kiểm tra bằng thư viện `python-bitcoinlib`, rồi gửi lên
testnet4 qua API công khai của [mempool.space](https://mempool.space/testnet4).

## Cấu trúc

| File | Vai trò |
|---|---|
| `common.py` | Hạ tầng: chọn mạng testnet, lưu/đọc khóa, hỏi UTXO, tính phí, broadcast, ghi nhật ký |
| `transactions.py` | Bốn hàm mà code mẫu của đề gọi: `create_txin`, `create_txout`, `create_signed_transaction`, `broadcast_tx`; và `verify_input` để tự kiểm tra script |
| `script_trace.py` | Chạy lại script từng lệnh và in stack sau mỗi bước (để minh họa) |
| `task1_create_p2pkh.py` | Task 1: sinh private key, public key, địa chỉ P2PKH |
| `task1_spend_p2pkh.py` | Task 1: tiêu coin từ địa chỉ P2PKH (mặc định gửi sang địa chỉ multisig) |
| `task2_create_multisig.py` | Task 2: tạo redeem script 2-of-2 và địa chỉ P2SH |
| `task2_spend_multisig.py` | Task 2: tiêu coin từ địa chỉ multisig bằng 2 chữ ký (mặc định trả về địa chỉ P2PKH) |
| `demo_attacks.py` | Thử 10 cách tiêu tiền sai (thiếu chữ ký, sai khóa, sửa giao dịch...) và kiểm tra rằng tất cả bị từ chối |
| `demo_htlc_regtest.py` | Phụ lục: tạo HTLC và thử nhánh nhận/hoàn trên Bitcoin Core regtest |
| `keys/` | Khóa testnet của nhóm (`p2pkh.json`, `multisig.json`) |
| `logs/transactions.md` | Nhật ký các giao dịch đã broadcast |
| `logs/regtest.md` | Kết quả kiểm tra hai luồng trên Bitcoin Core cục bộ |
| `logs/htlc-regtest.md` | Kết quả kiểm tra hai nhánh HTLC trên Bitcoin Core cục bộ |
| `logs/htlc-regtest.md` | Kết quả kiểm tra hai nhánh HTLC trên Bitcoin Core cục bộ |

**Phụ lục ngoài PDF Moodle:** [demo HTLC Bitcoin trên regtest](HTLC.md), dựa trên phần timelock nhóm trao đổi.

## Cài đặt

Cần Python 3.10 trở lên. Đã chạy thử trên macOS 26 (Apple Silicon, Python 3.12) và
Debian Linux (Docker `python:3.12-slim`).

```bash
cd Code
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`python-bitcoinlib` gọi thư viện OpenSSL của hệ điều hành để ký. Linux và macOS có sẵn.
Trên Windows hãy chạy trong WSL (Ubuntu).

## Chạy thử nhanh, không cần coin

```bash
python demo_attacks.py
```

Lệnh này dùng khóa ngẫu nhiên và một UTXO giả, không gọi mạng. Nó dựng bản chi tiêu đúng
và 10 bản sai cho cả hai loại script, rồi in kết quả kiểm tra của từng bản.

## Chạy đủ luồng trên testnet4

Một lần xin faucet là đủ cho cả hai task:

```
faucet --(GD 1)--> địa chỉ P2PKH --(GD 2)--> địa chỉ multisig --(GD 3)--> địa chỉ P2PKH
        Task 1: khóa      Task 1: mở khóa = Task 2: khóa      Task 2: mở khóa
```

```bash
# 1. Tạo khóa và địa chỉ. Mỗi lệnh chỉ chạy được MỘT lần (không ghi đè khóa cũ).
python task1_create_p2pkh.py
python task2_create_multisig.py

# 2. Xin coin testnet4 về địa chỉ P2PKH (m... hoặc n...) vừa in ra:
#    https://coinfaucet.eu/en/btc-testnet4/  hoặc  https://mempool.space/testnet4/faucet

# 3. Task 1: mở khóa P2PKH, gửi sang địa chỉ multisig.
python task1_spend_p2pkh.py              # chạy thử: dựng + ký + kiểm tra, KHÔNG gửi
python task1_spend_p2pkh.py --broadcast  # gửi thật

# 4. Task 2: mở khóa multisig bằng 2 chữ ký, trả về địa chỉ P2PKH.
python task2_spend_multisig.py
python task2_spend_multisig.py --broadcast
```

Tùy chọn của hai script chi tiêu:

- `--to ĐỊA_CHỈ`: gửi tới địa chỉ testnet khác.
- `--amount SATOSHI`: chỉ gửi một phần; phần dư quay về địa chỉ nguồn dưới dạng output tiền thối.

Các bước 3 và 4 lặp lại được nhiều lần: coin đi vòng giữa hai địa chỉ, mỗi lần chỉ tốn phí.

Để xem chính các node testnet4 từ chối giao dịch sai (không tốn coin, vì bản đúng không được gửi):

```bash
python demo_attacks.py --online
```

## Lưu ý về khóa

- `keys/` chứa private key **testnet** của lần chạy cục bộ. Không đưa thư mục này vào Git hoặc
  file nộp. Người chấm có thể tạo khóa mới hoặc chạy `demo_attacks.py` mà không cần khóa của nhóm.
- Muốn tự chạy từ đầu với khóa của riêng mình: xóa hoặc đổi tên thư mục `keys/` rồi chạy lại bước 1.
- Với multisig, phải giữ cả redeem script. Mất redeem script thì không tiêu được tiền dù còn đủ hai private key.

## Lỗi thường gặp

| Thông báo | Nguyên nhân | Cách xử lý |
|---|---|---|
| `[DỪNG] ... đã tồn tại` | Chạy lại script `create` | Đúng chủ ý: dùng tiếp khóa đang có |
| `[DỪNG] ... chưa có UTXO nào` | Coin chưa về hoặc đã tiêu hết | Mở link explorer được in ra để kiểm tra |
| `min relay fee not met` | Phí thấp hơn mức mạng đang yêu cầu | Tăng `FEE_RATE` trong `common.py` |
| `bad-txns-inputs-missingorspent` | UTXO đã bị tiêu | Chạy lại, script sẽ chọn UTXO mới |
| `mandatory-script-verify-flag-failed` | scriptSig không mở được ổ khóa | Xem bảng trace mà script in ra ở bước chạy thử |
| Lỗi tải `libssl` / `libeay32` | Hệ điều hành thiếu OpenSSL (thường là Windows) | Chạy trong WSL hoặc Linux |
