# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Basicswap developers
# Distributed under the MIT software license, see the accompanying
# file LICENSE or http://www.opensource.org/licenses/mit-license.php.

"""Unified opt-in signature hash of Bitcoin Knots' BLAKE2b fork (SIGHASH_UNIFIED, 0x20).

Written from doc/unified-sighash.md in Bitcoin Knots. A signature whose hash type carries the
bit signs this message in place of the legacy or BIP143 one, so a node without the fork cannot
verify it: the transaction cannot be replayed on a chain that shares the history.

Script types 0 (bare, P2SH) and 1 (segwit v0) only; a swap never signs a taproot input here.
"""

import struct
from hashlib import sha256

from basicswap.contrib.test_framework.messages import ser_string

SIGHASH_ALL = 0x01
SIGHASH_NONE = 0x02
SIGHASH_SINGLE = 0x03
SIGHASH_UNIFIED = 0x20
SIGHASH_ANYONECANPAY = 0x80

SCRIPT_TYPE_BASE = 0
SCRIPT_TYPE_WITNESS_V0 = 1

_TAG = sha256(b"UnifiedSighash").digest()


def _txout(value: int, script: bytes) -> bytes:
    return struct.pack("<q", value) + ser_string(script)


def unified_signature_hash(
    script_code: bytes,
    tx,
    input_n: int,
    hash_type: int,
    script_type: int,
    spent_outputs,
) -> bytes:
    """spent_outputs: one (value, scriptPubKey) per input of tx, in input order."""
    if not hash_type & SIGHASH_UNIFIED:
        raise ValueError("hash type does not opt in to the unified sighash")
    if hash_type & ~0xFF:
        raise ValueError("hash type is one byte")
    if script_type not in (SCRIPT_TYPE_BASE, SCRIPT_TYPE_WITNESS_V0):
        raise ValueError("unsupported script type")
    if len(spent_outputs) != len(tx.vin):
        raise ValueError("need the spent output of every input")
    if not 0 <= input_n < len(tx.vin):
        raise ValueError("input index out of range")

    output_type = hash_type & 0x1F
    anyonecanpay = bool(hash_type & SIGHASH_ANYONECANPAY)
    txin = tx.vin[input_n]

    msg = bytes((0, hash_type))  # epoch, hash type
    msg += struct.pack("<i", tx.nVersion)
    msg += struct.pack("<I", tx.nLockTime) + b"\x00"  # five bytes
    if not anyonecanpay:
        msg += sha256(b"".join(i.prevout.serialize() for i in tx.vin)).digest()
        msg += sha256(b"".join(struct.pack("<q", v) for v, _ in spent_outputs)).digest()
        msg += sha256(b"".join(ser_string(s) for _, s in spent_outputs)).digest()
        msg += sha256(b"".join(struct.pack("<I", i.nSequence) for i in tx.vin)).digest()
    if output_type not in (SIGHASH_NONE, SIGHASH_SINGLE):
        msg += sha256(b"".join(o.serialize() for o in tx.vout)).digest()
    msg += bytes((script_type,))
    if anyonecanpay:
        msg += txin.prevout.serialize()
        msg += _txout(*spent_outputs[input_n])
        msg += struct.pack("<I", txin.nSequence)
    else:
        msg += struct.pack("<I", input_n)
    msg += ser_string(script_code)
    if output_type == SIGHASH_SINGLE:
        if input_n >= len(tx.vout):
            raise ValueError("SIGHASH_SINGLE without an output at the input's index")
        msg += sha256(tx.vout[input_n].serialize()).digest()

    return sha256(_TAG + _TAG + msg).digest()
