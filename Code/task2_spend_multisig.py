"""
Task 2 - Bước 3: tiêu (mở khóa) số coin đang bị khóa ở địa chỉ multisig 2-of-2 (P2SH).

    Ổ khóa của UTXO (scriptPubKey): OP_HASH160 <HASH160(redeem script)> OP_EQUAL
    Chìa khóa ta đưa ra (scriptSig): OP_0 <chữ ký 1> <chữ ký 2> <redeem script>
    Redeem script:                   OP_2 <pubKey1> <pubKey2> OP_2 OP_CHECKMULTISIG

Node kiểm tra hai lớp: (1) redeem script ta đưa ra có băm ra đúng hash trong ổ khóa không,
(2) chạy chính redeem script đó: phải có đủ 2 chữ ký hợp lệ, đúng thứ tự 2 public key.

Chạy thử, KHÔNG gửi:      python task2_spend_multisig.py
Gửi thật lên testnet4:    python task2_spend_multisig.py --broadcast
Tùy chọn:                 --to ĐỊA_CHỈ      (mặc định: địa chỉ P2PKH trong keys/p2pkh.json)
                          --amount SATOSHI  (mặc định: gửi hết; có thì phần dư quay về địa chỉ multisig)
"""
import sys

import common  # import trước bitcoin.wallet để chọn mạng testnet
from bitcoin.core import x
from bitcoin.core.script import CScript
from bitcoin.wallet import CBitcoinSecret, P2SHBitcoinAddress

from script_trace import print_trace
from transactions import (
    broadcast_tx,
    create_signed_transaction,
    create_txin,
    create_txout,
    print_summary,
    verify_input,
)


def main():
    args = common.parse_spend_arguments(__doc__)

    # Private keys and multisig address from the previous step
    keys = common.load_keys("multisig.json")
    private_key1 = CBitcoinSecret(keys["wif1"])
    private_key2 = CBitcoinSecret(keys["wif2"])
    redeem_script = CScript(x(keys["redeem_script"]))
    address = P2SHBitcoinAddress.from_redeemScript(redeem_script)
    print("=== Task 2: tiêu coin từ địa chỉ multisig 2-of-2", address, "===")

    # Create a transaction input (UTXO)
    utxo = common.pick_utxo(str(address))
    txid = utxo["txid"]            # Transaction ID of the UTXO you want to spend
    output_index = utxo["vout"]    # Index of the output in the transaction
    txin = create_txin(txid, output_index)

    # Ổ khóa đang nằm trên chuỗi chỉ chứa HASH của redeem script, không chứa public key nào.
    previous_output = common.get_output(txid, output_index)
    if previous_output["value"] != utxo["value"]:
        sys.exit("[DỪNG] Giá trị UTXO không khớp với output của giao dịch trước.")
    script_pubkey = CScript(x(previous_output["scriptpubkey"]))
    if script_pubkey != address.to_scriptPubKey():
        sys.exit("[DỪNG] scriptPubKey trên chuỗi không khớp với redeem script trong keys/multisig.json.")
    print(f"Tiêu UTXO {txid}:{output_index} ({utxo['value']} sat)")
    print("  scriptPubKey trên chuỗi:", common.asm(script_pubkey))
    print("  redeem script:          ", common.asm(redeem_script))

    # Create a transaction output to the desired destination
    destination_address = args.to or common.load_keys("p2pkh.json")["address"]
    outputs, _fee = common.plan_outputs(
        utxo["value"], common.INPUT_SIZE_MULTISIG_2OF2, destination_address, args.amount, str(address)
    )
    txouts = [create_txout(amount_to_send, recipient) for recipient, amount_to_send in outputs]

    # Create the transaction: cần CẢ HAI private key, đúng thứ tự public key trong redeem script.
    tx = create_signed_transaction([txin], txouts, [private_key1, private_key2], redeem_script)
    print("Giao dịch đã ký:")
    print_summary(tx, utxo["value"])
    print("  scriptSig:", common.asm(tx.vin[0].scriptSig))

    # Tự kiểm tra như một node trước khi gửi: scriptSig + scriptPubKey, rồi redeem script.
    print("Chạy script từng bước:")
    print_trace(tx, 0, script_pubkey)
    valid, reason = verify_input(tx, 0, script_pubkey)
    if not valid:
        sys.exit(f"[DỪNG] VerifyScript từ chối giao dịch: {reason}")
    print("[OK] VerifyScript: scriptSig (2 chữ ký + redeem script) mở được scriptPubKey.")

    # Broadcast the transaction
    if not args.broadcast:
        print("Đây là chạy thử, chưa gửi gì lên mạng. Thêm --broadcast để gửi thật.")
        return
    try:
        sent_txid = broadcast_tx(tx)
    except common.BroadcastError as error:
        sys.exit(f"[DỪNG] Node từ chối giao dịch: {error}")
    common.log_tx("Task 2 - mở khóa multisig", sent_txid, f"P2SH 2-of-2 {address} -> {destination_address}")
    print("[OK] Đã broadcast. TXID:", sent_txid)
    print("     Xem tại:", common.tx_url(sent_txid))


if __name__ == "__main__":
    main()
