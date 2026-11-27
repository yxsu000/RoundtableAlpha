"""运行管理契约测试（Task 4）

覆盖四件事：
1. 后台执行结束后落盘，事件带单调 seq
2. 同一时刻只允许一个 run
3. 失败释放槽位且错误可见
4. 订阅先回放再增量，刷新页面不丢不重
"""

import threading
import time

import pytest

from src.web.runs import Run, RunBusyError, RunManager, RunStore


def test_submit_runs_work_and_persists(tmp_path):
    root = tmp_path / "runs"
    manager = RunManager(RunStore(root))
    run = manager.submit({"text": "分析 000001"}, lambda sink: (
        sink({"stage": "intent", "status": "completed", "data": None, "message": "", "timestamp": 1.0}),
        {"text": "报告"})[1])
    assert manager.join(run.id, 5)
    assert run.status == "completed" and run.result == {"text": "报告"} and run.events[0]["seq"] == 0
    assert RunStore(root).load(run.id).result == {"text": "报告"}


def test_second_submit_while_running_is_rejected():
    gate, manager = threading.Event(), RunManager()
    first = manager.submit({}, lambda sink: (gate.wait(5), {"ok": 1})[1])
    with pytest.raises(RunBusyError):
        manager.submit({}, lambda sink: {})
    gate.set(); manager.join(first.id, 5)


def test_failure_marks_run_failed_and_releases_slot():
    def boom(sink): raise RuntimeError("boom")
    manager = RunManager()
    run = manager.submit({}, boom)
    assert manager.join(run.id, 5)
    assert run.status == "failed" and "boom" in run.error
    assert manager.submit({}, lambda sink: {"ok": 1}).status in ("queued", "running")


def test_subscribe_replays_then_streams_without_gaps():
    gate, manager = threading.Event(), RunManager()
    def work(sink):
        for stage in ("intent", "tool:x"):
            sink({"stage": stage, "status": "completed", "data": None, "message": "", "timestamp": 1.0})
        gate.wait(5)
        sink({"stage": "reply", "status": "completed", "data": None, "message": "", "timestamp": 2.0})
        return {"text": "ok"}
    run = manager.submit({}, work)
    deadline = time.time() + 5
    while len(run.events) < 2 and time.time() < deadline:
        time.sleep(0.01)
    stream = manager.subscribe(run.id)
    kind, snapshot = next(stream)
    assert kind == "snapshot" and snapshot["status"] == "running" and len(snapshot["events"]) == 2
    gate.set()
    assert next(stream) == ("event", run.events[2])
    assert next(stream) == ("done", {"status": "completed"})


def test_store_rejects_bad_ids_and_lists_newest_first(tmp_path):
    store = RunStore(tmp_path / "runs")
    assert store.load("../../etc/passwd") is None
    old = Run(id="20260101-000000-abcabc", kind="chat", status="completed", request={"text": "旧"},
              events=[], result=None, error=None, created_at=1.0, finished_at=1.0)
    new = Run(**{**old.__dict__, "id": "20260102-000000-defdef", "request": {"text": "新"}, "created_at": 2.0, "finished_at": 2.0})
    store.save(old); store.save(new)
    assert [s["id"] for s in store.summaries()] == [new.id, old.id]
    with pytest.raises(ValueError):
        store.save(Run(**{**old.__dict__, "id": "../x"}))
