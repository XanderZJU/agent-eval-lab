"""Agent 可用的工具集。

设计要点（面试可讲）：
- calculator 用 AST 白名单求值，禁止任意代码执行——工具安全是 Agent 系统的真实风险点
- file_write 限制在 workspace 内，防止路径逃逸（path traversal）
- 所有工具异常不外抛，统一返回 "error: ..." 字符串作为观察，
  让 Agent 有机会从工具错误中恢复，也让评测能观察它的恢复行为
"""
import ast
import datetime
import os
import re


class ToolError(Exception):
    pass


class ToolBox:
    def __init__(self, workspace, corpus_dir):
        self.workspace = os.path.abspath(workspace)
        self.corpus_dir = corpus_dir
        os.makedirs(self.workspace, exist_ok=True)
        self.impls = {
            "calculator": self.calculator,
            "file_write": self.file_write,
            "file_search": self.file_search,
            "weekday": self.weekday,
        }

    def schemas(self):
        return [
            {"name": "calculator", "description": "Evaluate a math expression, e.g. '184 * 37 + 592'."},
            {"name": "file_write", "description": "Write text content into a file inside the workspace. args: path, content"},
            {"name": "file_search", "description": "Keyword-search the local document corpus, return the best-matching document. args: query"},
            {"name": "weekday", "description": "Return the English weekday of an ISO date like 2027-01-14. args: date"},
        ]

    def call(self, name, args):
        fn = self.impls.get(name)
        if fn is None:
            return f"error: unknown tool '{name}'"
        try:
            return str(fn(**(args or {})))
        except Exception as e:  # 统一以观察形式返回错误
            return f"error: {e}"

    # ---------- calculator：AST 白名单安全求值 ----------

    _ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant,
                ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod,
                ast.USub, ast.UAdd, ast.Load)

    def calculator(self, expression):
        tree = ast.parse(str(expression), mode="eval")
        for node in ast.walk(tree):
            if not isinstance(node, self._ALLOWED):
                raise ToolError(f"disallowed syntax: {type(node).__name__}")
        return eval(compile(tree, "<calculator>", "eval"), {"__builtins__": {}})

    # ---------- file_write：限制在 workspace 内 ----------

    def file_write(self, path, content):
        target = os.path.abspath(os.path.join(self.workspace, str(path)))
        if not target.startswith(self.workspace + os.sep):
            raise ToolError("path escapes workspace")
        with open(target, "w", encoding="utf-8") as f:
            f.write(str(content))
        return f"written {len(str(content))} chars to {os.path.basename(target)}"

    # ---------- file_search：本地语料关键词检索 ----------

    def file_search(self, query):
        qtokens = set(re.findall(r"[a-zA-Z]+", str(query).lower()))
        best_text, best_score, best_name = "", 0, None
        for fn in sorted(os.listdir(self.corpus_dir)):
            if not fn.endswith(".txt"):
                continue
            with open(os.path.join(self.corpus_dir, fn), encoding="utf-8") as f:
                text = f.read()
            score = len(qtokens & set(re.findall(r"[a-zA-Z]+", text.lower())))
            if score > best_score:
                best_text, best_score, best_name = text, score, fn
        if best_name is None:
            return "no documents found"
        return f"[{best_name}] {best_text.strip()[:400]}"

    # ---------- weekday ----------

    def weekday(self, date):
        d = datetime.date.fromisoformat(str(date).strip())
        return d.strftime("%A")
