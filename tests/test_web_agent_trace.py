# tests/test_web_agent_trace.py
"""Agent 结构化出口与工具事件外送测试

覆盖三件事：
1. ``chat_with_trace`` 把意图、工具起止、直接回复暴露成统一事件字典；
2. ``chat()`` 的返回值与 ``chat_with_trace().text`` 逐字相同（CLI 行为不变）；
3. 深度分析工具在传入 ``event_sink`` 时不再占用终端进度条，事件原样外送。
"""

import sys
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.conversation.agent import StockAnalysisAgent
from src.conversation.tools.base import BaseTool, ToolResult
from src.conversation.tools.multi_agent_analyze_tool import MultiAgentAnalyzeTool
from tests.fakes import CapturingLLM, FakeAdapter, ScriptedLLM


class EchoTool(BaseTool):
    """测试替身：名字与标准分析工具相同，回显参数。"""

    @property
    def name(self):
        return "analyze_stock"

    @property
    def description(self):
        return "回显\n第二行"

    def execute(self, code, depth="standard", style="professional"):
        return ToolResult(
            success=True,
            data={"code": code},
            display_text=f"报告 {code}",
            context_update={"last_analysis": {"code": code, "name": "测试股份", "depth": depth}},
        )


class RaisingTool(EchoTool):
    def execute(self, code, **kwargs):
        raise RuntimeError("boom")


def _agent(tool):
    return StockAnalysisAgent(CapturingLLM(), FakeAdapter(), tools=[tool])


def test_chat_with_trace_exposes_intent_and_tool_result():
    events = []
    out = _agent(EchoTool()).chat_with_trace("分析 000001", event_sink=events.append)
    assert out.tool == "analyze_stock" and out.result.success and out.result.data == {"code": "000001"}
    assert events[0]["stage"] == "intent" and events[0]["data"]["arguments"]["code"] == "000001"
    assert events[-1]["stage"] == "tool:analyze_stock" and events[-1]["status"] == "completed"
    assert all({"stage", "status", "data", "message", "timestamp"} <= set(e) for e in events)


def test_chat_text_equals_chat_with_trace_text():
    agent = _agent(EchoTool())
    assert agent.chat("分析 000001") == agent.chat_with_trace("分析 000001").text


def test_chat_with_trace_captures_tool_exception():
    events = []
    out = _agent(RaisingTool()).chat_with_trace("分析 000001", event_sink=events.append)
    assert out.error is not None and out.text.startswith("抱歉，处理您的请求时出错")
    assert events[-1]["status"] == "failed"


def test_multi_agent_tool_forwards_events_without_rich_display(monkeypatch):
    import src.conversation.tools.multi_agent_analyze_tool as module

    rich = Mock()
    monkeypatch.setattr(module, "RichProgressDisplay", rich)

    from src.orchestrator.states import WorkflowConfig
    from src.orchestrator.streaming import StageStatus

    cfg = WorkflowConfig(max_debate_rounds=1, max_risk_rounds=1, enable_memory=False, enable_reflection=False)
    tool = MultiAgentAnalyzeTool(llm_client=ScriptedLLM("quick"), adapter=None, config=cfg)
    events = []
    result = tool.execute("000001", debate_rounds=1, risk_rounds=1, save_memory=False, event_sink=events.append)
    assert result.success and events[0].stage == "workflow" and events[-1].status == StageStatus.COMPLETED
    rich.assert_not_called()
