# src/orchestrator/streaming.py
"""
流式输出工作流

支持实时返回各阶段分析结果
"""

import time
from typing import Dict, Any, Iterator, Optional, Callable
from dataclasses import dataclass
from enum import Enum

from src.orchestrator.workflow import AnalysisWorkflow
from src.orchestrator.states import WorkflowConfig
from src.utils.logger import get_logger

logger = get_logger(__name__)


class StageStatus(Enum):
    """阶段状态"""
    STARTED = "started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class StreamEvent:
    """流式事件"""
    stage: str
    status: StageStatus
    data: Any = None
    message: str = ""
    timestamp: float = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "stage": self.stage,
            "status": self.status.value,
            "data": self.data,
            "message": self.message,
            "timestamp": self.timestamp
        }


class StreamingWorkflow(AnalysisWorkflow):
    """
    流式输出工作流

    继承AnalysisWorkflow，增加流式输出支持

    Example:
        >>> workflow = StreamingWorkflow(llm_client)
        >>> for event in workflow.run_streaming("000001"):
        ...     print(f"[{event.stage}] {event.status.value}")
        ...     if event.data:
        ...         print(event.data)
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._callbacks = {}
        self._state = {}  # 保存内部状态供外部获取

    def on_event(self, stage: str, callback: Callable):
        """
        注册事件回调

        Args:
            stage: 阶段名称
            callback: 回调函数
        """
        if stage not in self._callbacks:
            self._callbacks[stage] = []
        self._callbacks[stage].append(callback)

    def _emit(
        self,
        stage: str,
        status: StageStatus,
        data: Any = None,
        message: str = ""
    ) -> StreamEvent:
        """发射事件"""
        event = StreamEvent(
            stage=stage,
            status=status,
            data=data,
            message=message
        )

        # 调用回调
        if stage in self._callbacks:
            for callback in self._callbacks[stage]:
                try:
                    callback(event)
                except Exception as e:
                    logger.warning(f"回调执行失败: {e}")

        return event

    def run_streaming(
        self,
        stock_code: str,
        stock_name: str = ""
    ) -> Iterator[StreamEvent]:
        """
        流式执行完整工作流

        Args:
            stock_code: 股票代码
            stock_name: 股票名称

        Yields:
            StreamEvent: 流式事件
        """
        from src.orchestrator.states import create_initial_state

        logger.info(f"开始流式分析: {stock_code}")

        # 发射开始事件
        yield self._emit(
            stage="workflow",
            status=StageStatus.STARTED,
            message=f"开始分析 {stock_code}"
        )

        # 初始化状态
        state = create_initial_state(stock_code, stock_name)

        # 先清空上一轮的状态：失败时若不清空，
        # 上层读到的会是上一次成功分析的完整报告（跨股票串号）。
        self._state = {}

        try:
            # ===== Step 1: 分析师团队 =====
            yield self._emit(
                stage="analysts",
                status=StageStatus.STARTED,
                message="分析师团队开始分析"
            )

            analyst_results = self._run_analysts(state)

            # 过滤掉None值
            analyst_results = {k: v for k, v in analyst_results.items() if v is not None}
            state.update(analyst_results)

            # 发送每个分析师的结果
            for analyst_type, report in analyst_results.items():
                yield self._emit(
                    stage=f"analyst_{analyst_type}",
                    status=StageStatus.COMPLETED,
                    data=report,
                    message=f"{analyst_type} 分析完成"
                )

            yield self._emit(
                stage="analysts",
                status=StageStatus.COMPLETED,
                data=analyst_results,
                message="分析师团队分析完成"
            )

            # ===== Step 2: 研究员辩论 =====
            yield self._emit(
                stage="debate",
                status=StageStatus.STARTED,
                message="研究员辩论开始"
            )

            # 分步执行辩论，发送中间结果
            for event in self._run_debate_streaming(state):
                yield event

            debate_result = state.get("debate_state") or {}
            state["investment_plan"] = debate_result.get("investment_plan", "")

            yield self._emit(
                stage="debate",
                status=StageStatus.COMPLETED,
                data={
                    "decision": debate_result.get("decision"),
                    "rounds": debate_result.get("round_count", 0)
                },
                message="研究员辩论完成"
            )

            # ===== Step 3: 交易员决策 =====
            yield self._emit(
                stage="trader",
                status=StageStatus.STARTED,
                message="交易员制定计划"
            )

            trade_result = self.trader.execute(state)
            state["trade_decision"] = trade_result.content

            yield self._emit(
                stage="trader",
                status=StageStatus.COMPLETED,
                data={
                    "decision": trade_result.metadata.get("decision"),
                    "content": trade_result.content[:500]  # 截断
                },
                message="交易员决策完成"
            )

            # ===== Step 4: 风险评估 =====
            yield self._emit(
                stage="risk",
                status=StageStatus.STARTED,
                message="风险团队评估开始"
            )

            # 分步执行风险辩论
            for event in self._run_risk_streaming(state):
                yield event

            risk_result = state.get("risk_state", {})

            yield self._emit(
                stage="risk",
                status=StageStatus.COMPLETED,
                data={
                    "rating": risk_result.get("rating"),
                    "rounds": risk_result.get("round_count", 0)
                },
                message="风险团队评估完成"
            )

            # ===== Step 5: 最终决策 =====
            yield self._emit(
                stage="final",
                status=StageStatus.STARTED,
                message="投资组合经理决策中"
            )

            final_result = self.portfolio_manager.execute(state)
            state["final_decision"] = final_result.content
            state["final_rating"] = final_result.metadata.get("rating", "持有")
            state["final_action"] = final_result.metadata.get("decision", "hold")
            state["confidence"] = final_result.confidence

            yield self._emit(
                stage="final",
                status=StageStatus.COMPLETED,
                data={
                    "rating": state["final_rating"],
                    "action": state["final_action"],
                    "confidence": state["confidence"],
                    "decision": final_result.content[:500]
                },
                message="最终决策完成"
            )

            # 完成事件
            yield self._emit(
                stage="workflow",
                status=StageStatus.COMPLETED,
                data={
                    "stock_code": stock_code,
                    "final_rating": state.get("final_rating"),
                    "confidence": state.get("confidence")
                },
                message="分析完成"
            )

        except Exception as e:
            logger.error(f"流式分析失败: {e}")
            # 把错误写入状态，供上层（工具层）判断本次分析是否真的成功。
            # 否则上层只能拿到一份空报告，误判为"分析完成"。
            state["error"] = f"{type(e).__name__}: {e}"

            yield self._emit(
                stage="workflow",
                status=StageStatus.FAILED,
                message=f"分析失败: {str(e)}"
            )

        logger.info(f"流式分析完成: {stock_code}")

        # 成功与失败路径都要落状态：失败时 state 里带 error，
        # 上层据此判断成败。若只在成功路径写，失败会残留上一次的旧报告。
        self._state = dict(state)
        return dict(state)

    def _run_debate_streaming(self, state: Dict) -> Iterator[StreamEvent]:
        """流式执行研究员辩论"""
        from src.agents.researchers.debate_coordinator import DebateCoordinator
        from src.orchestrator.states import create_initial_debate_state

        max_rounds = self.config.max_debate_rounds

        # 初始化辩论状态（必须在研究员调用之前）
        if not state.get("debate_state"):
            state["debate_state"] = create_initial_debate_state()

        for round_num in range(1, max_rounds + 1):
            # Bull发言
            yield self._emit(
                stage="debate",
                status=StageStatus.IN_PROGRESS,
                message=f"第 {round_num} 轮: 看涨研究员发言中..."
            )

            bull_result = self.bull_researcher.execute(state)
            yield self._emit(
                stage="debate_bull",
                status=StageStatus.COMPLETED,
                data={"content": bull_result.content[:300]},
                message="看涨观点完成"
            )

            # 更新状态
            state["debate_state"]["current_response"] = bull_result.content
            state["debate_state"]["round_count"] = round_num

            # Bear发言
            yield self._emit(
                stage="debate",
                status=StageStatus.IN_PROGRESS,
                message=f"第 {round_num} 轮: 看跌研究员发言中..."
            )

            bear_result = self.bear_researcher.execute(state)
            yield self._emit(
                stage="debate_bear",
                status=StageStatus.COMPLETED,
                data={"content": bear_result.content[:300]},
                message="看跌观点完成"
            )

            state["debate_state"]["current_response"] = bear_result.content

        # Manager评判
        yield self._emit(
            stage="debate",
            status=StageStatus.IN_PROGRESS,
            message="研究经理评判中..."
        )

        manager_result = self.research_manager.execute(state)
        state["debate_state"]["judge_decision"] = manager_result.content
        state["debate_state"]["investment_plan"] = manager_result.content

    def _run_risk_streaming(self, state: Dict) -> Iterator[StreamEvent]:
        """流式执行风险辩论"""
        from src.orchestrator.states import create_initial_risk_state

        max_rounds = self.config.max_risk_rounds

        # 初始化风险辩论状态（必须在风险分析师调用之前）
        if not state.get("risk_debate_state"):
            state["risk_debate_state"] = create_initial_risk_state()

        for round_num in range(1, max_rounds + 1):
            # 激进
            yield self._emit(
                stage="risk",
                status=StageStatus.IN_PROGRESS,
                message=f"第 {round_num} 轮: 激进观点..."
            )
            aggressive_result = self.aggressive_analyst.execute(state)
            yield self._emit(
                stage="risk_aggressive",
                status=StageStatus.COMPLETED,
                data={"content": aggressive_result.content[:200]}
            )

            # 保守
            yield self._emit(
                stage="risk",
                status=StageStatus.IN_PROGRESS,
                message=f"第 {round_num} 轮: 保守观点..."
            )
            conservative_result = self.conservative_analyst.execute(state)
            yield self._emit(
                stage="risk_conservative",
                status=StageStatus.COMPLETED,
                data={"content": conservative_result.content[:200]}
            )

            # 中性
            yield self._emit(
                stage="risk",
                status=StageStatus.IN_PROGRESS,
                message=f"第 {round_num} 轮: 中性观点..."
            )
            neutral_result = self.neutral_analyst.execute(state)
            yield self._emit(
                stage="risk_neutral",
                status=StageStatus.COMPLETED,
                data={"content": neutral_result.content[:200]}
            )

        # 风险经理
        yield self._emit(
            stage="risk",
            status=StageStatus.IN_PROGRESS,
            message="风险经理评判中..."
        )

        manager_result = self.risk_manager.execute(state)

        from src.orchestrator.states import create_initial_risk_state
        state["risk_state"] = create_initial_risk_state()
        state["risk_state"]["judge_decision"] = manager_result.content
        state["risk_state"]["rating"] = manager_result.metadata.get("rating", "持有")


class ProgressTracker:
    """
    进度追踪器

    用于追踪工作流执行进度
    """

    STAGES = [
        ("analysts", "分析师团队", 4),
        ("debate", "研究员辩论", 2),
        ("trader", "交易员决策", 1),
        ("risk", "风险评估", 3),
        ("final", "最终决策", 1)
    ]

    def __init__(self):
        self.current_stage = 0
        self.stage_progress = 0
        self.total_stages = len(self.STAGES)
        self.start_time = None
        self.events = []

    def start(self):
        """开始追踪"""
        self.start_time = time.time()
        self.events.append({
            "type": "start",
            "timestamp": self.start_time
        })

    def update(self, event: StreamEvent):
        """更新进度"""
        self.events.append(event.to_dict())

        # 更新当前阶段
        for i, (stage_name, _, _) in enumerate(self.STAGES):
            if stage_name in event.stage:
                self.current_stage = i
                if event.status == StageStatus.COMPLETED:
                    self.stage_progress = 100
                elif event.status == StageStatus.IN_PROGRESS:
                    self.stage_progress = 50
                break

    def get_progress(self) -> Dict:
        """获取进度信息"""
        elapsed = time.time() - self.start_time if self.start_time else 0

        # 计算总体进度
        total_weight = sum(w for _, _, w in self.STAGES)
        completed_weight = sum(
            self.STAGES[i][2] for i in range(self.current_stage)
        )
        current_stage_weight = self.STAGES[self.current_stage][2] if self.current_stage < len(self.STAGES) else 0
        current_progress = completed_weight + (current_stage_weight * self.stage_progress / 100)
        overall_progress = current_progress / total_weight * 100

        return {
            "overall_progress": overall_progress,
            "current_stage": self.STAGES[self.current_stage][1] if self.current_stage < len(self.STAGES) else "完成",
            "stage_progress": self.stage_progress,
            "elapsed_time": elapsed,
            "events_count": len(self.events)
        }

    def get_summary(self) -> Dict:
        """获取摘要"""
        return {
            "total_time": time.time() - self.start_time if self.start_time else 0,
            "total_events": len(self.events),
            "stages_completed": self.current_stage + 1 if self.stage_progress == 100 else self.current_stage
        }


def print_progress(event: StreamEvent):
    """打印进度（用于命令行）"""
    status_icons = {
        StageStatus.STARTED: ">",
        StageStatus.IN_PROGRESS: "*",
        StageStatus.COMPLETED: "[OK]",
        StageStatus.FAILED: "[X]"
    }

    icon = status_icons.get(event.status, "-")
    print(f"[{icon}] {event.stage}: {event.message}")