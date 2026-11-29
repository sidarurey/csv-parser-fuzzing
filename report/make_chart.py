"""Figure 3: mutation kill rate per input strategy (iteration 1 vs 2)."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report" / "figures" / "kill_rate.png"

STRATS = ["random_text", "seeds_only", "csv_alphabet", "llm_seeded"]
LABELS = ["random text\n(no AI)", "LLM seeds,\nunmutated", "CSV alphabet\n(no AI)", "LLM seeds +\nmutation"]


def rates(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    runs, mutants = data["runs"], data["mutants"]
    return [100 * sum(m["strategies"][s]["kills"] for m in mutants) / (runs * len(mutants)) for s in STRATS]


v1 = rates(ROOT / "docs" / "evaluation_results_v1_before_fixes.json")
v2 = rates(ROOT / "docs" / "evaluation_results.json")

fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=200)
x = range(len(STRATS))
w = 0.38
b1 = ax.bar([i - w / 2 for i in x], v1, w, label="iteration 1 (original oracle)", color="#A9B4C8")
b2 = ax.bar([i + w / 2 for i in x], v2, w, label="iteration 2 (fixed oracle)", color=["#14213D", "#B34A18", "#14213D", "#B34A18"])
for bars in (b1, b2):
    for bar in bars:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.5, f"{bar.get_height():.0f}%",
                ha="center", va="bottom", fontsize=8)
ax.set_xticks(list(x), LABELS, fontsize=8)
ax.set_ylabel("Kill rate (100 campaigns)", fontsize=8)
ax.set_ylim(0, 100)
ax.tick_params(axis="y", labelsize=8)
ax.spines[["top", "right"]].set_visible(False)
from matplotlib.patches import Patch  # noqa: E402

ax.legend(
    handles=[
        Patch(color="#A9B4C8", label="iteration 1 (original oracle)"),
        Patch(color="#14213D", label="iteration 2, no AI"),
        Patch(color="#B34A18", label="iteration 2, uses LLM seeds"),
    ],
    fontsize=7, frameon=False, loc="upper left",
)
fig.tight_layout()
fig.savefig(OUT)
print("wrote", OUT)
