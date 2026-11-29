#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Basicswap developers
# Distributed under the MIT software license, see the accompanying
# file LICENSE or http://www.opensource.org/licenses/mit-license.php.

"""Bitcoin and XBT share their history up to the BLAKE2b fork, and XBT accepts Bitcoin's
signatures.  A Bitcoin swap must not be funded from outputs that are still unspent on XBT:
the funding transaction could be rebroadcast there, and the swap's spends after it."""

import unittest
from io import BytesIO

from basicswap.chainparams import Coins
from basicswap.contrib.test_framework.messages import (
    COutPoint,
    CTransaction,
    CTxIn,
    CTxOut,
)
from basicswap.interface.btc.btc import BTCInterface
from basicswap.interface.xbt.xbt import XBTInterface
from tests.basicswap.test_other import REQUIRED_SETTINGS

P2WPKH = bytes.fromhex("0014" + "11" * 20)


def txid(n: int) -> str:
    return f"{n:064x}"


class FakeXBT:
    """XBT node: knows which outpoints are unspent on its chain."""

    def __init__(self, unspent):
        self.unspent = set(unspent)

    def useBackend(self):
        return False

    def rpc(self, method, params):
        assert method == "gettxout"
        return {"value": 1} if (params[0], params[1]) in self.unspent else None


class FakeSwapClient:
    log = None

    def __init__(self, xbt):
        self.xbt = xbt

    def isCoinActive(self, coin):
        return coin == Coins.XBT and self.xbt is not None

    def ci(self, coin):
        assert coin == Coins.XBT
        return self.xbt


class FakeWallet:
    """Bitcoin wallet: funds from the first coins that are not locked."""

    def __init__(self, coins):
        self.coins = list(coins)
        self.locked = set()
        self.funded = 0

    def __call__(self, method, params):
        if method == "lockunspent":
            unlock, outs = params
            for o in outs:
                key = (o["txid"], o["vout"])
                self.locked.discard(key) if unlock else self.locked.add(key)
            return True
        assert method == "fundrawtransaction"
        self.funded += 1
        # no inputs yet: read without the witness marker, as the node does
        tx = CTransaction()
        tx.deserialize(BytesIO(bytes.fromhex(params[0])), False)
        free = [c for c in self.coins if c not in self.locked]
        if len(free) < 2:
            raise ValueError("Insufficient funds")
        for c in free[:2]:
            tx.vin.append(CTxIn(COutPoint(int(c[0], 16), c[1])))
            if params[1]["lockUnspents"]:
                self.locked.add(c)
        return {"hex": tx.serialize_without_witness().hex()}


def make(cls, wallet, xbt):
    settings = {"rpcport": 0, "rpcauth": "none"}
    settings.update(REQUIRED_SETTINGS)
    ci = cls(settings, "regtest")
    ci._sc = FakeSwapClient(xbt)
    ci.rpc_wallet = wallet
    return ci


def unfunded() -> bytes:
    tx = CTransaction()
    tx.nVersion = 2
    tx.vout.append(CTxOut(50000, P2WPKH))
    return tx.serialize_without_witness()


def inputs(ci, tx_bytes):
    tx = ci.loadTx(tx_bytes, allow_witness=False)
    return [(f"{i.prevout.hash:064x}", i.prevout.n) for i in tx.vin]


class Test(unittest.TestCase):
    def test_coins_unspent_on_xbt_are_left_out(self):
        coins = [(txid(n), 0) for n in range(1, 7)]
        wallet = FakeWallet(coins)
        ci = make(BTCInterface, wallet, FakeXBT({coins[0], coins[2]}))
        used = inputs(ci, ci.fundTx(unfunded(), 1000))
        self.assertEqual(used, [coins[1], coins[3]])
        # what was set aside stays locked, what was picked stays locked, the rest is free
        self.assertEqual(wallet.locked, {coins[0], coins[2], coins[1], coins[3]})

    def test_without_locking_only_the_shared_coins_are_locked(self):
        coins = [(txid(n), 0) for n in range(1, 7)]
        wallet = FakeWallet(coins)
        ci = make(BTCInterface, wallet, FakeXBT({coins[0]}))
        used = inputs(ci, ci.fundTx(unfunded(), 1000, lock_unspents=False))
        self.assertEqual(used, [coins[1], coins[2]])
        self.assertEqual(wallet.locked, {coins[0]})

    def test_a_wallet_of_shared_coins_only_cannot_fund(self):
        coins = [(txid(n), 0) for n in range(1, 4)]
        wallet = FakeWallet(coins)
        ci = make(BTCInterface, wallet, FakeXBT(set(coins)))
        with self.assertRaises(ValueError):
            ci.fundTx(unfunded(), 1000)

    def test_no_xbt_node_no_check(self):
        coins = [(txid(n), 0) for n in range(1, 4)]
        wallet = FakeWallet(coins)
        ci = make(BTCInterface, wallet, None)
        self.assertEqual(inputs(ci, ci.fundTx(unfunded(), 1000)), coins[:2])
        self.assertEqual(wallet.funded, 1)

    def test_xbt_itself_is_not_checked(self):
        # XBT's own signatures opt in to the unified sighash and are not valid on Bitcoin.
        coins = [(txid(n), 0) for n in range(1, 4)]
        wallet = FakeWallet(coins)
        ci = make(XBTInterface, wallet, FakeXBT(set(coins)))
        self.assertEqual(inputs(ci, ci.fundTx(unfunded(), 1000)), coins[:2])


if __name__ == "__main__":
    unittest.main()
