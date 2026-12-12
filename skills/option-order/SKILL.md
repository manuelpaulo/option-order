---
name: option-order
description: "Measure how much the order of multiple-choice options changes a model's answers, split into flip rate (order sensitivity) and positional skew (letter preference), which multiply to the pooled selection-bias score. Use when building or reporting a multiple-choice eval, an LLM ranking or a grader that picks among options. Based on arXiv:2610.20993."
---

# option-order

A single "selection bias" number mixes two things: how often order changes
the answer, and which letters the changed answers land on (arXiv:2610.20993).

## Procedure

1. Put the items in JSONL: `id`, `question`, `options` (same count for all),
   optional `answer` (index of the correct option).
2. Run `python3 option_order.py items.jsonl --claude MODEL` or
   `--cmd "python3 my_model.py"` (next to this file). Each item is asked once
   per cyclic rotation, so every option appears at every letter.
3. Report the flip rate and positional skew separately, plus accuracy over
   all rotations and its range. Accuracy from the canonical order alone can
   be off by up to the flip rate.

## Example

```text
option-order: 16 items x 4 cyclic orderings (16 complete, parse 64/64)
  flip rate         0.688
  positional skew   0.119
  pooled SD         0.082   = flip rate x positional skew
  letters, flipping items:   A 0.16  B 0.45  C 0.18  D 0.20
```

## Validation

`pooled SD` equals `flip rate x positional skew` (the identity is exact for
cyclic orderings); a mismatch means items are incomplete or unparsed.

## If something goes wrong

- Parse success below 100%: the model is not answering with a single letter;
  tighten its prompt before reading the other numbers.
- Items with different numbers of options: split them into files by option
  count (exit 2 otherwise).
