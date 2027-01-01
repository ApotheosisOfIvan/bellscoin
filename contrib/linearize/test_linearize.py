# Copyright (c) 2026-present The Bells Core developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://opensource.org/license/mit/.
"""Exercise linearize-data.py with a single block, without a running node."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().with_name("linearize-data.py")

# Mainnet and testnet share the genesis block (src/kernel/chainparams.cpp).
GENESIS_HASH = "e5be24df57c43a82d15c2f06bda961296948f8f8eb48501bed1efb929afe0698"
GENESIS_BLOCK = bytes.fromhex(
    "0100000000000000000000000000000000000000000000000000000000000000"
    "00000000696ad20e2dd4365c7459b4a4a5af743d5e92c6da3229e6532cd605f6"
    "533f2a5b1aae7652f0ff0f1ec1ad000001010000000100000000000000000000"
    "00000000000000000000000000000000000000000000ffffffff1004ffff001d"
    "0104084e696e746f6e646fffffffff010058850c020000004341040184710fa6"
    "89ad5023690c80f3a49c8f13f8d45b8c857fbcbc8bc4a8e4d3eb4b10f4d4604f"
    "a08dce601aaf0f470216fe1b51850b4acf21b179c45070ac7b03a9ac00000000"
)


class LinearizeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "bootstrap.dat"
        (self.root / "hashlist.txt").write_text(GENESIS_HASH + "\n", encoding="ascii")

    def export(self, magic, options=""):
        self.record = bytes.fromhex(magic) + len(GENESIS_BLOCK).to_bytes(4, "little") + GENESIS_BLOCK
        (self.root / "blk00000.dat").write_bytes(self.record)
        config = "input=.\noutput_file=bootstrap.dat\n" + options
        (self.root / "linearize.cfg").write_text(config, encoding="ascii")
        return subprocess.run([sys.executable, SCRIPT, "linearize.cfg"], cwd=self.root,
                              capture_output=True, text=True, timeout=10)

    def test_mainnet_defaults(self):
        result = self.export("c0c0c0c0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.output.exists(), result.stdout)
        self.assertEqual(self.output.read_bytes(), self.record)

    def test_testnet_magic_override(self):
        result = self.export("c3c3c3c3", "netmagic=c3c3c3c3\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.output.exists(), result.stdout)
        self.assertEqual(self.output.read_bytes(), self.record)

    def test_wrong_magic(self):
        # A testnet block with the default mainnet magic must not be copied.
        result = self.export("c3c3c3c3")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Premature end of block data", result.stderr)
        self.assertFalse(self.output.exists())

    def test_missing_next_file(self):
        # The first block can be copied, but the hash list requires a second.
        hashes = [GENESIS_HASH, "1" * 64]
        (self.root / "hashlist.txt").write_text("\n".join(hashes) + "\n", encoding="ascii")
        result = self.export("c0c0c0c0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Premature end of block data", result.stderr)
        self.assertEqual(self.output.read_bytes(), self.record)

    def test_wrong_genesis(self):
        result = self.export("c0c0c0c0", f"genesis={'0' * 64}\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Genesis block not found in hashlist", result.stderr)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
