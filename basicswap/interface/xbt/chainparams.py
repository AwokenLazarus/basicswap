# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Basicswap developers
# Distributed under the MIT software license, see the accompanying
# file LICENSE or http://www.opensource.org/licenses/mit-license.php.

# Bitcoin on BLAKE2b proof of work (Bitcoin Knots from 29.4.1, fork at block 961,640), traded as
# XBT / BTCB2. It shares Bitcoin's history up to the fork, so the address formats, key prefixes
# and genesis block are Bitcoin's. What tells the two chains apart is the first BLAKE2b block.

from basicswap.util import COIN

params = {
    "name": "xbt",
    "ticker": "XBT",
    "rate_ids": {
        # Listed as BTCB2 on NonKYC only; rates come from the nonkyc source.
        "nonkyc.io": "BTCB2",
    },
    "message_magic": "Bitcoin Signed Message:\n",
    "blocks_target": 60 * 10,
    "decimal_places": 8,
    "mainnet": {
        "rpcport": 8332,
        "pubkey_address": 0,
        "script_address": 5,
        "key_prefix": 128,
        "hrp": "bc",
        "bip44": 0,
        "min_amount": 100000,
        "max_amount": 10000000 * COIN,
        "ext_public_key_prefix": 0x0488B21E,
        "ext_secret_key_prefix": 0x0488ADE4,
        "genesis_hash": "000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f",
        "fork_height": 961640,
    },
    "testnet": {
        "rpcport": 18332,
        "pubkey_address": 111,
        "script_address": 196,
        "key_prefix": 239,
        "hrp": "tb",
        "bip44": 1,
        "min_amount": 100000,
        "max_amount": 10000000 * COIN,
        "name": "testnet3",
        "ext_public_key_prefix": 0x043587CF,
        "ext_secret_key_prefix": 0x04358394,
        "genesis_hash": "000000000933ea01ad0ee984209779baaec3ced90fa3f408719526f8d77f4943",
    },
    "regtest": {
        "rpcport": 18443,
        "pubkey_address": 111,
        "script_address": 196,
        "key_prefix": 239,
        "hrp": "bcrt",
        "bip44": 1,
        "min_amount": 100000,
        "max_amount": 10000000 * COIN,
        "ext_public_key_prefix": 0x043587CF,
        "ext_secret_key_prefix": 0x04358394,
        "genesis_hash": "0f9188f13cb7b2c71f2a335e3a4fc328bf5beb436012afca590b1a11466e2206",
    },
}
