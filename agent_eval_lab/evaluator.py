"""评测执行器 + 失败模式自动分类。

失败模式 taxonomy（本项目的核心设计之一）：
- parse_error          模型输出不符合协议（格式能力问题）
- loop_or_stuck        重复同一调用或超步数（规划能力问题）
- no_tool_guess        该用工具一个都没用，直接编造答案（幻觉）
- incomplete_toolchain 用了部分工具但流程没走完（多步规划缺失）
- wrong_answer         工具链走完了但结果仍错（细节可靠性问题）

这套分类的价值：把"通过率 75%"这样粗糙的数字，拆解成
"到底是哪里不行"，这才是对模型改进有指导意义的评测。
"""
import os
from collections import Counter

from .agent import Agent
from .tools import ToolBox
from .tasks import grade


def classify_failure(task, traj):
    if traj.status == "parse_error":
        return "parse_error"
    if traj.status in ("max_steps", "loop_or_stuck"):
        return "loop_or_stuck"
    used = {s.action for s in traj.steps}
    required = set(task.requires_tools)
    if required and not (used & required):
        return "no_tool_guess"
    if required and not required.issubset(used):
        return "incomplete_toolchain"
    return "wrong_answer"


def evaluate(model, suite, workspace, corpus_dir):
    """逐个任务跑 Agent 并评分。每个任务使用独立工作区，避免文件状态串扰。"""
    results = []
    for task in suite:
        tw = os.path.join(workspace, task.id)
        toolbox = ToolBox(tw, corpus_dir)
        traj = Agent(model, toolbox).run(task.instruction)
        passed = grade(task, traj, tw)
        results.append({
            "task": task,
            "passed": passed,
            "fail_mode": "" if passed else classify_failure(task, traj),
            "n_steps": len(traj.steps),
            "final": traj.final_answer,
            "status": traj.status,
        })
    return results


def failure_counter(results):
    return Counter(r["fail_mode"] for r in results if not r["passed"])
