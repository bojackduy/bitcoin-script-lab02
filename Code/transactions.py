"""
transactions.py - Dựng, ký, kiểm tra và gửi giao dịch.

Code mẫu trong đề bài gọi bốn hàm sau, nhưng thư viện python-bitcoinlib không có sẵn:

    create_txin(txid, output_index)
    create_txout(amount, address)
    create_signed_transaction(txins, txouts, private_keys, redeem_script=None)
    broadcast_tx(tx)

File này tự cài đặt bốn hàm đó (giữ nguyên tên để đối chiếu với đề), cộng thêm
verify_input() để tự chạy script kiểm tra trước khi gửi lên mạng.
"""
import common  # noqa: F401  (import trước để chọn mạng testnet)

from bitcoin.core import (
    CMutableTransaction,
    CMutableTxIn,
    CMutableTxOut,
    COutPoint,
    ValidationError,
    b2lx,
    b2x,
    lx,
)
from bitcoin.core.script import OP_0, SIGHASH_ALL, CScript, SignatureHash
from bitcoin.core.scripteval import (
    SCRIPT_VERIFY_CLEANSTACK,
    SCRIPT_VERIFY_NULLDUMMY,
    SCRIPT_VERIFY_P2SH,
    VerifyScript,
)
from bitcoin.wallet import CBitcoinAddress, CBitcoinAddressError, P2PKHBitcoinAddress

# Các luật mà node áp dụng khi chạy script:
#   P2SH       - nếu ổ khóa là "hash của một script" thì chạy tiếp script đó (redeem script);
#   NULLDUMMY  - phần tử thừa mà OP_CHECKMULTISIG lấy ra phải đúng là OP_0;
#   CLEANSTACK - chạy xong stack chỉ còn đúng một phần tử TRUE.
VERIFY_FLAGS = (SCRIPT_VERIFY_P2SH, SCRIPT_VERIFY_NULLDUMMY, SCRIPT_VERIFY_CLEANSTACK)


def create_txin(txid, output_index):
    """
    Input = con trỏ tới một UTXO: (txid của giao dịch trước, số thứ tự output trong đó).

    Explorer hiển thị txid theo thứ tự byte đảo ngược so với trong giao dịch;
    lx() đảo lại cho đúng. scriptSig (chìa khóa) để trống, sẽ điền sau khi ký.
    """
    return CMutableTxIn(COutPoint(lx(txid), output_index))


def create_txout(amount, address):
    """
    Output = số satoshi + ổ khóa (scriptPubKey) của địa chỉ nhận. Đây là bước KHÓA tiền.

    Địa chỉ m.../n... -> OP_DUP OP_HASH160 <pubKeyHash> OP_EQUALVERIFY OP_CHECKSIG   (P2PKH)
    Địa chỉ 2...      -> OP_HASH160 <scriptHash> OP_EQUAL                            (P2SH)
    """
    try:
        script_pubkey = CBitcoinAddress(address).to_scriptPubKey()
    except CBitcoinAddressError as error:
        raise SystemExit(f"[DỪNG] '{address}' không phải địa chỉ testnet hợp lệ: {error}")
    return CMutableTxOut(amount, script_pubkey)


def sign_input(tx, input_index, script_code, private_key):
    """
    Ký một input. Trả về chữ ký DER + 1 byte loại sighash.

    Chữ ký không ký lên "cả giao dịch" theo nghĩa đen mà lên sighash: bản băm của giao dịch
    sau khi đặt `script_code` vào chỗ scriptSig của input đang ký. `script_code` là
    scriptPubKey của UTXO (P2PKH) hoặc redeem script (P2SH). SIGHASH_ALL nghĩa là chữ ký
    cam kết với mọi input và mọi output: sửa địa chỉ nhận hay số tiền là chữ ký hết hiệu lực.
    """
    sighash = SignatureHash(script_code, tx, input_index, SIGHASH_ALL)
    return private_key.sign(sighash) + bytes([SIGHASH_ALL])


def create_signed_transaction(txins, txouts, private_keys, redeem_script=None):
    """
    Ghép input + output thành giao dịch rồi điền scriptSig (chìa khóa) cho từng input. Đây là bước MỞ KHÓA.

    - Không có redeem_script: các input đang bị khóa bằng P2PKH của private_keys[0].
          scriptSig = <chữ ký> <public key>
    - Có redeem_script: các input đang bị khóa bằng P2SH của redeem script multisig.
          scriptSig = OP_0 <chữ ký 1> ... <chữ ký m> <redeem script>
      Thứ tự private_keys phải trùng thứ tự public key trong redeem script.
      OP_0 là phần tử giả bù cho lỗi của OP_CHECKMULTISIG (lấy thừa một phần tử khỏi stack).
    """
    tx = CMutableTransaction(txins, txouts)
    for index, txin in enumerate(tx.vin):
        if redeem_script is None:
            key = private_keys[0]
            script_pubkey = P2PKHBitcoinAddress.from_pubkey(key.pub).to_scriptPubKey()
            signature = sign_input(tx, index, script_pubkey, key)
            txin.scriptSig = CScript([signature, key.pub])
        else:
            signatures = [sign_input(tx, index, redeem_script, key) for key in private_keys]
            txin.scriptSig = CScript([OP_0, *signatures, redeem_script])
    return tx


def verify_input(tx, input_index, script_pubkey):
    """
    Chạy scriptSig của input cùng ổ khóa `script_pubkey` giống như một node sẽ làm.
    Trả về (True, "OK") hoặc (False, lý do).
    """
    try:
        VerifyScript(tx.vin[input_index].scriptSig, script_pubkey, tx, input_index, VERIFY_FLAGS)
    except ValidationError as error:
        return False, f"{type(error).__name__}: {error}"
    return True, "OK"


def txid_of(tx):
    """TXID = SHA-256 hai lần của giao dịch, viết theo thứ tự byte mà explorer hiển thị."""
    return b2lx(tx.GetTxid())


def raw_hex(tx):
    return b2x(tx.serialize())


def broadcast_tx(tx):
    """Gửi giao dịch đã ký lên testnet4. Trả về txid do node xác nhận."""
    return common.broadcast(raw_hex(tx))


def print_summary(tx, input_value):
    """In các con số chính của giao dịch: output, phí, kích thước, mật độ phí."""
    size = len(tx.serialize())
    output_value = sum(txout.nValue for txout in tx.vout)
    fee = input_value - output_value
    print(f"  TXID (tính tại máy): {txid_of(tx)}")
    for index, txout in enumerate(tx.vout):
        address = CBitcoinAddress.from_scriptPubKey(txout.scriptPubKey)
        print(f"  Output {index}: {txout.nValue} sat -> {address}")
    print(f"  Input {input_value} sat - output {output_value} sat = phí {fee} sat")
    print(f"  Kích thước {size} byte, mật độ phí {fee / size:.2f} sat/byte")
    print(f"  Giao dịch thô (hex): {raw_hex(tx)}")
