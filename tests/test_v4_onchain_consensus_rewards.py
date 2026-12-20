import os
import shutil
import tempfile
import time
import unittest

import node_runner
from config import Config
from core.blockchain import (
    ATOMIC_UNIT,
    BLOCK_REWARD,
    Block,
    Blockchain,
    TREASURY_ADDRESS,
    Transaction,
    _to_units,
)
from core.wallet import Wallet


class TestV4OnChainConsensusRewards(unittest.TestCase):
    """Comprehensive tests for V4 (>= block 2000) on-chain attestation rewards, solo decay, and 100-block epoch observers."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="bct_v4_test_")
        self.bc = Blockchain(data_dir=self.tmpdir)
        self.bc.difficulty = 1
        self.miner = Wallet()
        self.val1 = Wallet()
        self.val2 = Wallet()
        self.obs_short = Wallet()   # < 10 blocks (flash staker)
        self.obs_mid = Wallet()     # 10 blocks then unstakes at block 11
        self.obs_full = Wallet()    # full epoch
        self.whale = Wallet()       # 100,000 BCT active validator (1k validator + 99k observer)
        self.user = Wallet()

        # Fund accounts in block #1
        fund_txs = [
            Transaction(TREASURY_ADDRESS, self.val1.address, 2500.0, 0.0, "f_v1", tx_type="reward"),
            Transaction(TREASURY_ADDRESS, self.val2.address, 2500.0, 0.0, "f_v2", tx_type="reward"),
            Transaction(TREASURY_ADDRESS, self.obs_short.address, 1000.0, 0.0, "f_os", tx_type="reward"),
            Transaction(TREASURY_ADDRESS, self.obs_mid.address, 1000.0, 0.0, "f_om", tx_type="reward"),
            Transaction(TREASURY_ADDRESS, self.obs_full.address, 1000.0, 0.0, "f_of", tx_type="reward"),
            Transaction(TREASURY_ADDRESS, self.whale.address, 105000.0, 0.0, "f_wh", tx_type="reward"),
            Transaction(TREASURY_ADDRESS, self.user.address, 500.0, 0.0, "f_usr", tx_type="reward"),
        ]
        for t in fund_txs:
            self.bc.pending_transactions.append(t)
        self.bc._save_state()
        self.bc.mine_pending_block(TREASURY_ADDRESS)

    def tearDown(self):
        try:
            self.bc._get_storage().close()
        except Exception:
            pass
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _stake(self, wallet: Wallet, amount: float):
        nonce = self.bc.get_account_nonce(wallet.address)
        pl = f"VALIDATOR_STAKE:{wallet.address}:{amount}:{nonce}"
        ok, msg, _ = self.bc.execute_validator_stake(
            wallet.address, amount, wallet.sign(pl), wallet.get_public_key_hex(), pl
        )
        self.assertTrue(ok, msg)

    def _attest(self, wallet: Wallet, node_id: str, block: Block):
        net_n, gen16 = self.bc._chain_attest_context()
        ts_val = int(time.time())
        ts_str = str(ts_val)
        msg = f"ATTEST:{net_n}:{gen16}:{node_id}:{block.index}:{block.hash.lower()}:{ts_str}"
        ok, err, _ = self.bc.attest_block(
            node_id, wallet.address, block.index, block.hash,
            wallet.get_public_key_hex(), wallet.sign(msg), ts_val,
        )
        self.assertTrue(ok, err)

    def _make_user_tx(self, tag: str) -> Transaction:
        nonce = self.bc.get_account_nonce(self.user.address)
        amt = 1.0
        fee = 0.02
        pl = f"TRANSFER:{self.user.address}:{self.obs_full.address}:{amt}:{fee}:{nonce}:{tag}"
        tx = Transaction(
            sender=self.user.address,
            receiver=self.obs_full.address,
            amount=amt,
            fee=fee,
            signature=self.user.sign(pl),
            tx_type="transfer",
            extra_data={
                "public_key": self.user.get_public_key_hex(),
                "signed_payload": pl,
                "fee_mode": "sender_pays",
                "nonce": nonce,
            },
        )
        tx.nonce = nonce
        return tx

    def _queue_user_tx(self, tag: str):
        tx = self._make_user_tx(tag)
        self.bc.pending_transactions.append(tx)
        self.bc._save_state()
        return tx

    def test_v4_activation_height_2000_parity(self):
        self.assertEqual(int(Config.V4_CONSENSUS_HEIGHT), 2000)
        self.assertEqual(int(node_runner.V4_CONSENSUS_HEIGHT), 2000)
        self.assertEqual(int(Config.V4_OBSERVER_EPOCH_BLOCKS), 100)
        self.assertEqual(int(Config.V4_OBSERVER_MIN_EPOCH_BLOCKS), 10)
        self.assertEqual(int(Config.V4_SOLO_VALIDATOR_START_PERCENT), 40)
        self.assertEqual(int(Config.V4_SOLO_VALIDATOR_MIN_PERCENT), 25)
        self.assertEqual(int(Config.V4_SOLO_VALIDATOR_WEEK_BLOCKS), 30240)
        self.assertEqual(int(Config.V4_PROPOSER_BASE_PERCENT), 45)
        self.assertEqual(int(Config.V4_PROPOSER_ATTESTATION_BONUS_PERCENT), 5)

    def test_offline_staker_gets_zero_and_proposer_gets_45_percent_only(self):
        self._stake(self.val1, 1500.0)
        self.bc.mine_pending_block(TREASURY_ADDRESS)
        next_idx = len(self.bc.chain)

        old_v4 = Config.V4_CONSENSUS_HEIGHT
        Config.V4_CONSENSUS_HEIGHT = next_idx
        try:
            u_tx = self._make_user_tx("offline1")
            txs, bd = self.bc._build_reward_transactions([u_tx], self.miner.address, block_index=next_idx)
            # val1 did NOT attest -> 0 validator rewards
            self.assertEqual(bd["validators_rewarded"], [])
            self.assertEqual(bd["validator_pool_reward"], 0.0)
            # Proposer gets ONLY 45% (no +5% attestation bonus, and NEVER absorbs the 40% validator pool!)
            # Note: transfer fee cut is fee // 2 = 0.01 BCT
            total_u = _to_units(BLOCK_REWARD) + (_to_units(0.02) // 2)
            expected_proposer_u = (total_u * 45) // 100
            miner_txs = [t for t in txs if t.tx_type == "mining_reward"]
            self.assertEqual(len(miner_txs), 1)
            self.assertEqual(_to_units(miner_txs[0].amount), expected_proposer_u)
        finally:
            Config.V4_CONSENSUS_HEIGHT = old_v4

    def test_attested_validator_rewarded_once_and_shutdown_stops_rewards(self):
        self._stake(self.val1, 1500.0)
        self._stake(self.val2, 1500.0)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        old_v4 = Config.V4_CONSENSUS_HEIGHT
        Config.V4_CONSENSUS_HEIGHT = len(self.bc.chain)
        try:
            tip = self.bc.chain[-1]
            self._attest(self.val1, "n-val1", tip)
            self._attest(self.val2, "n-val2", tip)

            # Block N: both val1 and val2 attested N-1 -> 40% split equally, proposer gets 50% (45% + 5%)
            self._queue_user_tx("att1")
            blk_n = self.bc.mine_pending_block(self.miner.address)
            val_txs_n = [t for t in blk_n.transactions if t.tx_type == "validator_reward"]
            miner_txs_n = [t for t in blk_n.transactions if t.tx_type == "mining_reward"]
            self.assertEqual(len(val_txs_n), 2)
            total_u = _to_units(BLOCK_REWARD) + (_to_units(0.02) // 2)
            self.assertEqual(_to_units(miner_txs_n[0].amount), (total_u * 50) // 100)
            for vt in val_txs_n:
                self.assertIn("attestation", vt.extra_data)
                self.assertEqual(vt.extra_data["attestation"]["block_index"], tip.index)

            # Now BOTH validators shut down (no new attestation on blk_n).
            # Block N+1 MUST NOT replay their already-rewarded attestation from `tip`!
            self._queue_user_tx("att2")
            blk_n1 = self.bc.mine_pending_block(self.miner.address)
            val_txs_n1 = [t for t in blk_n1.transactions if t.tx_type == "validator_reward"]
            miner_txs_n1 = [t for t in blk_n1.transactions if t.tx_type == "mining_reward"]
            self.assertEqual(len(val_txs_n1), 0)
            self.assertEqual(_to_units(miner_txs_n1[0].amount), (total_u * 45) // 100)
        finally:
            Config.V4_CONSENSUS_HEIGHT = old_v4

    def test_solo_validator_decay_40_to_25_no_reset_on_temp_join_and_weekly_reset(self):
        self._stake(self.val1, 1500.0)
        self._stake(self.val2, 1500.0)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        v4_start = len(self.bc.chain)
        old_v4 = Config.V4_CONSENSUS_HEIGHT
        old_week = Config.V4_SOLO_VALIDATOR_WEEK_BLOCKS
        Config.V4_CONSENSUS_HEIGHT = v4_start
        Config.V4_SOLO_VALIDATOR_WEEK_BLOCKS = 30  # small week for unit test
        try:
            # 16 solo blocks -> 40, 39, 38, ..., 25
            observed_pcts = []
            for step in range(17):
                tip = self.bc.chain[-1]
                self._attest(self.val1, "n-solo", tip)
                self._queue_user_tx(f"solo_{step}")
                blk = self.bc.mine_pending_block(self.miner.address)
                vt = [t for t in blk.transactions if t.tx_type == "validator_reward"]
                self.assertEqual(len(vt), 1)
                observed_pcts.append(vt[0].extra_data["validator_pool_percent"])
            self.assertEqual(observed_pcts[:4], [40, 39, 38, 37])
            self.assertEqual(observed_pcts[15], 25)
            self.assertEqual(observed_pcts[16], 25)

            # 2nd validator joins for 1 block -> normal 40% split (20% each)
            tip = self.bc.chain[-1]
            self._attest(self.val1, "n-solo", tip)
            self._attest(self.val2, "n-val2", tip)
            self._queue_user_tx("join_2")
            blk_2 = self.bc.mine_pending_block(self.miner.address)
            vt_2 = [t for t in blk_2.transactions if t.tx_type == "validator_reward"]
            self.assertEqual(len(vt_2), 2)
            self.assertEqual(vt_2[0].extra_data["validator_pool_percent"], 40)

            # 2nd validator leaves in the SAME week -> solo validator MUST STAY at 25% (NO reset!)
            tip = self.bc.chain[-1]
            self._attest(self.val1, "n-solo", tip)
            self._queue_user_tx("back_solo")
            blk_back = self.bc.mine_pending_block(self.miner.address)
            vt_back = [t for t in blk_back.transactions if t.tx_type == "validator_reward"]
            self.assertEqual(len(vt_back), 1)
            self.assertEqual(vt_back[0].extra_data["validator_pool_percent"], 25)

            # Advance past the week boundary (next multiple of 30) -> resets to 40%, then 39%
            while len(self.bc.chain) % 30 != 0:
                self._queue_user_tx(f"pad_{len(self.bc.chain)}")
                self.bc.mine_pending_block(self.miner.address)

            tip = self.bc.chain[-1]
            self._attest(self.val1, "n-solo", tip)
            self._queue_user_tx("new_wk_1")
            blk_w1 = self.bc.mine_pending_block(self.miner.address)
            vt_w1 = [t for t in blk_w1.transactions if t.tx_type == "validator_reward"]
            self.assertEqual(vt_w1[0].extra_data["validator_pool_percent"], 40)

            tip = self.bc.chain[-1]
            self._attest(self.val1, "n-solo", tip)
            self._queue_user_tx("new_wk_2")
            blk_w2 = self.bc.mine_pending_block(self.miner.address)
            vt_w2 = [t for t in blk_w2.transactions if t.tx_type == "validator_reward"]
            self.assertEqual(vt_w2[0].extra_data["validator_pool_percent"], 39)
        finally:
            Config.V4_CONSENSUS_HEIGHT = old_v4
            Config.V4_SOLO_VALIDATOR_WEEK_BLOCKS = old_week

    def test_epoch_observer_min_10_blocks_partial_unstake_and_whale_excess(self):
        # Stake obs_full (500 BCT), obs_mid (500 BCT), whale (100,000 BCT) before epoch starts
        self._stake(self.obs_full, 500.0)
        self._stake(self.obs_mid, 500.0)
        self._stake(self.whale, 100000.0)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        # Align V4 start to a multiple of epoch_len=20 (using small 20-block epoch with min=10 blocks for speed)
        old_v4 = Config.V4_CONSENSUS_HEIGHT
        old_ep = Config.V4_OBSERVER_EPOCH_BLOCKS
        old_min = Config.V4_OBSERVER_MIN_EPOCH_BLOCKS
        old_lock = Config.STAKE_LOCKUP_SECONDS
        Config.V4_OBSERVER_EPOCH_BLOCKS = 20
        Config.V4_OBSERVER_MIN_EPOCH_BLOCKS = 10
        Config.STAKE_LOCKUP_SECONDS = 0
        try:
            while len(self.bc.chain) % 20 != 0:
                self._queue_user_tx(f"align_{len(self.bc.chain)}")
                self.bc.mine_pending_block(TREASURY_ADDRESS)

            epoch_start = len(self.bc.chain)  # e.g. 20
            Config.V4_CONSENSUS_HEIGHT = epoch_start

            # Mine 20 blocks [epoch_start .. epoch_start + 19]
            for offset in range(20):
                tip = self.bc.chain[-1]
                # Whale runs an active validator node on every block -> 1k in 40% pool, 99k in 10% observer pool!
                self._attest(self.whale, "n-whale", tip)

                # obs_short stakes at offset 15 (only 5 blocks < 10 -> MUST get 0!)
                if offset == 15:
                    self._stake(self.obs_short, 500.0)

                # obs_mid unstakes at offset 10 (held for 10 blocks [0..9] -> MUST still get 10-block share!)
                if offset == 10:
                    nonce_m = self.bc.get_account_nonce(self.obs_mid.address)
                    pl_u = f"VALIDATOR_UNSTAKE:{self.obs_mid.address}:500.0:{nonce_m}"
                    # Direct unstake tx in block (bypassing 1h lockup via STAKE_LOCKUP_SECONDS=0)
                    self.bc.pending_transactions.append(
                        Transaction(
                            sender="BCT_STAKE_VAULT_00000000000000000000000000000000",
                            receiver=self.obs_mid.address,
                            amount=500.0,
                            fee=0.0,
                            signature=self.obs_mid.sign(pl_u),
                            tx_type="validator_unstake",
                            extra_data={"public_key": self.obs_mid.get_public_key_hex(), "signed_payload": pl_u},
                        )
                    )

                self._queue_user_tx(f"ep_{offset}")
                blk = self.bc.mine_pending_block(self.miner.address)
                # Non-epoch blocks MUST emit 0 observer_reward txs
                obs_txs = [t for t in blk.transactions if t.tx_type == "observer_reward"]
                self.assertEqual(len(obs_txs), 0, f"Unexpected observer_reward on non-epoch block #{blk.index}")

            # Now mine the epoch payout block (epoch_start + 20)
            self._queue_user_tx("ep_payout")
            payout_blk = self.bc.mine_pending_block(self.miner.address)
            obs_payouts = {
                t.receiver: _to_units(t.amount)
                for t in payout_blk.transactions
                if t.tx_type == "observer_reward"
            }

            # 1) obs_short (< 10 blocks) MUST NOT be paid
            self.assertNotIn(self.obs_short.address, obs_payouts)
            # 2) obs_mid (10 blocks, unstaked at block 11) MUST be paid!
            self.assertIn(self.obs_mid.address, obs_payouts)
            self.assertGreater(obs_payouts[self.obs_mid.address], 0)
            # 3) obs_full (20 blocks) gets ~2x obs_mid (10 blocks) for identical 500 BCT stake
            self.assertIn(self.obs_full.address, obs_payouts)
            ratio = obs_payouts[self.obs_full.address] / obs_payouts[self.obs_mid.address]
            self.assertAlmostEqual(ratio, 2.0, delta=0.05)
            # 4) whale (99,000 BCT excess over 20 blocks) gets ~198x obs_full (500 BCT over 20 blocks)
            self.assertIn(self.whale.address, obs_payouts)
            whale_ratio = obs_payouts[self.whale.address] / obs_payouts[self.obs_full.address]
            self.assertAlmostEqual(whale_ratio, 198.0, delta=0.5)
        finally:
            Config.V4_CONSENSUS_HEIGHT = old_v4
            Config.V4_OBSERVER_EPOCH_BLOCKS = old_ep
            Config.V4_OBSERVER_MIN_EPOCH_BLOCKS = old_min
            Config.STAKE_LOCKUP_SECONDS = old_lock


if __name__ == "__main__":
    unittest.main()
