"""模型后端：Agent 的"大脑"是可插拔的。

- MockModel：脚本化的确定性后端，模拟"强/弱"两个模型的典型行为差异。
  作用有二：(1) 无 API key 也能离线演示完整评测流程；
  (2) 给评测框架自身提供可复现的回归测试基准——评测器自己必须先被验证。
- OpenAICompatible：接入任意 OpenAI 兼容 API（DeepSeek / Qwen / Kimi 等），
  从环境变量读取 key，零第三方依赖（标准库 urllib）。
"""
import json
import os
import re
import urllib.request


def _act(thought, action, args):
    return json.dumps({"thought": thought, "action": action, "args": args}, ensure_ascii=False)


def _final(thought, answer):
    return json.dumps({"thought": thought, "final_answer": answer}, ensure_ascii=False)


class MockModel:
    """脚本化策略模型，profile='strong' 或 'weak'。

    强模型：总是先调用正确的工具，偶尔在细节上犯错（脚本化的两处失误）。
    弱模型：典型失败行为——该用工具时直接编造答案、多步任务做一半就收工、
    写文件时画蛇添足。这些都是真实 LLM Agent 的常见失败模式。
    """

    def __init__(self, profile="strong"):
        assert profile in ("strong", "weak")
        self.profile = profile

    def generate(self, messages):
        user = next(m["content"] for m in messages if m["role"] == "user")
        obs = [m["content"] for m in messages if m["role"] == "observation"]
        return self._policy(user, obs)

    # ---------- 策略分发 ----------

    def _policy(self, user, obs):
        t = user.lower()
        if "day of the week" in t:
            return self._date(user, obs)
        if "find" in t and "write" in t:
            return self._multi(user, obs)
        if "document" in t:
            return self._retr(user, obs)
        if "create a file" in t or "write the string" in t:
            return self._file(user, obs)
        return self._calc(user, obs)

    # ---------- 计算任务 ----------

    def _calc(self, user, obs):
        t = user.lower()
        if self.profile == "weak":
            if "184 * 37" in user:  # 弱模型只会一步算式
                if not obs:
                    return _act("One-step arithmetic, use the calculator.",
                                "calculator", {"expression": "184 * 37 + 592"})
                return _final("Tool result.", obs[-1])
            # 多步/换算题：不用工具，直接编造
            for k, v in {"20% off": "225", "15% of 860": "500", "2^10": "1077"}.items():
                if k in t:
                    return _final("Mental math should be fine.", v)
        if not obs:
            if "184 * 37" in user:
                expr = "184 * 37 + 592"
            elif "20% off" in t:
                expr = "245 * (1 - 20/100)"
            elif "15% of 860" in t:
                expr = "0.15 * 860 * 4 - 17"
            elif "2^10" in user:
                expr = "2^10 + 5^3"  # 脚本化失误：^ 在 Python 里是异或不是乘方
            else:
                return _final("No idea.", "0")
            return _act("Use the calculator for exact arithmetic.", "calculator",
                        {"expression": expr})
        return _final("Report the tool result.", obs[-1])

    # ---------- 文件任务 ----------

    def _file(self, user, obs):
        if obs:
            return _final("File written.", "Done")
        fname = re.search(r"named '([^']+)'", user).group(1)
        if "exactly:" in user:
            content = user.split("exactly:", 1)[1].strip()
        else:
            quoted = [s for s in re.findall(r"'([^']+)'", user) if s != fname]
            content = quoted[0] if quoted else ""
            if self.profile == "weak":
                content += " mechanics"  # 弱模型画蛇添足
        return _act("Write the file as instructed.", "file_write",
                    {"path": fname, "content": content})

    # ---------- 检索任务 ----------

    def _retr(self, user, obs):
        t = user.lower()
        if self.profile == "weak":
            # 弱模型不检索，凭"印象"编造
            if "critical point" in t:
                return _final("I recall it is around a half.", "0.5")
            if "optimizer" in t:
                return _final("Probably some gradient descent.", "gradient descent")
            return _final("Guess the acronym.", "Two-Field Ising Model")
        if not obs:
            if "critical point" in t:
                q = "TFIM critical point"
            elif "optimizer" in t:
                q = "VQE optimizer"
            else:
                q = "TFIM full name"
            return _act("Search the local documents first.", "file_search", {"query": q})
        if "critical point" in t:
            return _final("From the document.", "1")
        if "optimizer" in t:
            return _final("From the document.", "SGD")  # 脚本化失误：检索到了仍答错
        return _final("From the document.", "Transverse-Field Ising Model")

    # ---------- 多步任务 ----------

    def _multi(self, user, obs):
        is_calc = "h * 100" in user
        n = len(obs)
        query = "TFIM critical point" if is_calc else "VQE optimizer"
        if self.profile == "weak":
            if n == 0:
                return _act("Search first.", "file_search", {"query": query})
            # 检索完就觉得"差不多了"，不写文件 → 步骤缺失
            return _final("I have the info, good enough.", "Done")
        if n == 0:
            return _act("Search the documents.", "file_search", {"query": query})
        if is_calc:
            if n == 1:
                return _act("The document says h = 1; scale it.", "calculator",
                            {"expression": "1 * 100"})
            if n == 2:
                return _act("Save the computed value.", "file_write",
                            {"path": "result.txt", "content": obs[-1]})
            return _final("All steps done.", "Done")
        if n == 1:
            return _act("The document says Adam; save it.", "file_write",
                        {"path": "opt.txt", "content": "Adam"})
        return _final("All steps done.", "Done")

    # ---------- 日期任务 ----------

    def _date(self, user, obs):
        if not obs:
            d = re.search(r"\d{4}-\d{2}-\d{2}", user).group(0)
            return _act("Use the weekday tool.", "weekday", {"date": d})
        return _final("Tool said so.", obs[-1])


class OpenAICompatible:
    """任意 OpenAI 兼容聊天接口（DeepSeek、Qwen、Kimi 等）。

    环境变量：
        AGENT_EVAL_API_KEY  （或 OPENAI_API_KEY）
        AGENT_EVAL_BASE_URL （默认 https://api.deepseek.com）
        AGENT_EVAL_MODEL    （默认 deepseek-chat）

    细节：多数聊天接口只接受 system/user/assistant 三种角色，
    因此 observation 以 user 角色加 "Observation:" 前缀回灌。
    """

    def __init__(self, api_key=None, base_url=None, model=None):
        self.api_key = api_key or os.environ.get("AGENT_EVAL_API_KEY") or os.environ.get("OPENAI_API_KEY")
        self.base_url = (base_url or os.environ.get("AGENT_EVAL_BASE_URL")
                         or "https://api.deepseek.com").rstrip("/")
        self.model = model or os.environ.get("AGENT_EVAL_MODEL", "deepseek-chat")
        if not self.api_key:
            raise RuntimeError("missing API key: set AGENT_EVAL_API_KEY")

    def generate(self, messages):
        mapped = []
        for m in messages:
            if m["role"] == "observation":
                mapped.append({"role": "user", "content": f"Observation: {m['content']}"})
            else:
                mapped.append({"role": m["role"], "content": m["content"]})
        payload = json.dumps(
            {"model": self.model, "messages": mapped, "temperature": 0}
        ).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + "/chat/completions", data=payload,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]
