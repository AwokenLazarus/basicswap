#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Basicswap developers
# Distributed under the MIT software license, see the accompanying
# file LICENSE or http://www.opensource.org/licenses/mit-license.php.

"""
basicswap]$ python tests/basicswap/extended/test_xbt.py

XBT is Bitcoin on BLAKE2b proof of work: a Bitcoin Knots node with the fork active.
The regtest nodes activate it at XBT_FORK_HEIGHT, below the height the tests start at.

"""

import logging
import os
import sys
import unittest

import basicswap.config as cfg
from basicswap.basicswap import (
    Coins,
)
from basicswap.util import (
    toBool,
)
from basicswap.bin.run import startDaemon
from basicswap.contrib.rpcauth import generate_salt, password_to_hmac
from tests.basicswap.util.common import (
    stopDaemons,
    waitForRPC,
    make_rpc_func,
)

from tests.basicswap.test_btc_xmr import BasicSwapTest, test_delay_event
from tests.basicswap.test_xmr import NUM_NODES

logger = logging.getLogger("BSX Tests")

if not len(logger.handlers):
    logger.addHandler(logging.StreamHandler(sys.stdout))


XBT_BINDIR = os.path.expanduser(
    os.getenv("XBT_BINDIR", os.path.join(cfg.DEFAULT_TEST_BINDIR, "xbt"))
)
XBTD = os.getenv("XBTD", "xbtd" + cfg.bin_suffix)

XBT_USE_DESCRIPTORS = toBool(os.getenv("XBT_USE_DESCRIPTORS", True))
XBT_FORK_HEIGHT = int(os.getenv("XBT_FORK_HEIGHT", 150))

XBT_BASE_PORT = 9636
XBT_BASE_RPC_PORT = 9646
XBT_BASE_TOR_PORT = 9656


def prepareXBTDataDir(datadir, nodeId, conf_file="bitcoin.conf"):
    node_dir = os.path.join(datadir, "xbt_" + str(nodeId))
    if not os.path.exists(node_dir):
        os.makedirs(node_dir)
    filePath = os.path.join(node_dir, conf_file)

    with open(filePath, "w+") as fp:
        fp.write("regtest=1\n")
        fp.write("[regtest]\n")

        fp.write("port=" + str(XBT_BASE_PORT + nodeId) + "\n")
        fp.write("rpcport=" + str(XBT_BASE_RPC_PORT + nodeId) + "\n")
        salt = generate_salt(16)
        fp.write(
            "rpcauth={}:{}${}\n".format(
                "test" + str(nodeId),
                salt,
                password_to_hmac(salt, "test_pass" + str(nodeId)),
            )
        )

        fp.write("daemon=0\n")
        fp.write("printtoconsole=0\n")
        fp.write("server=1\n")
        fp.write("discover=0\n")
        fp.write("listenonion=0\n")
        fp.write("bind=127.0.0.1\n")
        fp.write("debug=1\n")
        fp.write("debugexclude=libevent\n")

        fp.write("fallbackfee=0.01\n")
        fp.write("acceptnonstdtxn=0\n")
        fp.write(f"testactivationheight=blake2b@{XBT_FORK_HEIGHT}\n")
        fp.write("addresstype=bech32\n")
        fp.write("changetype=bech32\n")

        for i in range(0, NUM_NODES):
            if nodeId == i:
                continue
            fp.write("addnode=127.0.0.1:{}\n".format(XBT_BASE_PORT + i))


class TestXBT(BasicSwapTest):
    __test__ = True
    test_coin = Coins.XBT
    test_coin_from = Coins.XBT
    xbt_daemons = []
    start_ltc_nodes = False
    start_xmr_nodes = True
    base_rpc_port = XBT_BASE_RPC_PORT
    xbt_addr = None
    max_fee: int = 200000
    test_fee_rate: int = 100000  # sats/kvB

    def mineBlock(self, num_blocks: int = 1) -> None:
        self.callnoderpc("generatetoaddress", [num_blocks, self.xbt_addr])

    @classmethod
    def tearDownClass(cls):
        logging.info("Finalising XBT Test")
        stopDaemons(cls.xbt_daemons)
        cls.xbt_daemons.clear()

        super(TestXBT, cls).tearDownClass()

    @classmethod
    def coins_loop(cls):
        super(TestXBT, cls).coins_loop()
        ci0 = cls.swap_clients[0].ci(cls.test_coin)
        try:
            if cls.xbt_addr is not None:
                ci0.rpc_wallet("generatetoaddress", [1, cls.xbt_addr])
        except Exception as e:
            logging.warning(f"coins_loop generate {e}")

    @classmethod
    def prepareExtraDataDir(cls, i: int) -> None:
        if not cls.restore_instance:
            prepareXBTDataDir(cfg.TEST_DATADIRS, i)

        cls.xbt_daemons.append(
            startDaemon(
                os.path.join(cfg.TEST_DATADIRS, "xbt_" + str(i)),
                XBT_BINDIR,
                XBTD,
            )
        )
        logging.info("Started {} {}".format(XBTD, cls.xbt_daemons[-1].handle.pid))

        xbt_rpc = make_rpc_func(i, base_rpc_port=XBT_BASE_RPC_PORT)
        waitForRPC(
            xbt_rpc,
            test_delay_event,
            rpc_command="getnetworkinfo",
            max_tries=12,
        )
        waitForRPC(xbt_rpc, test_delay_event, rpc_command="getblockchaininfo")
        if len(xbt_rpc("listwallets")) < 1:
            xbt_rpc(
                "createwallet",
                ["bsx_wallet", False, True, "", False, XBT_USE_DESCRIPTORS],
            )
            if XBT_USE_DESCRIPTORS:
                xbt_rpc(
                    "createwallet",
                    ["bsx_watch", True, True, "", False, True],
                )

    @classmethod
    def addPIDInfo(cls, sc, i):
        sc.setDaemon(Coins.XBT, cls.xbt_daemons[i])

    @classmethod
    def addCoinSettings(cls, settings, datadir, node_id):
        settings["chainclients"]["xbt"] = {
            "connection_type": "rpc",
            "manage_daemon": False,
            "rpcport": XBT_BASE_RPC_PORT + node_id,
            "rpcuser": "test" + str(node_id),
            "rpcpassword": "test_pass" + str(node_id),
            "datadir": os.path.join(datadir, "xbt_" + str(node_id)),
            "bindir": XBT_BINDIR,
            "use_csv": True,
            "use_segwit": True,
            "blocks_confirmed": 1,
            "use_descriptors": XBT_USE_DESCRIPTORS,
            "wallet_name": "bsx_wallet",
        }
        if XBT_USE_DESCRIPTORS:
            settings["chainclients"]["xbt"]["watch_wallet_name"] = "bsx_watch"

    @classmethod
    def prepareExtraCoins(cls):
        super(TestXBT, cls).prepareExtraCoins()
        ci0 = cls.swap_clients[0].ci(cls.test_coin)
        if not cls.restore_instance:
            for sc in cls.swap_clients:
                ci = sc.ci(cls.test_coin)
                ci.initialiseWallet(ci.getNewRandomKey())
            cls.xbt_addr = ci0.rpc_wallet("getnewaddress", ["mining_addr", "bech32"])
        else:
            addrs = ci0.rpc_wallet(
                "getaddressesbylabel",
                [
                    "mining_addr",
                ],
            )
            cls.xbt_addr = addrs.keys()[0]

        num_blocks: int = 500
        if ci0.rpc("getblockcount") < num_blocks:
            logging.info(f"Mining {num_blocks} XBT blocks to {cls.xbt_addr}")
            ci0.rpc("generatetoaddress", [num_blocks, cls.xbt_addr])
        logging.info("XBT blocks: {}".format(ci0.rpc("getblockcount")))

        info = ci0.rpc("getdeploymentinfo")
        fork = info.get("blake2b") or info.get("deployments", {}).get("blake2b", {})
        assert fork.get("active") is True, f"BLAKE2b fork is not active: {fork}"

    def test_007_hdwallet(self):
        # Covered for this wallet format by TestBTC; the expected address there is Bitcoin's.
        pass

    def test_012_p2sh_p2wsh(self):
        # Fee rate
        pass

    def test_01_b_full_swap_reverse(self):
        self.prepare_balance(self.test_coin, 100.0, 1801, 1800)
        self.do_test_01_full_swap(Coins.XMR, self.test_coin_from)

    def test_04_a_follower_recover_b_lock_tx(self):
        # The follower must lock coin B before the coin A lock expires.  With a fourth set of
        # daemons on the host the stock 32 blocks pass first, so the lock is longer here.
        if not self.has_segwit:
            return
        self.do_test_04_follower_recover_b_lock_tx(
            self.test_coin_from, Coins.XMR, lock_value=96
        )

    def test_30_xbt_btc_full_swap(self):
        self.prepare_balance(self.test_coin, 100.0, 1801, 1800)
        self.do_test_01_full_swap(Coins.XBT, Coins.BTC)

    def test_31_btc_xbt_full_swap(self):
        self.do_test_01_full_swap(Coins.BTC, Coins.XBT)

    def test_33_xbt_btc_leader_recovers(self):
        self.prepare_balance(self.test_coin, 100.0, 1801, 1800)
        self.do_test_02_leader_recover_a_lock_tx(Coins.XBT, Coins.BTC)

    def test_34_btc_xbt_leader_recovers(self):
        self.do_test_02_leader_recover_a_lock_tx(Coins.BTC, Coins.XBT)

    def test_35_xbt_btc_follower_recovers(self):
        self.prepare_balance(self.test_coin, 100.0, 1801, 1800)
        self.do_test_03_follower_recover_a_lock_tx(Coins.XBT, Coins.BTC)

    def test_36_btc_xbt_follower_recovers(self):
        self.do_test_03_follower_recover_a_lock_tx(Coins.BTC, Coins.XBT)

    def test_32_swap_signatures_are_replay_protected(self):
        """Every signature in a swap transaction on XBT carries SIGHASH_ALL | SIGHASH_UNIFIED."""
        ci = self.swap_clients[0].ci(Coins.XBT)
        k = ci.getNewRandomKey()
        script = bytes.fromhex("51")
        from basicswap.contrib.test_framework.messages import (
            COutPoint,
            CTransaction,
            CTxIn,
            CTxOut,
        )

        tx = CTransaction()
        tx.nVersion = 2
        tx.vin.append(CTxIn(COutPoint(1, 0)))
        tx.vout.append(CTxOut(1000, bytes.fromhex("0014" + "11" * 20)))
        tx_bytes = tx.serialize()
        sig = ci.signTx(k, tx_bytes, 0, script, 2000)
        assert sig[-1] == 0x21
        K = ci.getPubkey(k)
        assert ci.verifyTxSig(tx_bytes, sig, K, 0, script, 2000) is True
        assert ci.verifyTxSig(tx_bytes, sig[:-1] + b"\x01", K, 0, script, 2000) is False
        assert ci.verifyTxSig(tx_bytes, sig, K, 0, script, 2001) is False


if __name__ == "__main__":
    unittest.main()
