"""主实验：用"强/弱"两个确定性基准模型跑完整评测套件，生成报告与图表。

运行（在项目根目录）：
    python experiments/run_eval.py
输出：
    results/report.md             逐任务明细表
    results/pass_by_category.png  分类别通过率对比
    results/failure_modes.png     失败模式分布对比

接入真实模型（评测 DeepSeek/Qwen 等）：
    设置环境变量 AGENT_EVAL_API_KEY，然后把 MockModel 换成 OpenAICompatible：
        from agent_eval_lab.models import OpenAICompatible
        model = OpenAICompatible()  # 默认 deepseek-chat
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent_eval_lab.models import MockModel
from agent_eval_lab.tasks import builtin_suite
from agent_eval_lab.evaluator import evaluate
from agent_eval_lab.report import (
    write_markdown, plot_pass_by_category, plot_failure_modes,
)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CORPUS = os.path.join(ROOT, "tasks_data", "corpus")
OUT = os.path.join(ROOT, "results")
os.makedirs(OUT, exist_ok=True)

suite = builtin_suite()
all_results = {}
for profile in ("strong", "weak"):
    model = MockModel(profile)
    ws = os.path.join(OUT, f"workspace_{profile}")
    results = evaluate(model, suite, ws, CORPUS)
    all_results[profile] = results
    passed = sum(r["passed"] for r in results)
    print(f"[{profile}] pass {passed}/{len(results)}")
    for r in results:
        mark = "PASS" if r["passed"] else f"FAIL({r['fail_mode']})"
        print(f"   {r['task'].id:8s} {mark:26s} steps={r['n_steps']} final={r['final'][:30]!r}")

write_markdown(all_results, os.path.join(OUT, "report.md"))
plot_pass_by_category(all_results, os.path.join(OUT, "pass_by_category.png"))
plot_failure_modes(all_results, os.path.join(OUT, "failure_modes.png"))
print("saved -> results/report.md, pass_by_category.png, failure_modes.png")
