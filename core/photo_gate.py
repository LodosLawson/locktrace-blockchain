"""
LockTrace photo gate key
========================
The main node signs the result of its photo check. Blocks accept a photo or a penalty only with such a
signature from a key listed in CR_PHOTO_GATE_KEYS (core/consensus_rules.py). The private key stays in a
file on the server, named by BCT_PHOTO_GATE_KEY_FILE. Never commit it.
"""
import os
from typing import Optional

from core.consensus_rules import CR_PARAMS, cr_photo_gate_message
from core.wallet import Wallet


class PhotoGate:
    def __init__(self, private_key_hex: str):
        self._wallet = Wallet(private_key_hex=private_key_hex)
        self.public_key = self._wallet.get_public_key_hex()

    @classmethod
    def from_env(cls) -> Optional["PhotoGate"]:
        """None when no key is configured: photos then cannot be published."""
        path = os.environ.get("BCT_PHOTO_GATE_KEY_FILE", "").strip()
        if not path:
            return None
        with open(path, "r", encoding="ascii") as f:
            return cls(f.read().strip())

    def sign(self, verdict: str, signed_payload: str, signature: str) -> dict:
        msg = cr_photo_gate_message(CR_PARAMS["network_name"], verdict, signed_payload, signature)
        return {"verdict": verdict, "key": self.public_key, "sig": self._wallet.sign(msg)}
