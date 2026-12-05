"""
demo_attacks.py - Thử các cách tiêu tiền SAI để thấy ổ khóa thực sự chặn được chúng.

Mỗi kịch bản dựng một giao dịch rồi chạy script kiểm tra như một node sẽ làm.
Bản đúng phải HỢP LỆ; mọi bản sai phải BỊ TỪ CHỐI. Chương trình kết thúc với mã lỗi
nếu có kịch bản nào cho kết quả khác mong đợi.

    python demo_attacks.py            # offline: khóa ngẫu nhiên + UTXO giả, không cần mạng hay coin
    python demo_attacks.py --online   # dùng khóa và UTXO thật trong keys/, đồng thời gửi các bản SAI
                                      # lên testnet4 để xem node từ chối ra sao
                                      # (bản đúng không bao giờ được gửi ở đây, nên không tốn coin)
"""
import argparse
import os
import sys

import common  # import trước bitcoin.wallet để chọn mạng testnet
from bitcoin.core import x
from bitcoin.core.script import OP_2, OP_CHECKMULTISIG, CScript
from bitcoin.wallet import CBitcoinSecret, P2PKHBitcoinAddress, P2SHBitcoinAddress

from script_trace import trace_spend
from transactions import (
    broadcast_tx,
    create_signed_transaction,
    create_txin,
    create_txout,
    sign_input,
    verify_input,
)


def new_key():
    return CBitcoinSecret.from_secret_bytes(os.urandom(32))


def p2pkh_address(private_key):
    return P2PKHBitcoinAddress.from_pubkey(private_key.pub)


def multisig_redeem_script(public_key1, public_key2):
    return CScript([OP_2, public_key1, public_key2, OP_2, OP_CHECKMULTISIG])


def p2pkh_scenarios(utxo, owner_key, destination):
    """Các cách thử tiêu một UTXO P2PKH. Trả về (ổ khóa, [(tên, giao dịch, có hợp lệ không)])."""
    script_pubkey = p2pkh_address(owner_key).to_scriptPubKey()
    thief_key = new_key()
    amount = utxo["value"] - common.estimate_fee(common.INPUT_SIZE_P2PKH, 1)

    def build(private_keys):
        txin = create_txin(utxo["txid"], utxo["vout"])
        return create_signed_transaction([txin], [create_txout(amount, destination)], private_keys)

    # Kẻ trộm biết public key của chủ (nó lộ ra sau lần tiêu đầu tiên) nhưng không có private key.
    forged_signature = build([owner_key])
    forged_signature.vin[0].scriptSig = CScript(
        [sign_input(forged_signature, 0, script_pubkey, thief_key), owner_key.pub]
    )

    # Chữ ký của chủ là thật, nhưng ai đó sửa địa chỉ nhận trước khi giao dịch tới thợ đào.
    redirected = build([owner_key])
    redirected.vout[0] = create_txout(amount, str(p2pkh_address(thief_key)))

    return script_pubkey, [
        ("Chủ khóa ký đúng", build([owner_key]), True),
        ("Kẻ trộm ký bằng khóa riêng và đưa public key của chính mình", build([thief_key]), False),
        ("Kẻ trộm đưa public key của chủ nhưng chữ ký của mình", forged_signature, False),
        ("Chữ ký thật, nhưng địa chỉ nhận bị sửa sau khi ký", redirected, False),
    ]


def multisig_scenarios(utxo, key1, key2, redeem_script, destination):
    """Các cách thử tiêu một UTXO multisig 2-of-2. Trả về (ổ khóa, [(tên, giao dịch, có hợp lệ không)])."""
    script_pubkey = P2SHBitcoinAddress.from_redeemScript(redeem_script).to_scriptPubKey()
    thief1, thief2 = new_key(), new_key()
    thief_redeem_script = multisig_redeem_script(thief1.pub, thief2.pub)
    amount = utxo["value"] - common.estimate_fee(common.INPUT_SIZE_MULTISIG_2OF2, 1)

    def build(private_keys, redeem=redeem_script):
        txin = create_txin(utxo["txid"], utxo["vout"])
        return create_signed_transaction([txin], [create_txout(amount, destination)], private_keys, redeem)

    without_dummy = build([key1, key2])
    without_dummy.vin[0].scriptSig = CScript(
        [
            sign_input(without_dummy, 0, redeem_script, key1),
            sign_input(without_dummy, 0, redeem_script, key2),
            redeem_script,
        ]
    )

    return script_pubkey, [
        ("Đủ 2 chữ ký, đúng thứ tự", build([key1, key2]), True),
        ("Chỉ có chữ ký của khóa 1", build([key1]), False),
        ("Chỉ có chữ ký của khóa 2", build([key2]), False),
        ("Khóa 1 ký hai lần", build([key1, key1]), False),
        ("Đủ 2 chữ ký nhưng đảo thứ tự", build([key2, key1]), False),
        ("Đủ 2 chữ ký nhưng thiếu phần tử giả OP_0", without_dummy, False),
        ("Hai khóa của kẻ trộm ký, kèm redeem script thật", build([thief1, thief2]), False),
        ("Kẻ trộm đưa redeem script của riêng mình", build([thief1, thief2], thief_redeem_script), False),
    ]


def run(title, script_pubkey, scenarios, online):
    """Chạy một nhóm kịch bản. Trả về True nếu mọi kịch bản cho đúng kết quả mong đợi."""
    print(f"\n=== {title} ===")
    print("Ổ khóa (scriptPubKey):", common.asm(script_pubkey))
    all_as_expected = True
    for number, (name, tx, expected_valid) in enumerate(scenarios, start=1):
        valid, reason = verify_input(tx, 0, script_pubkey)
        traced_valid, _, _ = trace_spend(tx, 0, script_pubkey)
        as_expected = valid == expected_valid and traced_valid == expected_valid
        all_as_expected = all_as_expected and as_expected

        verdict = "HỢP LỆ" if valid else "BỊ TỪ CHỐI"
        mark = "[OK]" if as_expected else "[SAI MONG ĐỢI]"
        print(f"{number}. {name}")
        print(f"   {mark} VerifyScript: {verdict}" + ("" if valid else f" ({reason})"))

        if online and not valid:
            try:
                txid = broadcast_tx(tx)
            except common.BroadcastError as error:
                print(f"   [OK] Node testnet4 từ chối: {error}")
            else:
                all_as_expected = False
                print(f"   [SAI MONG ĐỢI] Node chấp nhận giao dịch {txid}")
    return all_as_expected


def largest_utxo(address):
    utxos = common.get_utxos(address)
    return max(utxos, key=lambda utxo: utxo["value"]) if utxos else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--online", action="store_true", help="dùng khóa + UTXO thật và gửi các bản sai lên testnet4")
    args = parser.parse_args()

    if args.online:
        p2pkh = common.load_keys("p2pkh.json")
        multisig = common.load_keys("multisig.json")
        owner_key = CBitcoinSecret(p2pkh["wif"])
        key1, key2 = CBitcoinSecret(multisig["wif1"]), CBitcoinSecret(multisig["wif2"])
        redeem_script = CScript(x(multisig["redeem_script"]))
        p2pkh_destination, multisig_destination = multisig["address"], p2pkh["address"]
        p2pkh_utxo = largest_utxo(p2pkh["address"])
        multisig_utxo = largest_utxo(multisig["address"])
        print("Chế độ online: khóa + UTXO thật; chỉ các giao dịch SAI được gửi lên testnet4.")
    else:
        owner_key, key1, key2 = new_key(), new_key(), new_key()
        redeem_script = multisig_redeem_script(key1.pub, key2.pub)
        p2pkh_destination = multisig_destination = str(p2pkh_address(new_key()))
        p2pkh_utxo = {"txid": os.urandom(32).hex(), "vout": 0, "value": 100_000}
        multisig_utxo = {"txid": os.urandom(32).hex(), "vout": 0, "value": 100_000}
        print("Chế độ offline: khóa ngẫu nhiên + UTXO giả, không gửi gì lên mạng.")

    results = []
    if p2pkh_utxo:
        script_pubkey, scenarios = p2pkh_scenarios(p2pkh_utxo, owner_key, p2pkh_destination)
        results.append(run("Task 1 - P2PKH: ai tiêu được?", script_pubkey, scenarios, args.online))
    else:
        print("\n(Bỏ qua nhóm P2PKH: địa chỉ P2PKH hiện không có UTXO.)")
    if multisig_utxo:
        script_pubkey, scenarios = multisig_scenarios(multisig_utxo, key1, key2, redeem_script, multisig_destination)
        results.append(run("Task 2 - Multisig 2-of-2: ai tiêu được?", script_pubkey, scenarios, args.online))
    else:
        print("\n(Bỏ qua nhóm multisig: địa chỉ multisig hiện không có UTXO.)")

    if not results:
        sys.exit("\n[DỪNG] Không có UTXO nào để thử.")
    if not all(results):
        sys.exit("\n[LỖI] Có kịch bản cho kết quả khác mong đợi.")
    print("\n[OK] Mọi kịch bản đúng mong đợi: chỉ người có đủ khóa hợp lệ mới tiêu được tiền.")


if __name__ == "__main__":
    main()
