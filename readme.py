
"""scalper_quant_trading_system/
│
├── main_engine.py            🔥 主控引擎（系统入口）
├── config.py                ⚙️ 全局配置（API / 参数）
│
├── strategy/                🧠 策略层（决策核心）
│   ├── decision.py          # 总决策（整合所有模块）----------------已经升价最新思路
│   ├── trend_analysis.py    # 多周期趋势----------------已经升价最新思路
│   ├── micro_structure.py   # 盘口结构----------------已经升价最新思路
│   ├── sentiment.py         # 情绪模块----------------已经升价最新思路
│   ├── main_force.py        # 主力行为分析🔥----------------已经升价最新思路
│   ├── metals_link.py       # 黄金/铜/ETF联动    ------------------已经升价最新思路
│   ├── market_structure.py  # 全球银市场结构（COT等）----------------已经升价最新思路
│   ├── validate_trend_with_smart_money.py  # 多周期和主力行为验证----------------已经升价最新思路
    ├──  entry_trigger.py    # 1分钟入场信号----------------已经升价最新思路
│   └── technicals.py        # ATR / 均线 / 突破 / 量能
│
├── risk/                    🛡 风控层
│   ├── trade_manager.py     # 仓位管理 / 开平仓控制🔥----------------已经升价最新思路
│   ├── risk_rules.py        # 风控规则（ATR过滤等）
│
├── execution/               ✋ 执行层
│   ├── order_executor.py    # 下单（Maker + Taker）----------------已经升价最新思路
│   ├── slippage_control.py  # 滑点控制🔥
│   ├── execution_report.py  # 成交回报
│
├── market/                  📊 市场数据层
│   ├── ws_stream.py         # WebSocket盘口🔥----------------已经升价最新思路
│   ├── orderflow_analyzer.py# 大单检测🔥
│   ├── kline_fetcher.py     # K线数据（REST）
│   ├── macro_fetcher.py     # 宏观数据（DXY / TNX）🔥------------------------已经更新了最新思路  包含四个
│
├── data/                    💾 数据管理（后面补）
│   ├── database.py          # 数据库存储
│   ├── cache.py             # 缓存（降低API压力）
│
├── interface/               🖥 交互层（后期）
│   ├── dashboard.py         # 信息面板
│   ├── notifier.py          # 通知（语音 / 消息）🔥
│
├── utils/                   🔧 工具
│   ├── logger.py            # 日志系统🔥
│   ├── helpers.py           # 通用函数
│
└── logs/                    📁 日志文件
"""