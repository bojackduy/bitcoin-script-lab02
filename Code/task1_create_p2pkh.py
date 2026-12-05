"""
Task 1 - Bước 1: sinh khóa và địa chỉ P2PKH (Pay-to-Public-Key-Hash).

    private key (32 byte ngẫu nhiên)
        --[nhân với điểm sinh của đường cong secp256k1]--> public key (33 byte)
        --[SHA-256 rồi RIPEMD-160, gọi chung là HASH160]--> public key hash (20 byte)
        --[thêm byte mạng + checksum, mã hóa Base58]------> địa chỉ m... / n...

Chạy một lần duy nhất:   python task1_create_p2pkh.py
"""
import os

import common  # import trước bitcoin.wallet để chọn mạng testnet
from bitcoin.core import Hash160
from bitcoin.wallet import CBitcoinSecret, P2PKHBitcoinAddress


def main():
    # Generate a random private key
    private_key = CBitcoinSecret.from_secret_bytes(os.urandom(32))

    # Derive the public key and Bitcoin address
    public_key = private_key.pub
    address = P2PKHBitcoinAddress.from_pubkey(public_key)

    # Ổ khóa mà mọi khoản tiền gửi tới địa chỉ này sẽ mang theo.
    script_pubkey = address.to_scriptPubKey()

    path = common.save_keys(
        "p2pkh.json",
        {
            "network": common.NETWORK,
            "wif": str(private_key),
            "public_key": public_key.hex(),
            "public_key_hash": Hash160(public_key).hex(),
            "address": str(address),
            "script_pubkey": script_pubkey.hex(),
        },
    )

    print("=== Task 1: tạo địa chỉ P2PKH ===")
    print("Public Key:", public_key.hex())
    print("Public Key Hash (HASH160):", Hash160(public_key).hex())
    print("Bitcoin Address:", address)
    print("scriptPubKey (ổ khóa):", common.asm(script_pubkey))
    print("scriptPubKey (hex):", script_pubkey.hex())
    print("Đã lưu khóa vào:", path)
    print()
    print("Bước tiếp theo: dùng faucet testnet4 gửi coin tới địa chỉ trên, rồi theo dõi tại")
    print(" ", common.address_url(str(address)))


if __name__ == "__main__":
    main()
