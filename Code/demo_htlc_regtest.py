"""Phụ lục Lab 02: demo hai nhánh Bitcoin HTLC trên Bitcoin Core regtest qua Docker."""

import hashlib
import json
import secrets
import subprocess

from bitcoin import SelectParams
from bitcoin.core import CMutableTransaction
from bitcoin.core.script import (
    OP_0, OP_1, OP_CHECKLOCKTIMEVERIFY, OP_CHECKSIG, OP_DROP,
    OP_ELSE, OP_ENDIF, OP_EQUALVERIFY, OP_IF, OP_SHA256, CScript,
)
from bitcoin.wallet import CBitcoinSecret, P2PKHBitcoinAddress, P2SHBitcoinAddress

from transactions import create_txin, create_txout, raw_hex, sign_input

FUNDING_SAT = 100_000
SPEND_FEE_SAT = 1_000


def redeem_script(secret_hash, claim_key, refund_key, refund_height):
    return CScript([
        OP_IF,
        OP_SHA256, secret_hash, OP_EQUALVERIFY, claim_key, OP_CHECKSIG,
        OP_ELSE,
        refund_height, OP_CHECKLOCKTIMEVERIFY, OP_DROP, refund_key, OP_CHECKSIG,
        OP_ENDIF,
    ])


def spend(outpoint, script, signing_key, destination, *, preimage=None, lock_time=0):
    txin = create_txin(*outpoint)
    if preimage is None:
        # CLTV yêu cầu input không có sequence cuối cùng (0xffffffff).
        txin.nSequence = 0xfffffffe
    txout = create_txout(FUNDING_SAT - SPEND_FEE_SAT, destination)
    tx = CMutableTransaction([txin], [txout], nLockTime=lock_time)
    signature = sign_input(tx, 0, script, signing_key)
    unlock = [signature, OP_0] if preimage is None else [signature, preimage, OP_1]
    tx.vin[0].scriptSig = CScript([*unlock, script])
    return tx


def main():
    SelectParams("regtest")
    container = subprocess.check_output([
        "docker", "run", "--detach", "--rm", "--network", "none",
        "bitcoin/bitcoin:29.0", "bitcoind", "-regtest", "-txindex=1", "-fallbackfee=0.00001",
    ], text=True, timeout=120).strip()

    def rpc(*args):
        return subprocess.check_output([
            "docker", "exec", container, "bitcoin-cli", "-datadir=/home/bitcoin/.bitcoin",
            "-regtest", *map(str, args),
        ], text=True, timeout=45).strip()

    def check(tx, *, allowed, label, reason=None):
        result = json.loads(rpc("testmempoolaccept", json.dumps([raw_hex(tx)])))[0]
        rejection = result.get("reject-reason", "")
        if result["allowed"] != allowed or (reason and reason.lower() not in rejection.lower()):
            raise RuntimeError(f"{label}: kết quả khác mong đợi: {result}")
        print(f"[OK] {label}: {rejection or 'node chấp nhận'}")

    try:
        rpc("-rpcwait", "getblockcount")
        rpc("createwallet", "htlc-demo")
        miner = rpc("getnewaddress")
        rpc("generatetoaddress", 101, miner)

        alice = CBitcoinSecret.from_secret_bytes(secrets.token_bytes(32))
        bob = CBitcoinSecret.from_secret_bytes(secrets.token_bytes(32))
        preimage = secrets.token_bytes(32)
        refund_height = int(rpc("getblockcount")) + 5
        script = redeem_script(hashlib.sha256(preimage).digest(), bob.pub, alice.pub, refund_height)
        address = str(P2SHBitcoinAddress.from_redeemScript(script))
        alice_address = str(P2PKHBitcoinAddress.from_pubkey(alice.pub))
        bob_address = str(P2PKHBitcoinAddress.from_pubkey(bob.pub))

        outpoints = []
        for _ in range(2):
            txid = rpc("sendtoaddress", address, "0.001")
            rpc("generatetoaddress", 1, miner)
            outputs = json.loads(rpc("getrawtransaction", txid, "true"))["vout"]
            index = next(o["n"] for o in outputs if o["scriptPubKey"].get("address") == address)
            outpoints.append((txid, index))
        claim_out, refund_out = outpoints

        wrong_secret = bytes([preimage[0] ^ 1]) + preimage[1:]
        check(spend(claim_out, script, bob, bob_address, preimage=wrong_secret),
              allowed=False, label="Bob + sai bí mật", reason="equalverify")
        check(spend(claim_out, script, alice, alice_address, preimage=preimage),
              allowed=False, label="Alice + đúng bí mật nhưng sai khóa nhận", reason="script-verify")
        refund = spend(refund_out, script, alice, alice_address, lock_time=refund_height)
        check(refund, allowed=False, label="Alice hoàn trước hạn", reason="non-final")

        claim = spend(claim_out, script, bob, bob_address, preimage=preimage)
        check(claim, allowed=True, label="Bob nhận bằng bí mật và chữ ký đúng")
        claim_txid = rpc("sendrawtransaction", raw_hex(claim))
        rpc("generatetoaddress", refund_height - int(rpc("getblockcount")), miner)

        check(refund, allowed=True, label="Alice hoàn sau hạn")
        refund_txid = rpc("sendrawtransaction", raw_hex(refund))
        rpc("generatetoaddress", 1, miner)
        for label, txid in (("Claim", claim_txid), ("Refund", refund_txid)):
            details = json.loads(rpc("getrawtransaction", txid, "true"))
            if details.get("confirmations", 0) < 1:
                raise RuntimeError(f"{label} chưa xác nhận: {txid}")
            print(f"{label} đã xác nhận trên regtest: {txid}")
    finally:
        subprocess.run(["docker", "stop", container], stdout=subprocess.DEVNULL, check=True, timeout=30)


if __name__ == "__main__":
    main()
