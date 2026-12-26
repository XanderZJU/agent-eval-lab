"""ReAct 风格的 Agent 主循环。

每一轮：模型输出一个 JSON 对象 ——
  调用工具：{"thought": "...", "action": "<工具名>", "args": {...}}
  最终作答：{"thought": "...", "final_answer": "..."}

循环内建三种终止保护（对应真实 Agent 系统的典型故障）：
- parse_error：模型输出无法解析为协议 JSON
- loop_or_stuck：同一张调用（工具+参数）重复出现，说明卡死
- max_steps：超过步数上限，强制终止
"""
import json
import re
from dataclasses import dataclass, field

MAX_STEPS = 8

SYSTEM_PROMPT = """You are an agent that solves tasks step by step using tools.
Respond with EXACTLY ONE JSON object per turn and nothing else:
- to call a tool: {{"thought": "...", "action": "<tool>", "args": {{...}}}}
- to finish:      {{"thought": "...", "final_answer": "..."}}

Available tools:
{tools}
"""


@dataclass
class Step:
    thought: str
    action: str
    args: dict
    observation: str


@dataclass
class Trajectory:
    instruction: str
    steps: list = field(default_factory=list)
    final_answer: str = ""
    status: str = "max_steps"  # finished / max_steps / loop_or_stuck / parse_error


def parse_action(raw):
    """从模型原始输出中提取动作。容错：允许输出包在代码块里。"""
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise ValueError("no JSON object found in model output")
    obj = json.loads(m.group(0))
    if "final_answer" in obj:
        return "final", str(obj.get("thought", "")), str(obj["final_answer"]), {}
    return "tool", str(obj.get("thought", "")), str(obj["action"]), dict(obj.get("args", {}))


class Agent:
    def __init__(self, model, toolbox, max_steps=MAX_STEPS):
        self.model = model
        self.toolbox = toolbox
        self.max_steps = max_steps

    def run(self, instruction):
        tools_desc = "\n".join(f"- {t['name']}: {t['description']}" for t in self.toolbox.schemas())
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT.format(tools=tools_desc)},
            {"role": "user", "content": instruction},
        ]
        traj = Trajectory(instruction)
        seen_calls = set()

        for _ in range(self.max_steps):
            raw = self.model.generate(messages)
            messages.append({"role": "assistant", "content": raw})

            try:
                kind, thought, action, args = parse_action(raw)
            except (ValueError, json.JSONDecodeError, KeyError):
                traj.status = "parse_error"
                return traj

            if kind == "final":
                traj.final_answer = action  # parse_action 此时返回的是答案文本
                traj.status = "finished"
                return traj

            call_key = (action, json.dumps(args, sort_keys=True))
            if call_key in seen_calls:
                traj.status = "loop_or_stuck"
                return traj
            seen_calls.add(call_key)

            observation = self.toolbox.call(action, args)
            traj.steps.append(Step(thought, action, args, observation))
            messages.append({"role": "observation", "content": observation})

        traj.status = "max_steps"
        return traj
