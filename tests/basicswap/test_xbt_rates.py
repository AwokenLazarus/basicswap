#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Basicswap developers
# Distributed under the MIT software license, see the accompanying
# file LICENSE or http://www.opensource.org/licenses/mit-license.php.

"""XBT is priced from NonKYC, its only order book: the last source in the fallback order."""

import json
import logging
import unittest

from basicswap.chainparams import Coins, Fiat
from basicswap.oracles import (
    fetchNonkycRates,
    oracle_fetchers,
    rate_source_names,
    rate_sources_ordered,
)

NOW = 1_800_000_000

MARKET = {
    "symbol": "BTCB2/USDT",
    "lastPrice": "229.04",
    "bestAsk": "229.09",
    "bestBid": "228.88",
    "isActive": True,
    "isPaused": False,
    "updatedAt": NOW * 1000,
    "volumeUsdNumber": 588286.89,
    "changePercentNumber": 0.09,
}


class FakeClient:
    log = logging.getLogger("test")

    def __init__(self, market):
        self.market = market
        self.urls = []

    def readURL(self, url, timeout=None, headers=None):
        self.urls.append(url)
        return json.dumps(self.market).encode()


class Test(unittest.TestCase):
    def fetch(self, market, coins=(Coins.XBT, Coins.BTC, Coins.XMR)):
        client = FakeClient(market)
        return client, fetchNonkycRates(client, list(coins), Fiat.USD, NOW - 300)

    def test_registered_last(self):
        self.assertEqual(rate_sources_ordered[-1], "nonkyc.io")
        self.assertIn("nonkyc.io", oracle_fetchers)
        self.assertIn("nonkyc.io", rate_source_names)

    def test_price_is_the_middle_of_the_book(self):
        client, rates = self.fetch(MARKET)
        self.assertEqual(list(rates), [Coins.XBT])
        price, volume, change = rates[Coins.XBT]
        self.assertAlmostEqual(price, (228.88 + 229.09) / 2)
        self.assertEqual((volume, change), (588286.89, 0.09))
        # only the coin listed there is asked for
        self.assertEqual(
            client.urls,
            ["https://api.nonkyc.io/api/v2/market/getbysymbol/BTCB2_USDT"],
        )

    def test_one_sided_book_uses_the_last_trade(self):
        _, rates = self.fetch(dict(MARKET, bestBid=None))
        self.assertEqual(rates[Coins.XBT][0], 229.04)

    def test_stale_paused_or_empty_gives_no_rate(self):
        for change in (
            {"updatedAt": (NOW - 3600) * 1000},
            {"isPaused": True},
            {"isActive": False},
            {"bestBid": None, "bestAsk": None, "lastPrice": "0"},
        ):
            _, rates = self.fetch(dict(MARKET, **change))
            self.assertEqual(rates, {}, change)

    def test_usd_only(self):
        with self.assertRaises(ValueError):
            fetchNonkycRates(FakeClient(MARKET), [Coins.XBT], Fiat.EUR, NOW)


if __name__ == "__main__":
    unittest.main()
