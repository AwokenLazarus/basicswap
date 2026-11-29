# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Basicswap developers
# Distributed under the MIT software license, see the accompanying
# file LICENSE or http://www.opensource.org/licenses/mit-license.php.

"""Provisioning for XBT: a Bitcoin Knots node on the BLAKE2b fork.

The node is the user's own. By default BasicSwap is pointed at one that already runs
(XBT_RPC_HOST / XBT_RPC_PORT); a managed one is unpacked from the Bitcoin Knots release, whose
binaries are named bitcoind / bitcoin-cli and are stored here as xbtd / xbt-cli so they can sit
beside Bitcoin Core's.
"""

import os

from basicswap.interface.xbt.chainparams import params
from basicswap.interface.prepare_util import (
    CoinPrepareModule,
    PrepareContext,
    ensurePubkey,
)

XBT_VERSION = os.getenv("XBT_VERSION", "29.5.1.knots20260508")
XBT_VERSION_TAG = os.getenv("XBT_VERSION_TAG", "")
xbt_signers = {"luke-jr": ("1A3E761F19D2CC7785C5502EA291A2C45D0C504A",)}

XBT_RPC_HOST = os.getenv("XBT_RPC_HOST", "127.0.0.1")
XBT_RPC_PORT = int(os.getenv("XBT_RPC_PORT", 19632))
XBT_PORT = int(os.getenv("XBT_PORT", 9633))
XBT_ONION_PORT = int(os.getenv("XBT_ONION_PORT", 9634))
XBT_RPC_USER = os.getenv("XBT_RPC_USER", "")
XBT_RPC_PWD = os.getenv("XBT_RPC_PWD", "")


class XBTPrepare(CoinPrepareModule):
    def getConfigSegment(self, ctx: PrepareContext) -> dict:
        config = {
            "connection_type": "rpc",
            "manage_daemon": ctx.should_manage_daemon(self.ticker),
            "rpchost": XBT_RPC_HOST,
            "rpcport": XBT_RPC_PORT + ctx.port_offset,
            "onionport": XBT_ONION_PORT + ctx.port_offset,
            "datadir": os.getenv("XBT_DATA_DIR", os.path.join(ctx.data_dir, self.name)),
            "bindir": os.path.join(ctx.bin_dir, self.name),
            "port": XBT_PORT + ctx.port_offset,
            "use_segwit": True,
            "use_csv": True,
            "blocks_confirmed": 2,
            "conf_target": 2,
            "core_version_no": self.version + self.version_tag,
            "core_version_group": 29,
            "chain_lookups": "local",
        }

        if self.rpc_user != "":
            config["rpcuser"] = self.rpc_user
            config["rpcpassword"] = self.rpc_password

        return config

    def getReleaseFilename(self, ctx: PrepareContext, arch_name: str) -> str:
        return f"bitcoin-{self.version}{self.version_tag}-{arch_name}.{ctx.file_ext}"

    def getReleaseUrl(self, ctx: PrepareContext, release_filename: str) -> str:
        major: str = self.version.split(".")[0]
        return f"https://bitcoinknots.org/files/{major}.x/{self.version}/{release_filename}"

    def getAssertUrl(
        self,
        ctx: PrepareContext,
        os_name: str,
        os_dir_name: str,
        signing_key_name: str,
        use_guix: bool,
    ) -> str:
        major: str = self.version.split(".")[0]
        return f"https://bitcoinknots.org/files/{major}.x/{self.version}/SHA256SUMS"

    def getExtractPath(
        self,
        ctx: PrepareContext,
        bin_name: str,
        release_path: str,
        extra_opts: dict,
    ) -> str:
        # xbtd -> bitcoind, xbt-cli -> bitcoin-cli
        knots_name: str = "bitcoin" + bin_name[len(self.name) :]
        return f"bitcoin-{self.version}{self.version_tag}/bin/{knots_name}"

    def verifyCoreSignature(
        self,
        ctx: PrepareContext,
        gpg,
        release_path: str,
        assert_path: str,
        assert_sig_path: str,
        signing_key_name: str,
        extra_opts: dict,
    ) -> None:
        # SHA256SUMS.asc carries one signature per builder. The release is accepted when the
        # named signer's is among the valid ones; the others' keys are not held here.
        ensurePubkey(
            gpg,
            ctx,
            signing_key_name,
            self.signers,
            self.getPubkeyFilename(signing_key_name),
            self.getAllPubkeyUrls(ctx),
        )
        with open(assert_sig_path, "rb") as fp:
            verified = gpg.verify_file(fp, assert_path)
        for sig in verified.sig_info.values():
            if (
                sig.get("status") == "signature valid"
                and sig.get("pubkey_fingerprint") in self.signers[signing_key_name]
            ):
                return
        raise ValueError(f"No valid signature by {signing_key_name} on {assert_path}")

    def writeCoinConfig(
        self,
        ctx: PrepareContext,
        fp,
        chain: str,
        salt: str,
        settings: dict,
        extra_opts: dict,
    ) -> None:
        fp.write("prune=2000\n")
        fp.write("addresstype=bech32\n")
        fp.write("changetype=bech32\n")
        fp.write("fallbackfee=0.0002\n")
        self.writeRpcAuth(fp, salt)


prepare_module = XBTPrepare(
    name=params["name"],
    ticker=params["ticker"],
    version=XBT_VERSION,
    version_tag=XBT_VERSION_TAG,
    signers=xbt_signers,
    rpc_user=XBT_RPC_USER,
    rpc_password=XBT_RPC_PWD,
    onion_port=XBT_ONION_PORT,
    creates_wallet=True,
)
