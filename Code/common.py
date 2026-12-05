"""
common.py - Hạ tầng dùng chung cho Lab 02 (Bitcoin Script trên testnet4).

File này KHÔNG chứa logic Bitcoin Script. Nó chỉ lo các việc "xung quanh":
  - chọn mạng testnet (để địa chỉ có dạng m.../n.../2...),
  - lưu và đọc khóa trong thư mục keys/,
  - hỏi blockchain qua API công khai của mempool.space (UTXO, giao dịch, broadcast),
  - ước lượng phí, chia tiền cho các output, ghi nhật ký giao dịch.

Logic khóa/mở khóa nằm ở transactions.py và các file task*.py.
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import requests
from bitcoin import SelectParams

# Mặc định python-bitcoinlib dùng mainnet (địa chỉ 1... / 3...). Dòng này chuyển sang
# tham số testnet: địa chỉ P2PKH bắt đầu bằng m hoặc n, P2SH bắt đầu bằng 2, khóa WIF
# bắt đầu bằng c. testnet4 dùng chung định dạng địa chỉ với testnet3 nên "testnet" là đủ.
# Mọi file khác đều `import common` TRƯỚC khi tạo khóa/địa chỉ để dòng này có hiệu lực.
SelectParams("testnet")

from bitcoin.core.script import CScriptOp  # noqa: E402  (sau SelectParams có chủ đích)

# In được tiếng Việt cả khi chuyển hướng output ra file trên Windows.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

NETWORK = "testnet4"
API = "https://mempool.space/testnet4/api"
EXPLORER = "https://mempool.space/testnet4"

BASE_DIR = Path(__file__).resolve().parent
KEYS_DIR = BASE_DIR / "keys"
LOG_FILE = BASE_DIR / "logs" / "transactions.md"

# ---------------------------------------------------------------------------
# Phí. Bitcoin không có trường "phí": phí = tổng input - tổng output.
# Thợ đào ưu tiên theo mật độ phí (satoshi / byte), nên phí = kích thước x mật độ.
# ---------------------------------------------------------------------------
FEE_RATE = 2      # satoshi/byte; mức node yêu cầu có thể thay đổi.
DUST_LIMIT = 546  # ngưỡng bảo thủ cho các loại output legacy trong lab.

# Kích thước ước lượng (byte) của giao dịch kiểu cũ (legacy), lấy trường hợp lớn nhất:
TX_OVERHEAD_SIZE = 10           # version 4 + số input 1 + số output 1 + locktime 4
OUTPUT_SIZE = 34                # số tiền 8 + độ dài script 1 + scriptPubKey P2PKH 25 (P2SH: 23)
INPUT_SIZE_P2PKH = 148          # outpoint 36 + độ dài 1 + scriptSig 107 (<sig 72> <pubKey 33>) + sequence 4
INPUT_SIZE_MULTISIG_2OF2 = 260  # outpoint 36 + độ dài 1 + scriptSig 219 (OP_0 <sig> <sig> <redeem 71>) + sequence 4


class BroadcastError(Exception):
    """Node từ chối giao dịch. Nội dung là thông báo lỗi mà node trả về."""


# ---------------------------------------------------------------------------
# Lưu / đọc khóa
# ---------------------------------------------------------------------------
def save_keys(filename, data):
    """Ghi khóa ra keys/<filename>. Từ chối ghi đè để không làm mất khóa đã nạp tiền."""
    path = KEYS_DIR / filename
    KEYS_DIR.mkdir(mode=0o700, exist_ok=True)
    try:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as key_file:
            json.dump(data, key_file, indent=2)
            key_file.write("\n")
    except FileExistsError:
        sys.exit(
            f"[DỪNG] {path} đã tồn tại.\n"
            "       Không tạo lại khóa: ghi đè sẽ làm mất quyền tiêu số coin đã nạp vào địa chỉ cũ."
        )
    return path


def load_keys(filename):
    path = KEYS_DIR / filename
    if not path.exists():
        sys.exit(f"[DỪNG] Chưa có {path}. Hãy chạy script create tương ứng trước.")
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Hỏi blockchain qua API của mempool.space
# ---------------------------------------------------------------------------
def _request(method, path, **kwargs):
    try:
        return requests.request(method, API + path, timeout=30, **kwargs)
    except requests.RequestException as error:
        sys.exit(f"[DỪNG] Không gọi được {API}{path}: {error}")


def get_utxos(address):
    """Danh sách UTXO của một địa chỉ: [{'txid', 'vout', 'value', 'status'}, ...]."""
    response = _request("GET", f"/address/{address}/utxo")
    if response.status_code != 200:
        sys.exit(f"[DỪNG] API trả về {response.status_code}: {response.text}")
    return response.json()


def pick_utxo(address):
    """In mọi UTXO của địa chỉ rồi chọn cái lớn nhất để tiêu."""
    utxos = get_utxos(address)
    if not utxos:
        sys.exit(
            f"[DỪNG] Địa chỉ {address} chưa có UTXO nào (coin chưa về, hoặc đã tiêu hết).\n"
            f"       Xem tại: {address_url(address)}"
        )
    print(f"UTXO hiện có của {address}:")
    for utxo in sorted(utxos, key=lambda u: -u["value"]):
        state = "đã xác nhận" if utxo["status"]["confirmed"] else "chưa xác nhận"
        print(f"  {utxo['txid']}:{utxo['vout']}  {utxo['value']} sat  ({state})")
    return max(utxos, key=lambda u: u["value"])


def get_output(txid, output_index):
    """Đọc một output đã có trên chuỗi: {'value', 'scriptpubkey', 'scriptpubkey_asm', ...}."""
    response = _request("GET", f"/tx/{txid}")
    if response.status_code != 200:
        sys.exit(f"[DỪNG] Không đọc được giao dịch {txid}: {response.text}")
    return response.json()["vout"][output_index]


def broadcast(raw_hex):
    """Gửi giao dịch thô (hex) lên mạng. Trả về txid, hoặc ném BroadcastError nếu node từ chối."""
    response = _request("POST", "/tx", data=raw_hex)
    if response.status_code != 200:
        raise BroadcastError(response.text.strip())
    return response.text.strip()


def tx_url(txid):
    return f"{EXPLORER}/tx/{txid}"


def address_url(address):
    return f"{EXPLORER}/address/{address}"


# ---------------------------------------------------------------------------
# Phí và chia tiền
# ---------------------------------------------------------------------------
def estimate_fee(input_size, output_count):
    """Phí = kích thước ước lượng của giao dịch (1 input) x mật độ phí."""
    return (TX_OVERHEAD_SIZE + input_size + OUTPUT_SIZE * output_count) * FEE_RATE


def plan_outputs(input_value, input_size, destination, amount=None, change_address=None):
    """
    Chia số tiền của input cho các output. Trả về ([(địa chỉ, số satoshi), ...], phí).

    Một UTXO phải được tiêu TOÀN BỘ, nên:
      - amount=None: gửi hết cho `destination` (1 output), chỉ trừ phí;
      - có amount  : gửi `amount` cho `destination`, phần còn lại quay về `change_address`
                     dưới dạng output "tiền thối" (2 output).
    """
    if amount is None:
        fee = estimate_fee(input_size, 1)
        outputs = [(destination, input_value - fee)]
    else:
        fee = estimate_fee(input_size, 2)
        outputs = [(destination, amount), (change_address, input_value - amount - fee)]

    for address, value in outputs:
        if value < DUST_LIMIT:
            sys.exit(
                f"[DỪNG] Output {value} sat cho {address} nhỏ hơn mức bụi {DUST_LIMIT} sat.\n"
                f"       UTXO có {input_value} sat, phí {fee} sat. Hãy giảm --amount hoặc nạp thêm coin."
            )
    return outputs, fee


# ---------------------------------------------------------------------------
# Tham số dòng lệnh, hiển thị và nhật ký
# ---------------------------------------------------------------------------
def parse_spend_arguments(description):
    """Tham số chung của hai script chi tiêu (task1_spend_p2pkh.py, task2_spend_multisig.py)."""
    parser = argparse.ArgumentParser(
        description=description, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--broadcast", action="store_true", help="gửi giao dịch lên testnet4 (mặc định: chỉ chạy thử)"
    )
    parser.add_argument("--to", metavar="ĐỊA_CHỈ", help="địa chỉ nhận")
    parser.add_argument(
        "--amount", type=int, metavar="SATOSHI", help="số satoshi gửi đi; phần dư quay về địa chỉ nguồn"
    )
    return parser.parse_args()


def asm(script):
    """Viết một script dưới dạng dễ đọc, ví dụ: OP_DUP OP_HASH160 <ab12...> OP_EQUALVERIFY OP_CHECKSIG."""
    parts = []
    for item in script:
        if isinstance(item, CScriptOp):
            parts.append(str(item))
        elif isinstance(item, bytes):
            parts.append(f"<{item.hex()}>")
        else:
            parts.append(f"OP_{item}")  # OP_0, OP_1 ... OP_16 được thư viện trả về dạng số
    return " ".join(parts)


def log_tx(step, txid, note):
    """Ghi thêm một dòng vào logs/transactions.md để làm bằng chứng cho báo cáo."""
    LOG_FILE.parent.mkdir(exist_ok=True)
    if not LOG_FILE.exists():
        LOG_FILE.write_text(
            f"# Nhật ký giao dịch ({NETWORK})\n\n"
            "| Thời gian | Bước | TXID | Ghi chú |\n"
            "|---|---|---|---|\n",
            encoding="utf-8",
        )
    timestamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    with LOG_FILE.open("a", encoding="utf-8") as log:
        log.write(f"| {timestamp} | {step} | [{txid}]({tx_url(txid)}) | {note} |\n")
