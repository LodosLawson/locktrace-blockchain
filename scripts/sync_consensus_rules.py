"""
Copies the shared consensus rules block from core/consensus_rules.py into node_runner.py.

node_runner.py is distributed as a single standalone file, so it embeds a byte-identical copy of the
block between the LOCKTRACE-SHARED-CONSENSUS-RULES markers. Run this after editing core/consensus_rules.py
(then re-sign node_integrity.json). `--check` exits non-zero if the copies differ.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BEGIN = "# >>> LOCKTRACE-SHARED-CONSENSUS-RULES BEGIN >>>"
END = "# <<< LOCKTRACE-SHARED-CONSENSUS-RULES END <<<"


def _block(text: str) -> str:
    return text[text.index(BEGIN): text.index(END) + len(END)]


def main() -> int:
    core_path = ROOT / "core" / "consensus_rules.py"
    node_path = ROOT / "node_runner.py"
    core_block = _block(core_path.read_text(encoding="utf-8"))
    node_text = node_path.read_text(encoding="utf-8")
    node_block = _block(node_text)
    if core_block == node_block:
        print("[OK] Shared consensus rules are in sync.")
        return 0
    if "--check" in sys.argv:
        print("[FAIL] node_runner.py shared consensus rules differ from core/consensus_rules.py.")
        return 1
    node_path.write_text(node_text.replace(node_block, core_block, 1), encoding="utf-8", newline="\n")
    print("[SYNCED] node_runner.py updated from core/consensus_rules.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
