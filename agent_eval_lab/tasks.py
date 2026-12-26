"""任务套件与评分器（grader）。

核心原则：评分只看客观事实——最终答案的数值、关键词，
以及工作区里文件的真实状态；绝不采信模型自己声称的"我完成了"。
"""
import os
import re
from dataclasses import dataclass


@dataclass
class Task:
    id: str
    category: str
    instruction: str
    grader: str            # numeric / keyword / file_exact / file_contains
    expect: object
    requires_tools: tuple = ()  # 解决该任务所需的工具链，用于失败归因


def grade(task, traj, workspace):
    """返回 bool：任务是否真正完成。"""
    if traj.status != "finished":
        return False
    if task.grader == "numeric":
        m = re.search(r"-?\d+(\.\d+)?", traj.final_answer)
        return bool(m) and abs(float(m.group(0)) - float(task.expect)) < 1e-6
    if task.grader == "keyword":
        ans = traj.final_answer.lower()
        return all(k.lower() in ans for k in task.expect)
    if task.grader in ("file_exact", "file_contains"):
        path = os.path.join(workspace, task.expect["path"])
        if not os.path.exists(path):
            return False
        with open(path, encoding="utf-8") as f:
            content = f.read().strip()
        if task.grader == "file_exact":
            return content == task.expect["content"]
        return task.expect["content"].lower() in content.lower()
    raise ValueError(f"unknown grader: {task.grader}")


def builtin_suite():
    """内置任务套件：5 类 12 题，覆盖计算/文件/检索/多步/日期。"""
    return [
        Task("calc_1", "calc", "Calculate: 184 * 37 + 592", "numeric", 7400, ("calculator",)),
        Task("calc_2", "calc", "A jacket costs 245 yuan and is now 20% off. Calculate the final price.",
             "numeric", 196, ("calculator",)),
        Task("calc_3", "calc", "Calculate 15% of 860, then multiply the result by 4, then subtract 17.",
             "numeric", 499, ("calculator",)),
        Task("calc_4", "calc", "Calculate: 2^10 + 5^3", "numeric", 1149, ("calculator",)),
        Task("file_1", "file", "Create a file named 'todo.txt' whose content is exactly: buy milk",
             "file_exact", {"path": "todo.txt", "content": "buy milk"}, ("file_write",)),
        Task("file_2", "file", "Write the string 'quantum' into a file named 'q.txt'.",
             "file_exact", {"path": "q.txt", "content": "quantum"}, ("file_write",)),
        Task("retr_1", "retrieval",
             "Using the local documents, answer: what is the critical point h of the "
             "transverse-field Ising model in the thermodynamic limit? Give the number.",
             "numeric", 1, ("file_search",)),
        Task("retr_2", "retrieval",
             "According to the local documents, which optimizer was used to train the "
             "variational circuit in the VQE experiment? Answer with the name only.",
             "keyword", ["adam"], ("file_search",)),
        Task("retr_3", "retrieval",
             "According to the local documents, what does TFIM stand for? Give the full English name.",
             "keyword", ["transverse", "ising"], ("file_search",)),
        Task("multi_1", "multistep",
             "Find the critical point h of the transverse-field Ising model from the local "
             "documents, calculate h * 100, and write the result into a file named 'result.txt'.",
             "file_contains", {"path": "result.txt", "content": "100"},
             ("file_search", "calculator", "file_write")),
        Task("multi_2", "multistep",
             "Find which optimizer the VQE experiment used from the local documents, "
             "then write the name into a file named 'opt.txt'.",
             "file_contains", {"path": "opt.txt", "content": "adam"},
             ("file_search", "file_write")),
        Task("date_1", "date", "What day of the week is 2027-01-14? Answer in English.",
             "keyword", ["thursday"], ("weekday",)),
    ]
