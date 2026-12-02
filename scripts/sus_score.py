"""Score the System Usability Scale (SUS) from a CSV of survey answers.

CSV columns: q1..q10 (integers 1-5, one row per respondent). Odd items are positively worded,
even items negatively worded. SUS = 2.5 * ( sum(odd-1) + sum(5-even) ). 68 is the usual benchmark.

    python scripts/sus_score.py docs/sus_responses.csv
"""
import sys

import numpy as np
import pandas as pd

df = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "docs/sus_responses_template.csv")
q = df[[f"q{i}" for i in range(1, 11)]].astype(float)
odd = (q[[f"q{i}" for i in (1, 3, 5, 7, 9)]] - 1).sum(axis=1)
even = (5 - q[[f"q{i}" for i in (2, 4, 6, 8, 10)]]).sum(axis=1)
sus = 2.5 * (odd + even)
n = len(sus)
se = sus.std(ddof=1) / np.sqrt(n) if n > 1 else float("nan")
print(f"respondents: {n}\nmean SUS: {sus.mean():.1f}  (95% CI +/- {1.96 * se:.1f})\nmedian: {sus.median():.1f}")
grade = "excellent (>80)" if sus.mean() > 80 else "good (68-80)" if sus.mean() >= 68 else "below average (<68)"
print("interpretation:", grade)
