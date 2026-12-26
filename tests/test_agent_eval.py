"""测试：不需要 pytest，直接运行  python tests/test_agent_eval.py

覆盖：工具安全、Agent 循环保护、失败归因、以及端到端确定性基准
（强模型通过率必须严格高于弱模型——评测框架自身的回归测试）。
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent_eval_lab.models import MockModel
from agent_eval_lab.tools import ToolBox, ToolError
from agent_eval_lab.agent import Agent, parse_action
from agent_eval_lab.tasks import Task, grade, builtin_suite
from agent_eval_lab.evaluator import evaluate

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CORPUS = os.path.join(ROOT, "tasks_data", "corpus")
TMP = os.path.join(ROOT, "results", "workspace_tests")


def check(name, cond):
    assert cond, f"FAILED: {name}"
    print(f"  ok: {name}")


tb = ToolBox(os.path.join(TMP, "tools"), CORPUS)

# 1. calculator：正常计算 + 拒绝代码注入
check("calculator basic", tb.calculator("2 + 3 * 4") == 14)
try:
    tb.calculator("__import__('os').system('echo hacked')")
    raise AssertionError("injection not blocked")
except ToolError:
    print("  ok: calculator blocks injection")

# 2. file_write：路径逃逸必须被拒绝
try:
    tb.file_write("../evil.txt", "x")
    raise AssertionError("path escape not blocked")
except ToolError:
    print("  ok: file_write blocks path escape")

# 3. parse_action：容忍代码块包装
kind, _, ans, _ = parse_action('```json\n{"thought": "t", "final_answer": "42"}\n```')
check("parse_action handles code fence", kind == "final" and ans == "42")

# 4. Agent 循环保护：永远输出乱码 -> parse_error；重复同一调用 -> loop_or_stuck
class GarbageModel:
    def generate(self, messages):
        return "I refuse to output JSON."

class LoopModel:
    def generate(self, messages):
        return json.dumps({"thought": "t", "action": "weekday", "args": {"date": "2027-01-14"}})

t = Agent(GarbageModel(), tb).run("anything")
check("parse_error terminates loop", t.status == "parse_error")
t = Agent(LoopModel(), tb).run("anything")
check("repeated call detected", t.status == "loop_or_stuck")

# 5. 数值评分器：容差与拒绝
task = Task("t", "calc", "x", "numeric", 100, ("calculator",))
class FakeTraj:
    status = "finished"
    final_answer = "the answer is 100.0"
check("numeric grader tolerance", grade(task, FakeTraj(), TMP))
FakeTraj.final_answer = "99"
check("numeric grader rejects", not grade(task, FakeTraj(), TMP))

# 6. 端到端：完整套件，强模型必须严格好于弱模型（确定性基准）
suite = builtin_suite()
strong = evaluate(MockModel("strong"), suite, os.path.join(TMP, "strong"), CORPUS)
weak = evaluate(MockModel("weak"), suite, os.path.join(TMP, "weak"), CORPUS)
ps = sum(r["passed"] for r in strong)
pw = sum(r["passed"] for r in weak)
print(f"  strong {ps}/12, weak {pw}/12")
check("strong beats weak", ps > pw)
check("deterministic benchmark: strong == 10/12", ps == 10)
check("deterministic benchmark: weak == 3/12", pw == 3)

print("\n6/6 tests passed.")
