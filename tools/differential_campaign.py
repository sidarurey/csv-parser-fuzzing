"""Long differential campaign: csvguard vs Python's csv module.

Generates N inputs over a small CSV alphabet (a b , " CR LF space x), runs the
differential oracle from fuzzing/oracles.py on each one, and prints every
disagreement that is *not* one of the two documented deviations. Used once
during the project to look for real parser defects (result: none).

Run:  python tools/differential_campaign.py            (30,000 inputs, ~10 s)
      python tools/differential_campaign.py 100000
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hypothesis import HealthCheck, given, seed, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

from csvguard import parse_csv  # noqa: E402
from fuzzing import oracles  # noqa: E402

ALPHABET = list('ab,"\r\n x')


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 30_000
    failures: list[str] = []
    count = {"n": 0}

    @seed(411)
    @settings(max_examples=n, database=None, deadline=None, phases=["generate"],
              suppress_health_check=list(HealthCheck))
    @given(st.text(alphabet=st.sampled_from(ALPHABET), max_size=14))
    def campaign(text):
        count["n"] += 1
        try:
            oracles.check_differential(parse_csv, text)
        except AssertionError as error:
            failures.append(str(error))

    campaign()
    print(f"{count['n']} inputs, {len(failures)} unexplained differences from stdlib csv")
    for line in failures[:20]:
        print("  ", line)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
