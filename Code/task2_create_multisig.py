"""
Task 2 - Bước 1: tạo redeem script multisig 2-of-2 và địa chỉ P2SH (Pay-to-Script-Hash).

    redeem script = OP_2 <pubKey1> <pubKey2> OP_2 OP_CHECKMULTISIG
                    ("cần 2 chữ ký, trong 2 khóa sau đây")
    địa chỉ P2SH  = Base58( byte mạng + HASH160(redeem script) + checksum )  -> 2...
    scriptPubKey  = OP_HASH160 <HASH160(redeem script)> OP_EQUAL

Người gửi chỉ cần địa chỉ 2...; họ không cần biết bên trong là luật 2-of-2.
Redeem script chỉ xuất hiện trên chuỗi khi tiền được tiêu.

Chạy một lần duy nhất:   python task2_create_multisig.py
"""
import os

import common  # import trước bitcoin.wallet để chọn mạng testnet
from bitcoin.core import Hash160
from bitcoin.core.script import OP_2, OP_CHECKMULTISIG, CScript
from bitcoin.wallet import CBitcoinSecret, P2SHBitcoinAddress


def main():
    # Generate two random private keys (ngoài thực tế mỗi khóa do một người / một thiết bị giữ)
    private_key1 = CBitcoinSecret.from_secret_bytes(os.urandom(32))
    private_key2 = CBitcoinSecret.from_secret_bytes(os.urandom(32))

    # Derive the public keys
    public_key1 = private_key1.pub
    public_key2 = private_key2.pub

    # Create a 2-of-2 multisig redeem script. Chỉ cần PUBLIC key để tạo luật và địa chỉ.
    redeem_script = CScript([OP_2, public_key1, public_key2, OP_2, OP_CHECKMULTISIG])

    # Create a P2SH address from the redeem script
    address = P2SHBitcoinAddress.from_redeemScript(redeem_script)
    script_pubkey = address.to_scriptPubKey()

    path = common.save_keys(
        "multisig.json",
        {
            "network": common.NETWORK,
            "wif1": str(private_key1),
            "wif2": str(private_key2),
            "public_key1": public_key1.hex(),
            "public_key2": public_key2.hex(),
            # Phải giữ redeem script: mất nó thì không tiêu được tiền dù còn đủ hai private key.
            "redeem_script": redeem_script.hex(),
            "redeem_script_hash": Hash160(redeem_script).hex(),
            "address": str(address),
            "script_pubkey": script_pubkey.hex(),
        },
    )

    print("=== Task 2: tạo địa chỉ multisig 2-of-2 (P2SH) ===")
    print("Public Key 1:", public_key1.hex())
    print("Public Key 2:", public_key2.hex())
    print("Redeem Script:", common.asm(redeem_script))
    print(f"Redeem Script (hex, {len(redeem_script)} byte):", redeem_script.hex())
    print("Redeem Script Hash (HASH160):", Hash160(redeem_script).hex())
    print("Multisig Address:", address)
    print("scriptPubKey (ổ khóa):", common.asm(script_pubkey))
    print("Đã lưu khóa vào:", path)
    print()
    print("Bước tiếp theo: khóa tiền vào địa chỉ trên (python task1_spend_p2pkh.py --broadcast")
    print("hoặc faucet), rồi theo dõi tại")
    print(" ", common.address_url(str(address)))


if __name__ == "__main__":
    main()
