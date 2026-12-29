"""docs/protocol.md 的 enc 範例值必須能由這份獨立實作算出。"""
import hashlib
import hmac
import pathlib
import re
import unittest

DOC = (pathlib.Path(__file__).resolve().parent.parent / "docs/protocol.md").read_text(encoding="utf-8")


def enc(*fields):
    """每個欄位前加 4 位元組大端序的 UTF-8 位元組數，再依序接起來。"""
    return b"".join(len(b).to_bytes(4, "big") + b for b in (f.encode("utf-8") for f in fields))


def rows(marker):
    """讀出 <!-- marker --> 下方表格的資料列，去掉反引號。"""
    table = DOC.split(f"<!-- {marker} -->\n", 1)[1].split("\n\n", 1)[0]
    return [[c.strip().strip("`") for c in line.strip("|").split("|")] for line in table.splitlines()[2:]]


def context_hash(merchant_id, order_id):
    return hashlib.sha256(enc("privacy-proxy/context/v1", merchant_id, order_id)).hexdigest()


class ProtocolExamplesTest(unittest.TestCase):
    def test_context_hash_examples(self):
        examples = rows("context-hash-examples")
        self.assertLessEqual({("ab", "c"), ("a", "bc")}, {(m, o) for m, o, _ in examples})
        for merchant_id, order_id, expected in examples:
            self.assertEqual(expected, context_hash(merchant_id, order_id), (merchant_id, order_id))

    def test_field_boundary_changes_bytes(self):
        self.assertEqual("ab" + "c", "a" + "bc")
        self.assertNotEqual(enc("privacy-proxy/context/v1", "ab", "c"), enc("privacy-proxy/context/v1", "a", "bc"))

    def test_length_counts_utf8_bytes(self):
        self.assertEqual(b"\x00\x00\x00\x03" + "中".encode("utf-8"), enc("中"))

    def test_byte_level_example(self):
        block = DOC.split("（共 39 個位元組）：\n\n```\n", 1)[1].split("```", 1)[0]
        shown = bytes.fromhex("".join(line.split()[0] for line in block.splitlines()))
        self.assertEqual(enc("privacy-proxy/context/v1", "ab", "c"), shown)
        self.assertEqual(39, len(shown))

    def test_uid_examples(self):
        examples = rows("uid-examples")
        self.assertTrue(examples)
        for key, root_id, merchant_id, expected in examples:
            self.assertTrue(key.startswith("TEST-ONLY-"))
            message = enc("privacy-proxy/uid/v1", root_id, merchant_id)
            self.assertEqual(expected, "v1:" + hmac.new(key.encode("ascii"), message, hashlib.sha256).hexdigest())


if __name__ == "__main__":
    unittest.main()
