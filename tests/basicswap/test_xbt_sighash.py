#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Basicswap developers
# Distributed under the MIT software license, see the accompanying
# file LICENSE or http://www.opensource.org/licenses/mit-license.php.

"""The unified sighash against Bitcoin Knots' own vectors.

data/xbt_unified_sighash.json is src/test/data/unified_sighash.json from Bitcoin Knots
(MIT licence), unchanged. Rows for taproot script types are not ours to compute and are skipped.
"""

import json
import os
import unittest

from basicswap.contrib.test_framework.messages import CTransaction, from_hex
from basicswap.interface.xbt.sighash import (
    SCRIPT_TYPE_BASE,
    SCRIPT_TYPE_WITNESS_V0,
    SIGHASH_ALL,
    SIGHASH_UNIFIED,
    unified_signature_hash,
)

VECTORS = os.path.join(os.path.dirname(__file__), "data", "xbt_unified_sighash.json")


class Test(unittest.TestCase):
    def test_knots_vectors(self):
        with open(VECTORS) as fp:
            rows = json.load(fp)[1:]
        checked = {SCRIPT_TYPE_BASE: 0, SCRIPT_TYPE_WITNESS_V0: 0}
        for script_code, raw_tx, input_n, hash_type, script_type, spent, expect in rows:
            if script_type not in checked:
                continue
            tx = from_hex(CTransaction(), raw_tx)
            spent_outputs = [(v, bytes.fromhex(s)) for v, s in spent]
            got = unified_signature_hash(
                bytes.fromhex(script_code),
                tx,
                input_n,
                hash_type & 0xFF,
                script_type,
                spent_outputs,
            )
            self.assertEqual(got.hex(), expect, (raw_tx, input_n, hash_type))
            checked[script_type] += 1
        self.assertGreater(checked[SCRIPT_TYPE_BASE], 10)
        self.assertGreater(checked[SCRIPT_TYPE_WITNESS_V0], 10)

    def test_refuses_what_it_cannot_sign(self):
        tx = CTransaction()
        with self.assertRaises(ValueError):
            unified_signature_hash(b"", tx, 0, SIGHASH_ALL, SCRIPT_TYPE_WITNESS_V0, [])
        with self.assertRaises(ValueError):
            unified_signature_hash(b"", tx, 0, SIGHASH_ALL | SIGHASH_UNIFIED, 2, [])


if __name__ == "__main__":
    unittest.main()
