"""评测报告生成：Markdown 明细表 + 两张可视化图。"""
import os
from collections import Counter, defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def write_markdown(all_results, path):
    lines = ["# Agent Evaluation Report", ""]
    for name, results in all_results.items():
        passed = sum(r["passed"] for r in results)
        lines += [f"## model: {name}   pass {passed}/{len(results)}", "",
                  "| task | category | result | fail mode | steps | final answer |",
                  "|---|---|---|---|---|---|"]
        for r in results:
            t = r["task"]
            lines.append(
                f"| {t.id} | {t.category} | {'PASS' if r['passed'] else 'FAIL'} | "
                f"{r['fail_mode'] or '-'} | {r['n_steps']} | {r['final'][:40]!r} |"
            )
        lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def plot_pass_by_category(all_results, path):
    cats = sorted({r["task"].category for rs in all_results.values() for r in rs})
    names = list(all_results.keys())
    rates = []
    for name in names:
        by_cat = defaultdict(lambda: [0, 0])
        for r in all_results[name]:
            by_cat[r["task"].category][1] += 1
            by_cat[r["task"].category][0] += r["passed"]
        rates.append([by_cat[c][0] / by_cat[c][1] for c in cats])

    x = range(len(cats))
    width = 0.8 / len(names)
    plt.figure(figsize=(8, 4.5))
    for i, (name, rate) in enumerate(zip(names, rates)):
        plt.bar([xi + i * width for xi in x], rate, width=width, label=name)
    plt.xticks([xi + width * (len(names) - 1) / 2 for xi in x], cats)
    plt.ylim(0, 1.05)
    plt.ylabel("pass rate")
    plt.title("pass rate by task category")
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


def plot_failure_modes(all_results, path):
    modes = sorted({r["fail_mode"] for rs in all_results.values()
                    for r in rs if r["fail_mode"]})
    names = list(all_results.keys())
    counts = []
    for name in names:
        c = Counter(r["fail_mode"] for r in all_results[name] if r["fail_mode"])
        counts.append([c.get(m, 0) for m in modes])

    x = range(len(modes))
    width = 0.8 / len(names)
    plt.figure(figsize=(8.5, 4.5))
    for i, (name, cnt) in enumerate(zip(names, counts)):
        plt.bar([xi + i * width for xi in x], cnt, width=width, label=name)
    plt.xticks([xi + width * (len(names) - 1) / 2 for xi in x], modes, rotation=12)
    plt.ylabel("count")
    plt.title("failure mode distribution")
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()
