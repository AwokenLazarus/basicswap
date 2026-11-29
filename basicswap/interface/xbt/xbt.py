# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Basicswap developers
# Distributed under the MIT software license, see the accompanying
# file LICENSE or http://www.opensource.org/licenses/mit-license.php.

"""Bitcoin on BLAKE2b proof of work (XBT).

Script, addresses and wallet RPC are Bitcoin's. One thing differs for a swap: every signature
this interface makes or accepts for a swap transaction opts in to the unified sighash
(SIGHASH_ALL | SIGHASH_UNIFIED), so no swap transaction can be replayed on the SHA-256 chain
that shares the history up to the fork.
"""

from coincurve.keys import PrivateKey, PublicKey
from coincurve.types import ffi

from basicswap.chainparams import Coins
from basicswap.contrib.test_framework.script import CScript, OP_0
from basicswap.interface.btc.btc import BTCInterface
from basicswap.interface.xbt.sighash import (
    SCRIPT_TYPE_WITNESS_V0,
    SIGHASH_ALL,
    SIGHASH_UNIFIED,
    unified_signature_hash,
)
from basicswap.util.crypto import sha256
from coincurve.ecdsaotves import (
    ecdsaotves_dec_sig,
    ecdsaotves_enc_sign,
    ecdsaotves_enc_verify,
)

SWAP_HASH_TYPE = SIGHASH_ALL | SIGHASH_UNIFIED


class XBTInterface(BTCInterface):
    @staticmethod
    def coin_type():
        return Coins.XBT

    def swapSigHash(
        self, tx_bytes: bytes, input_n: int, prevout_script: bytes, prevout_value: int
    ) -> bytes:
        """The message a swap signature signs: the one input of a transaction that spends a
        P2WSH swap output. The unified sighash commits to every spent output, and the only one
        known here is the swap output, so a transaction with more inputs is refused."""
        tx = self.loadTx(tx_bytes)
        if len(tx.vin) != 1 or input_n != 0:
            raise ValueError("XBT swap signatures cover single-input transactions only")
        spent_script = CScript([OP_0, sha256(prevout_script)])
        return unified_signature_hash(
            prevout_script,
            tx,
            input_n,
            SWAP_HASH_TYPE,
            SCRIPT_TYPE_WITNESS_V0,
            [(prevout_value, bytes(spent_script))],
        )

    def signTx(
        self,
        key_bytes: bytes,
        tx_bytes: bytes,
        input_n: int,
        prevout_script: bytes,
        prevout_value: int,
    ) -> bytes:
        sig_hash = self.swapSigHash(tx_bytes, input_n, prevout_script, prevout_value)

        eck = PrivateKey(key_bytes)
        for i in range(10000):
            # Grind for low-R value
            if i == 0:
                nonce = (ffi.NULL, ffi.NULL)
            else:
                extra_entropy = i.to_bytes(4, "little") + (b"\0" * 28)
                nonce = (ffi.NULL, ffi.new("unsigned char [32]", extra_entropy))
            sig = eck.sign(sig_hash, hasher=None, custom_nonce=nonce)
            if len(sig) < 71:
                return sig + bytes((SWAP_HASH_TYPE,))
        raise RuntimeError("sign failed.")

    def signTxOtVES(
        self,
        key_sign: bytes,
        pubkey_encrypt: bytes,
        tx_bytes: bytes,
        input_n: int,
        prevout_script: bytes,
        prevout_value: int,
    ) -> bytes:
        sig_hash = self.swapSigHash(tx_bytes, input_n, prevout_script, prevout_value)
        return ecdsaotves_enc_sign(key_sign, pubkey_encrypt, sig_hash)

    def verifyTxOtVES(
        self,
        tx_bytes: bytes,
        ct: bytes,
        Ks: bytes,
        Ke: bytes,
        input_n: int,
        prevout_script: bytes,
        prevout_value,
    ):
        sig_hash = self.swapSigHash(tx_bytes, input_n, prevout_script, prevout_value)
        return ecdsaotves_enc_verify(Ks, Ke, sig_hash, ct)

    def decryptOtVES(self, k: bytes, esig: bytes) -> bytes:
        return ecdsaotves_dec_sig(k, esig) + bytes((SWAP_HASH_TYPE,))

    def verifyTxSig(
        self,
        tx_bytes: bytes,
        sig: bytes,
        K: bytes,
        input_n: int,
        prevout_script: bytes,
        prevout_value: int,
    ) -> bool:
        # Only the replay-protected type is accepted: a counterparty's legacy signature would
        # be valid on this chain and on the SHA-256 chain alike.
        if isinstance(sig, bytes) is False or len(sig) < 1:
            return False
        if sig[-1] != SWAP_HASH_TYPE:
            return False
        try:
            sig_hash = self.swapSigHash(
                tx_bytes, input_n, prevout_script, prevout_value
            )
        except ValueError:
            return False
        return PublicKey(K).verify(sig[:-1], sig_hash, hasher=None)
