# agent-eval-lab

AI Agent 自动化评测框架：给定任务套件，驱动 ReAct 智能体执行，**不采信模型自报的结果**，而是校验真实世界状态（文件内容、数值答案），并对失败案例做自动归因分类。

造这个轮子的动机：业界评测 Agent 的普遍痛点是"通过率 75%"这种数字无法指导改进——必须拆解成**失败模式分布**（是幻觉？工具不会用？多步规划缺失？还是格式错误？）。本框架把这套思路完整实现了一遍。

## 结果（内置确定性基准）

用两个脚本化基准模型（strong / weak）验证框架本身的判别力：

| 模型 | 通过率 | 失败构成 |
|---|---|---|
| strong | **10/12 (83%)** | wrong_answer × 2 |
| weak | **3/12 (25%)** | no_tool_guess × 6、incomplete_toolchain × 2、wrong_answer × 1 |

![pass rate by category](results/pass_by_category.png)

![failure mode distribution](results/failure_modes.png)

完整逐任务明细见 [results/report.md](results/report.md)。

## 架构

| 组件 | 实现要点 |
|---|---|
| ReAct 主循环（`agent.py`） | JSON 动作协议；三重终止保护：解析失败 / 重复调用检测 / 步数上限 |
| 工具注册表（`tools.py`） | 计算器（**AST 白名单求值**，拒绝代码注入）、文件写入（**防路径逃逸**）、本地语料检索、日期工具；工具异常统一转为观察返回，不炸掉循环 |
| 评分器（`tasks.py`） | numeric（容差）/ keyword / file_exact / file_contains；文件类任务以**工作区真实状态**为准 |
| 失败归因（`evaluator.py`） | 5 类失败模式自动分类（见下） |
| 模型后端（`models.py`） | 可插拔：确定性 Mock（离线回归基准）+ OpenAI 兼容 API（DeepSeek/Qwen/Kimi，环境变量读 key，标准库实现零依赖） |

**失败模式 taxonomy**：
`parse_error`（格式能力）/ `loop_or_stuck`（规划卡死）/ `no_tool_guess`（该用工具却编造答案，即幻觉）/ `incomplete_toolchain`（多步流程缺失）/ `wrong_answer`（流程正确但结果错误）

## 项目结构

```
agent-eval-lab/
├── agent_eval_lab/
│   ├── models.py       # 可插拔模型后端：Mock（确定性基准）/ OpenAI 兼容 API
│   ├── tools.py        # 工具注册表（含安全设计）
│   ├── agent.py        # ReAct 主循环 + 轨迹记录
│   ├── tasks.py        # 任务套件 + 评分器
│   ├── evaluator.py    # 评测执行 + 失败模式自动分类
│   └── report.py       # Markdown 报告 + 图表
├── tasks_data/corpus/  # 检索任务的本地文档库
├── experiments/run_eval.py
├── tests/test_agent_eval.py  # 6 组断言（含端到端确定性基准）
└── results/            # 报告与图表
```

## 快速开始

```bash
pip install -r requirements.txt
python tests/test_agent_eval.py     # 6/6 通过再继续
python experiments/run_eval.py      # 生成 results/ 下的报告与图表
```

## 接入真实模型

```bash
# 以 DeepSeek 为例（也可指向任意 OpenAI 兼容端点）
set AGENT_EVAL_API_KEY=sk-xxx        # Windows PowerShell: $env:AGENT_EVAL_API_KEY="sk-xxx"
```

```python
from agent_eval_lab.models import OpenAICompatible
from agent_eval_lab.tasks import builtin_suite
from agent_eval_lab.evaluator import evaluate

results = evaluate(OpenAICompatible(), builtin_suite(), "results/workspace_ds", "tasks_data/corpus")
```

## 设计取舍（FAQ 形式见代码注释）

- **为什么要 Mock 后端**：评测框架自身必须有确定性的回归基准——如果评测器分不清"强模型"和"弱模型"，它的结论就不可信。本项目用 strong/weak 两个脚本化模型验证了框架的判别力（83% vs 25%）。
- **为什么 grader 校验工作区状态**：LLM 倾向于声称"已完成"。评价 Agent 的唯一可靠依据是它造成的外部效果。
- **`^` 陷阱**：任务 calc_4 中 strong 模型把乘方写成 Python 的异或语法 `2^10`，被 AST 白名单拒绝后未能恢复——框架如实记录了这类"工具错误恢复失败"。

## 局限与扩展方向

LLM-as-judge 评分器、并发评测与速率限制、轨迹聚类分析、接入 CI 做模型版本回归、更大的任务套件（当前 12 题为演示规模）。

## 开发方式

本项目在 AI 结对编程（Claude）辅助下完成：评测框架的架构设计、失败模式 taxonomy、验证标准由作者制定，代码经作者逐行审阅并理解。设计范式（ReAct、eval harness）为业界公开标准，全部代码为原创实现。
