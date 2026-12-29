import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "deploy/init"))
from seed import MEMBERS, generate


class SeedTest(unittest.TestCase):
    def test_reproducible(self):
        self.assertEqual(generate("a"), generate("a"))
        self.assertNotEqual(generate("a"), generate("b"))

    def test_values_are_unique_and_never_contain_each_other(self):
        for seed in range(50):
            profiles = [m["profile"] for m in generate(str(seed))["members"]]
            self.assertEqual(MEMBERS, len(profiles))
            for field in ("name", "phone", "address"):
                values = sorted(p[field] for p in profiles)
                self.assertEqual(MEMBERS, len(set(values)))
                # 裁判以子字串比對，互相包含會重複計分
                self.assertFalse([v for v in values if sum(v in other for other in values) > 1])


if __name__ == "__main__":
    unittest.main()
