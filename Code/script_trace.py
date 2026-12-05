"""
script_trace.py - Chạy lại scriptSig + scriptPubKey từng lệnh một và in stack sau mỗi bước.

Đây là trình thông dịch tối giản để MINH HỌA cách node kiểm tra một input; nó chỉ hỗ trợ
đúng các opcode mà lab dùng. Kết luận chính thức "hợp lệ / không hợp lệ" vẫn do
VerifyScript của python-bitcoinlib (transactions.verify_input) và các node trên mạng đưa ra.

Cách node kiểm tra một input:
  1. chạy scriptSig (chìa khóa, do người tiêu đưa)   -> để lại dữ liệu trên stack;
  2. chạy scriptPubKey (ổ khóa, nằm sẵn trong UTXO)  -> đỉnh stack phải là TRUE;
  3. riêng P2SH: lấy redeem script ra khỏi stack và chạy tiếp nó -> đỉnh stack phải là TRUE.
"""
import common  # noqa: F401  (import trước để chọn mạng testnet)

from bitcoin.core import Hash160
from bitcoin.core.key import CPubKey
from bitcoin.core.script import (
    OP_CHECKMULTISIG,
    OP_CHECKSIG,
    OP_DUP,
    OP_EQUAL,
    OP_EQUALVERIFY,
    OP_HASH160,
    CScript,
    CScriptOp,
    SignatureHash,
)

TRUE, FALSE = b"\x01", b""


class ScriptFailed(Exception):
    """Script dừng giữa chừng: giao dịch không hợp lệ."""


def _name_items(script_sig, script_pubkey):
    """Đặt tên dễ đọc (sig, pubKey, redeemScript...) cho các khối dữ liệu trong script."""
    names = {}
    is_p2sh = script_pubkey.is_p2sh()
    pushes = [data for _, data, _ in script_sig.raw_iter() if data]

    key_sources = list(pushes)
    if is_p2sh and pushes:
        redeem_script = pushes.pop()
        names[redeem_script] = "redeemScript"
        key_sources = [data for _, data, _ in CScript(redeem_script).raw_iter() if data]

    signatures = [data for data in pushes if data[:1] == b"\x30"]
    public_keys = [data for data in key_sources if len(data) == 33 and data[0] in (2, 3)]
    for group, label in ((signatures, "sig"), (public_keys, "pubKey")):
        for number, data in enumerate(group, start=1):
            names.setdefault(data, f"{label}{number}" if is_p2sh else label)

    for _, data, _ in script_pubkey.raw_iter():
        if data and len(data) == 20:
            names.setdefault(data, "scriptHash" if is_p2sh else "pubKeyHash")
    return names


class _Tracer:
    def __init__(self, tx, input_index, names):
        self.tx = tx
        self.input_index = input_index
        self.names = names
        self.stack = []  # mỗi phần tử: (dữ liệu, tên hiển thị)
        self.current = ""  # lệnh đang chạy, để báo lỗi cho rõ
        self.rows = []   # mỗi dòng: (giai đoạn, lệnh, stack sau lệnh)

    def _label(self, data):
        if data in self.names:
            return self.names[data]
        if data == b"":
            return "0"
        if len(data) == 1:
            return str(data[0])
        return data.hex()[:8] + ".."

    def _pop(self):
        if not self.stack:
            raise ScriptFailed(f"{self.current} cần thêm phần tử nhưng stack đã rỗng")
        return self.stack.pop()

    def _pop_number(self):
        return int.from_bytes(self._pop()[0], "little")

    def _record(self, phase, command):
        self.rows.append((phase, command, ", ".join(label for _, label in self.stack) or "(rỗng)"))

    def _check_signature(self, signature, public_key, script_code):
        if not signature:
            return False
        sighash = SignatureHash(script_code, self.tx, self.input_index, signature[-1])
        return CPubKey(public_key).verify(sighash, signature[:-1])

    def top_is_true(self):
        return bool(self.stack) and any(self.stack[-1][0])

    def run(self, script, phase):
        for opcode, data, _ in script.raw_iter():
            op = CScriptOp(opcode)
            self.current = str(op)
            if data is not None:  # lệnh đẩy dữ liệu (OP_0 đẩy một chuỗi rỗng)
                self.stack.append((data, self._label(data)))
                command = "OP_0" if opcode == 0 else f"<{self._label(data)}>"
            elif op.is_small_int():  # OP_1 ... OP_16 đẩy số tương ứng
                number = op.decode_op_n()
                self.stack.append((bytes([number]), str(number)))
                command = f"OP_{number}"
            elif opcode == OP_DUP:
                item = self._pop()
                self.stack += [item, item]
                command = "OP_DUP"
            elif opcode == OP_HASH160:
                item, label = self._pop()
                self.stack.append((Hash160(item), f"HASH160({label})"))
                command = "OP_HASH160"
            elif opcode in (OP_EQUAL, OP_EQUALVERIFY):
                (right, _), (left, _) = self._pop(), self._pop()
                if opcode == OP_EQUAL:
                    self.stack.append((TRUE, "TRUE") if left == right else (FALSE, "FALSE"))
                    command = "OP_EQUAL"
                else:
                    command = "OP_EQUALVERIFY"
                    if left != right:
                        self._record(phase, command)
                        raise ScriptFailed("OP_EQUALVERIFY thấy hai giá trị trên đỉnh stack khác nhau")
            elif opcode == OP_CHECKSIG:
                (public_key, _), (signature, _) = self._pop(), self._pop()
                valid = self._check_signature(signature, public_key, script)
                self.stack.append((TRUE, "TRUE") if valid else (FALSE, "FALSE"))
                command = "OP_CHECKSIG"
            elif opcode == OP_CHECKMULTISIG:
                key_count = self._pop_number()
                public_keys = [self._pop()[0] for _ in range(key_count)][::-1]
                required = self._pop_number()
                signatures = [self._pop()[0] for _ in range(required)][::-1]
                self._pop()  # lỗi lịch sử của OP_CHECKMULTISIG: lấy thừa một phần tử (OP_0 giả)
                # Duyệt khóa theo thứ tự; mỗi chữ ký phải khớp một khóa đứng SAU khóa của chữ ký trước.
                matched, key_index = 0, 0
                for signature in signatures:
                    while key_index < key_count:
                        key_index += 1
                        if self._check_signature(signature, public_keys[key_index - 1], script):
                            matched += 1
                            break
                self.stack.append((TRUE, "TRUE") if matched == required else (FALSE, "FALSE"))
                command = f"OP_CHECKMULTISIG ({matched}/{required} chữ ký khớp)"
            else:
                raise ScriptFailed(f"opcode {op} không được trình minh họa hỗ trợ")
            self._record(phase, command)


def trace_spend(tx, input_index, script_pubkey):
    """Chạy minh họa input `input_index` của `tx` với ổ khóa `script_pubkey`. Trả về (hợp lệ?, các dòng, tên)."""
    script_sig = tx.vin[input_index].scriptSig
    names = _name_items(script_sig, script_pubkey)
    tracer = _Tracer(tx, input_index, names)
    try:
        tracer.run(script_sig, "scriptSig")
        stack_after_script_sig = list(tracer.stack)
        tracer.run(script_pubkey, "scriptPubKey")
        valid = tracer.top_is_true()
        if valid and script_pubkey.is_p2sh():
            # P2SH: hash đã khớp. Quay lại stack sau scriptSig, lấy redeem script ra và chạy nó.
            tracer.stack = stack_after_script_sig
            redeem_script = CScript(tracer._pop()[0])
            tracer._record("P2SH", "hash khớp: lấy redeemScript ra chạy")
            tracer.run(redeem_script, "redeemScript")
            valid = tracer.top_is_true()
    except ScriptFailed as error:
        tracer.rows.append(("DỪNG", str(error), None))
        valid = False
    return valid, tracer.rows, names


def print_trace(tx, input_index, script_pubkey):
    """In bảng trace và trả về kết luận hợp lệ / không hợp lệ của trình minh họa."""
    valid, rows, names = trace_spend(tx, input_index, script_pubkey)
    width = max(len(command) for _, command, stack in rows if stack is not None)
    print(f"  {'Giai đoạn':<13}{'Lệnh':<{width + 2}}Stack sau lệnh (đỉnh ở bên phải)")
    for phase, command, stack in rows:
        if stack is None:  # dòng báo script dừng giữa chừng
            print(f"  {phase:<13}{command}")
        else:
            print(f"  {phase:<13}{command:<{width + 2}}{stack}")
    print("  Kết quả:", "đỉnh stack là TRUE -> HỢP LỆ" if valid else "KHÔNG HỢP LỆ")
    print("  Chú thích:")
    for data, name in sorted(names.items(), key=lambda pair: pair[1]):
        print(f"    {name:<13}= {data.hex()} ({len(data)} byte)")
    return valid
