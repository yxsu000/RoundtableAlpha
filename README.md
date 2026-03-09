# A股持仓复盘分析与大盘建议系统

基于LLM大模型的智能A股投资分析系统。

## 功能特性

- **持仓复盘分析**：多维度分析持仓收益归因
- **大盘趋势建议**：技术面、资金面、情绪面综合研判
- **个股深度分析**：基本面+技术面+资金面综合评估
- **AI智能解读**：LLM驱动的专业分析报告

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 配置

复制配置文件模板并填入你的API密钥：

```bash
cp config/config.yaml.example config/config.yaml
```

### 使用示例

```python
from src import PositionAnalyzer, MarketAnalyzer

# 持仓分析
analyzer = PositionAnalyzer()
report = analyzer.analyze(positions, trades, period)

# 大盘分析
market = MarketAnalyzer()
daily_report = market.daily_analysis()
```

## 项目结构

```
stock_analysis/
├── config/          # 配置文件
├── src/
│   ├── data/       # 数据采集模块
│   ├── analysis/   # 分析引擎模块
│   ├── llm/        # LLM接口模块
│   ├── report/     # 报告生成模块
│   └── utils/      # 工具模块
├── tests/          # 测试模块
├── examples/       # 示例代码
└── docs/           # 文档
```

## 文档

- [安装指南](docs/installation.md)
- [快速开始](docs/quickstart.md)
- [API参考](docs/api_reference.md)

## 免责声明

本系统仅供学习和研究使用，不构成任何投资建议。股市有风险，投资需谨慎。