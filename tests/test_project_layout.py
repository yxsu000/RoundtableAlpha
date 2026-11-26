"""项目布局守卫：已清理的模块不得复活。"""
import importlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# 每个删除任务把自己的路径追加到这里
DELETED_PATHS: list[str] = [
    "src/agent",
    "src/analysis/llm",
    "src/report",
    "src/analysis/market.py",
    "src/agents/types.py",
    "src/utils/helpers.py",
    "src/data/storage",
    "src/conversation/utils/formatter.py",
]


def test_package_imports():
    """门面导入链必须完好：任何 from src.xxx import 都会先执行它。"""
    importlib.import_module("src")


@pytest.mark.parametrize("rel", DELETED_PATHS)
def test_dead_paths_absent(rel):
    assert not (ROOT / rel).exists(), f"{rel} 应已删除，但文件仍在"


def test_no_stale_pyc_in_legacy_dirs():
    assert list(ROOT.glob("src/agent/**/*.pyc")) == []
    assert list(ROOT.glob("src/analysis/llm/**/*.pyc")) == []
