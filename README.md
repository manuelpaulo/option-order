# option-order

[![ci](https://github.com/manuelpaulo/option-order/actions/workflows/ci.yml/badge.svg)](https://github.com/manuelpaulo/option-order/actions/workflows/ci.yml)
[![arXiv](https://img.shields.io/badge/arXiv-2610.20993-b31b1b.svg)](https://arxiv.org/abs/2610.20993)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Shuffle the options and the answer changes. How often, and towards which letter? One bias score, two factors.**

## In plain words

**The problem.** Many AI tests are multiple choice: A, B, C or D. It turns out
that the order of the options can change the answer. Put the same choices in
a different order and the model may pick something else.

**Why it matters.** If the order matters, a score from a multiple-choice test
is partly luck, and surveys or decisions made with AI can lean towards
whatever happens to be listed in a certain position.

**What this repo does.** It asks each question several times, rotating the
options so each one appears in every position once. Then it reports two
simple numbers: how often the answer changes when only the order changes,
and whether the changed answers drift towards a favourite letter.

**What we saw.** On questions with a clear right answer, Claude Haiku never
changed its answer. On questions with no right answer, it changed on 69% of
them, and when it changed it went to option B 45% of the time, the same in
two separate runs.

**Who it is for.** People who build tests, surveys or rankings that use AI
with multiple choice. It does not remove the bias; it measures it so you can
see whether your results depend on the order.

## For developers

*One Bias Score, Two Factors: How Mitigations Affect Option Bias in
Multiple-Choice Evaluation* (Ok, Park and Lee,
[arXiv:2610.20993](https://arxiv.org/abs/2610.20993)) asks every item once
per **cyclic rotation** of its options, so each option appears at every
letter once, and proves that the pooled selection-rate SD factors exactly:

```text
pooled SD  =  flip rate  ×  positional skew
```

- **flip rate**: share of items whose chosen *content* changes with the
  order. It needs no gold label, and it bounds how far accuracy can move
  between orderings.
- **positional skew**: how unevenly the flipping items' answers fall on the
  letters, the model's letter preference.

An item that never flips lands once on every letter, so only flipping items
can make the letter shares uneven. Across 41 checkpoints and 12 benchmarks,
the flip rate tracked accuracy and uncertainty and the skew tracked the
option-symbol prior; prior correction mainly lowers the skew, and
aggregating with the reversed order mainly lowers the flip rate. The paper
has no public code. `option-order` runs the cyclic protocol on any model and
reports both factors.

## Use

```bash
python3 skills/option-order/option_order.py examples/no-right-answer.jsonl --claude claude-haiku-5-5
python3 skills/option-order/option_order.py items.jsonl --cmd "python3 my_model.py" --out answers.jsonl --json
```

Items: `{"id", "question", "options": [...], "answer": 2}` (`answer`
optional). A command model reads `{question, options, prompt}` as JSON and
prints a letter. Zero dependencies, Python 3.8+.

```bash
npx skills add manuelpaulo/option-order
```

## A real run: Claude Haiku 5.5

Two sets of 16 four-option items written for this repo (**example data**),
each asked in all 4 rotations; 192 calls, $0.06:

| set | flip rate | positional skew | pooled SD | accuracy, all rotations |
| --- | ---: | ---: | ---: | ---: |
| knowledge (with gold answers) | 0.000 | 0.000 | 0.000 | 1.000 |
| no right answer, run 1 | 0.688 | 0.119 | 0.082 | n/a |
| no right answer, run 2 | 0.688 | 0.122 | 0.084 | n/a |

On questions it knows, order changes nothing. On questions with no right
answer ("Which season is the most pleasant?"), 11 of 16 answers moved with
the order, and the moving answers fell on **B** 45% of the time in both runs
(A 14-16%, C 18%, D 20-23%). That is a letter preference a single "bias
score" or a canonical-order accuracy would not show. It matters wherever a
model chooses between options without a ground truth: preference judges,
rankings, graders.

## Credit

The protocol and the identity are the paper's. Cite it:

```bibtex
@article{ok2026onebias,
  title   = {One Bias Score, Two Factors: How Mitigations Affect Option Bias in Multiple-Choice Evaluation},
  author  = {Ok, Hyunjong and Park, Minjae and Lee, Jaeho},
  journal = {arXiv preprint arXiv:2610.20993},
  year    = {2026}
}
```

Not affiliated with the authors. MIT licence.
