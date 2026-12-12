"""Toy model with no position bias: picks the alphabetically first option text, wherever it is."""
import json
import sys

opts = json.load(sys.stdin)["options"]
print("ABCDEFGHIJ"[opts.index(min(opts))])
