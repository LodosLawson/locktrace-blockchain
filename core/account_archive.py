"""Read-only, tip-scoped projections of confirmed account activity."""
from collections import defaultdict
from threading import Lock

from core.blockchain import Blockchain, normalize_bct_address


class _TrackingBalances(dict):
    def __init__(self):
        super().__init__()
        self.touched = set()

    def __setitem__(self, address, units):
        self.touched.add(address)
        super().__setitem__(address, units)


def build_archive(blocks):
    balances = _TrackingBalances()
    burned = set()
    maps = (balances, {}, {}, set(), set(), burned)
    history = defaultdict(list)
    unlocks = defaultdict(list)
    for height, block in enumerate(blocks):
        if block.index != height or (height and block.previous_hash != blocks[height - 1].hash):
            raise ValueError("Full contiguous archive required")
        for tx in block.transactions:
            Blockchain._apply_tx_to_ledger_maps(tx, *maps)
            if tx.tx_type == "wallet_burn":
                burned.add(normalize_bct_address(tx.sender))
            elif tx.tx_type == "bridge_unlock":
                unlocks[normalize_bct_address(tx.receiver)].append({
                    "height": height, "time": block.timestamp, "tx_hash": tx.hash(),
                    "evm_tx_hash": tx.extra_data.get("evm_tx_hash"),
                    "amount": format(tx.amount, ".8f"),
                })
        for address in balances.touched:
            units = str(balances[address])
            rows = history[address]
            if not rows or rows[-1]["units"] != units:
                rows.append({"height": height, "time": block.timestamp, "units": units})
        balances.touched.clear()
    return {"balances": dict(history), "unlocks": dict(unlocks)}


class AccountArchive:
    def __init__(self):
        self.lock = Lock()
        self.key = None
        self.data = {}

    def page(self, chain, address, kind, page, limit, tip):
        with self.lock:
            with chain.lock:
                chain._load_state(sweep_overdue=False)
                if not chain.chain or chain.chain[0].index != 0:
                    raise ValueError("Full archive unavailable")
                head = chain.chain[-1]
                if tip and tip != head.hash:
                    raise ValueError("Chain changed. Refresh the archive.")
                key = (head.index, head.hash)
                blocks = tuple(chain.chain) if self.key != key else None
            if blocks is not None:
                self.data = build_archive(blocks)
                self.key = key
            rows = self.data[kind].get(address, ())
            end = max(0, len(rows) - (page - 1) * limit)
            return {"height": key[0], "tip": key[1], "address": address, "kind": kind,
                    "total": len(rows), "page": page, "has_more": end > limit,
                    "rows": rows[max(0, end - limit):end][::-1]}
