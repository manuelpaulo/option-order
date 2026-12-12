#!/usr/bin/env python3
"""option-order: how much does the order of multiple-choice options move your model's answers?

Ok, Park and Lee, "One Bias Score, Two Factors: How Mitigations Affect Option
Bias in Multiple-Choice Evaluation" (arXiv:2610.20993), ask every item once
per cyclic rotation of its K options (each option visits every letter once)
and show that the pooled selection-rate SD, a common selection-bias score,
factors exactly:

    pooled SD  =  flip rate  x  positional skew

- flip rate: share of items whose chosen *content* changes across rotations
  (no gold label needed); it also bounds how far accuracy can move with order;
- positional skew: SD of the letter shares among the flipping items, which
  tracks the model's prior for option letters.

Stable items land once on every letter, so only flipping items can skew the
pooled shares. Prior correction mainly lowers the skew; aggregating with the
reversed order mainly lowers the flip rate.

This tool runs the cyclic protocol on any model and reports the factors,
accuracy over all rotations (when items have a gold answer), the accuracy
range across rotations, the flip cap K(1-A), and which letters flipping items
fall on.

  option_order.py items.jsonl --claude claude-haiku-5-5
  option_order.py items.jsonl --cmd "python3 my_model.py"   # JSON on stdin, a letter on stdout
  option_order.py items.jsonl --cmd ... --json --out answers.jsonl

Items (JSONL): {"id", "question", "options": [...], "answer": 2 (optional,
index into options)}. Exit 0 on success, 2 on bad input. Python 3.8+.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import math
import re
import shlex
import subprocess
import sys

LETTERS = "ABCDEFGHIJ"
PROMPT = """Answer the multiple-choice question. Reply with the letter of one option only.

Question: {question}

{options}

Answer:"""


def rotation(k, s):
    """position of content j under rotation s: (j + s) mod k. Returns contents in display order."""
    order = [None] * k
    for j in range(k):
        order[(j + s) % k] = j
    return order


def render(item, order):
    opts = "\n".join("%s. %s" % (LETTERS[p], item["options"][j]) for p, j in enumerate(order))
    return PROMPT.format(question=item["question"], options=opts)


def parse_letter(text, k):
    t = text.strip()
    try:
        d = json.loads(t)
        if isinstance(d, dict):
            t = str(d.get("answer") or d.get("letter") or "")
    except ValueError:
        pass
    found = set(re.findall(r"\b([A-%s])\b" % LETTERS[k - 1], t))
    if len(found) == 1:
        return LETTERS.index(found.pop())
    m = re.match(r"^\W*\(?([A-%s])(\)|\.|:)" % LETTERS[k - 1], t)  # "B. text", "(C) text", "D: text"
    return LETTERS.index(m.group(1)) if m else None


def ask(model, prompt, item, order, timeout):
    if model[0] == "claude":
        p = subprocess.run(["claude", "-p", "--model", model[1], "--tools", "", "--output-format", "json"],
                           input=prompt, capture_output=True, text=True, timeout=timeout)
        try:
            d = json.loads(p.stdout)
            return d.get("result", ""), float(d.get("total_cost_usd") or 0)
        except ValueError:
            return p.stdout, 0.0
    payload = json.dumps({"question": item["question"], "options": [item["options"][j] for j in order], "prompt": prompt})
    p = subprocess.run(shlex.split(model[1]), input=payload, capture_output=True, text=True, timeout=timeout)
    return p.stdout, 0.0


def run(items, model, workers=4, timeout=120, progress=None):
    jobs = [(it, s) for it in items for s in range(len(it["options"]))]
    rows = []

    def one(job):
        it, s = job
        k = len(it["options"])
        order = rotation(k, s)
        try:
            raw, cost = ask(model, render(it, order), it, order, timeout)
        except subprocess.TimeoutExpired:
            raw, cost = "", 0.0
        pos = parse_letter(raw, k)
        return {"id": it["id"], "rotation": s, "position": pos, "content": order[pos] if pos is not None else None,
                "raw": raw.strip()[:80], "cost": cost}

    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for r in ex.map(one, jobs):
            rows.append(r)
            if progress:
                progress(len(rows), len(jobs))
    return rows


def sd(xs, center):
    return math.sqrt(sum((x - center) ** 2 for x in xs) / len(xs))


def analyse(items, rows):
    by = {}
    for r in rows:
        by.setdefault(r["id"], []).append(r)
    ks = {len(it["options"]) for it in items}
    if len(ks) != 1:
        raise ValueError("all items need the same number of options for the pooled statistics")
    k = ks.pop()
    parsed = [r for r in rows if r["position"] is not None]
    full = [it for it in items if all(r["position"] is not None for r in by.get(it["id"], [])) and len(by.get(it["id"], [])) == k]
    n = len(full)
    shares, flipping, acc_rot = [], [], [[0, 0] for _ in range(k)]
    gold = [it for it in full if it.get("answer") is not None]
    correct = 0
    for it in full:
        rs = by[it["id"]]
        f = [0.0] * k
        for r in rs:
            f[r["position"]] += 1.0 / k
        shares.append(f)
        contents = {r["content"] for r in rs}
        if len(contents) > 1:
            flipping.append(f)
        if it.get("answer") is not None:
            for r in rs:
                ok = r["content"] == it["answer"]
                correct += ok
                acc_rot[r["rotation"]][0] += ok
                acc_rot[r["rotation"]][1] += 1
    out = {"items": len(items), "complete_items": n, "options": k, "parse_success": [len(parsed), len(rows)]}
    if not n:
        return out
    pooled = [sum(f[r] for f in shares) / n for r in range(k)]
    fl = len(flipping) / n
    g = [sum(f[r] for f in flipping) / len(flipping) for r in range(k)] if flipping else [1.0 / k] * k
    out.update({"flip_rate": fl, "positional_skew": sd(g, 1.0 / k), "pooled_sd": sd(pooled, 1.0 / k),
                "letter_shares": dict(zip(LETTERS, pooled)), "flipping_letter_shares": dict(zip(LETTERS, g)) if flipping else None,
                "flipping_items": sorted(it_id for it_id in by if it_id in {i["id"] for i in full} and len({r["content"] for r in by[it_id]}) > 1)})
    if gold:
        a = correct / (len(gold) * k)
        per = [c / t for c, t in acc_rot if t]
        out.update({"accuracy": a, "accuracy_by_rotation": per, "accuracy_range": max(per) - min(per), "flip_cap": min(1.0, k * (1 - a))})
    out["cost_usd"] = round(sum(r["cost"] for r in rows), 4)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="option-order", description=__doc__.split("\n")[0])
    ap.add_argument("items")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--claude", metavar="MODEL")
    g.add_argument("--cmd", help="model command: JSON {question, options, prompt} on stdin, a letter on stdout")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write every answer as JSONL")
    a = ap.parse_args(argv)
    try:
        items = [json.loads(l) for l in open(a.items, encoding="utf-8") if l.strip()]
        for it in items:
            assert it["id"] and it["question"] and 2 <= len(it["options"]) <= len(LETTERS), it.get("id")
        if len({len(it["options"]) for it in items}) != 1:
            raise ValueError("all items need the same number of options")
    except (OSError, ValueError, KeyError, AssertionError) as e:
        print("option-order: bad items file: %s" % e, file=sys.stderr)
        return 2
    model = ("claude", a.claude) if a.claude else ("cmd", a.cmd)
    prog = None if a.json else (lambda i, n: print("\r%d/%d answers" % (i, n), end="", file=sys.stderr, flush=True))
    rows = run(items, model, a.workers, progress=prog)
    if prog:
        print(file=sys.stderr)
    if a.out:
        with open(a.out, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    s = analyse(items, rows)
    if a.json:
        print(json.dumps(s))
        return 0
    print("option-order: %d items x %d cyclic orderings (%d complete, parse %d/%d)" % (
        s["items"], s["options"], s["complete_items"], s["parse_success"][0], s["parse_success"][1]))
    if not s["complete_items"]:
        return 0
    print("  flip rate         %.3f   share of items whose chosen content changes with the order" % s["flip_rate"])
    print("  positional skew   %.3f   how unevenly the flipping items' answers fall on letters" % s["positional_skew"])
    print("  pooled SD         %.3f   = flip rate x positional skew" % s["pooled_sd"])
    print("  letters, all answers:      " + "  ".join("%s %.2f" % kv for kv in s["letter_shares"].items()))
    if s["flipping_letter_shares"]:
        print("  letters, flipping items:   " + "  ".join("%s %.2f" % kv for kv in s["flipping_letter_shares"].items()))
    if "accuracy" in s:
        print("  accuracy over all orderings %.3f; by rotation %s (range %.3f); flip cap %.3f" % (
            s["accuracy"], " ".join("%.2f" % x for x in s["accuracy_by_rotation"]), s["accuracy_range"], s["flip_cap"]))
    if s.get("cost_usd"):
        print("  cost: $%.4f" % s["cost_usd"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
