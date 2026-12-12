"""Offline tests for option-order: rotations, parsing and the pooling identity."""
import json
import os
import random
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "skills", "option-order", "option_order.py")
sys.path.insert(0, os.path.dirname(TOOL))
import option_order as oo  # noqa: E402


def cli(items, model):
    p = subprocess.run([sys.executable, TOOL, os.path.join(ROOT, "examples", items), "--cmd",
                        "%s %s" % (sys.executable, os.path.join(ROOT, "examples", model)), "--json"], capture_output=True, text=True)
    return json.loads(p.stdout)


class OptionOrderTest(unittest.TestCase):
    def test_rotation_visits_every_position(self):
        k = 4
        seen = {j: set() for j in range(k)}
        for s in range(k):
            for pos, j in enumerate(oo.rotation(k, s)):
                seen[j].add(pos)
        self.assertTrue(all(v == set(range(k)) for v in seen.values()))
        self.assertEqual(oo.rotation(4, 0), [0, 1, 2, 3])

    def test_parse(self):
        self.assertEqual(oo.parse_letter("B", 4), 1)
        self.assertEqual(oo.parse_letter("(C) Corundum", 4), 2)
        self.assertEqual(oo.parse_letter("The answer is D.", 4), 3)
        self.assertIsNone(oo.parse_letter("A or B", 4))
        self.assertIsNone(oo.parse_letter("E", 4))

    def test_toy_models(self):
        a = cli("knowledge.jsonl", "first_letter_model.py")
        self.assertEqual(a["flip_rate"], 1.0)
        self.assertAlmostEqual(a["accuracy"], 0.25)
        self.assertAlmostEqual(a["letter_shares"]["A"], 1.0)
        c = cli("no-right-answer.jsonl", "content_model.py")
        self.assertEqual((c["flip_rate"], c["pooled_sd"]), (0.0, 0.0))

    def test_pooling_identity_on_random_answers(self):
        rng = random.Random(1)
        items = [{"id": "q%d" % i, "question": "q", "options": list("wxyz"), "answer": rng.randrange(4)} for i in range(50)]
        rows = []
        for it in items:
            sticky = rng.random() < 0.4
            for s in range(4):
                order = oo.rotation(4, s)
                pos = order.index(0) if sticky else rng.choice([0, 0, 1, 2, 3])
                rows.append({"id": it["id"], "rotation": s, "position": pos, "content": order[pos], "cost": 0})
        r = oo.analyse(items, rows)
        self.assertAlmostEqual(r["pooled_sd"], r["flip_rate"] * r["positional_skew"], places=12)
        self.assertLessEqual(r["accuracy_range"], r["flip_rate"] + 1e-12)
        self.assertLessEqual(r["flip_rate"], r["flip_cap"] + 1e-12)


if __name__ == "__main__":
    unittest.main()
