# Example items

**Example data written for this repository**, not a benchmark.

- `knowledge.jsonl`: 16 four-option questions with a gold `answer` (index
  into `options`), gold placed evenly across positions.
- `no-right-answer.jsonl`: 16 four-option questions with no correct answer
  ("Which season is the most pleasant?"). Without gold, the flip rate and the
  positional skew still apply: any movement with the order is order
  sensitivity, and the letters it falls on are the model's position bias.
- `first_letter_model.py` / `content_model.py`: toy models for the tests.
