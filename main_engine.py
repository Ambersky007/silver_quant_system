# ===============================
# main_engine.py（主控引擎🔥）
# 功能：
# - 数据采集（K线 / 宏观 / 微观盘口）
# - 决策引擎（多周期趋势+主力+宏观联动）
# - 风控过滤（动态止损+仓位控制）
# - 仓位管理（最大仓位占比+持仓数量限制）
# - 下单执行（模拟/真实，支持挂单/吃单）
# - Dashboard 渲染（实时展示分析结果）
# - Notifier 语音播报（交易信号提醒）
# 核心设计：
# 1. 模块化架构，各功能解耦，便于维护和扩展
# 2. 多周期K线分析，提升信号可靠性
# 3. 严格的风控机制，保障资金安全
# ===============================

import time
import threading
# 替换原有导入：使用KLINE_INTERVALS（多周期）替代INTERVAL
# 补充REQUEST_TIMEOUT默认值（config中未定义）
from config import (
    SYMBOL,
    KLINE_INTERVALS,  # 多周期K线配置 ["1m", "5m", "15m", "30m", "1h"]
    MAIN_LOOP_INTERVAL  # 主循环间隔（秒），控制系统运行节奏
)
from strategy.decision import DecisionEngine
from strategy.trend_analysis import TrendAnalyzer
from strategy.micro_structure import MicroStructureAnalyzer
from strategy.main_force import MainForceAnalyzer
from strategy.metals_link import MetalsLink
from market.kline_fetcher import KlineFetcher
from market.macro_fetcher import MacroFetcher
from risk.trade_manager import TradeManager
from execution.order_executor import OrderExecutor
from interface.notifier import Notifier
from interface.dashboard import Dashboard
from utils.logger import get_logger

# 获取主控引擎专属日志器
log = get_logger("main_engine")


class MainEngine:
    """
    主控引擎类：整合所有模块，实现量化交易的完整流程
    核心流程：数据采集 → 多维度分析 → 决策生成 → 风控过滤 → 下单执行 → 结果反馈
    """

    def __init__(self):
        """初始化所有模块，建立系统运行的基础环境"""
        log.info("初始化主控引擎...")

        # -------------------------------
        # 🧾 策略分析模块（核心Alpha来源）
        # -------------------------------
        self.trend_analyzer = TrendAnalyzer()          # 多周期趋势分析（MA/RSI/ATR）
        self.micro_analyzer = MicroStructureAnalyzer() # 盘口微观结构分析（买卖盘/成交明细）
        self.mainforce_analyzer = MainForceAnalyzer()  # 主力资金行为识别（大单成交/吸筹出货）
        self.metals_link = MetalsLink()                # 宏观联动分析（美元/日元/黄金关联）
        self.decision_engine = DecisionEngine()        # 最终交易决策生成

        # -------------------------------
        # 📊 市场数据模块（数据源）
        # -------------------------------
        # 多周期配置中取第一个作为主分析周期（1m），兼容原有单周期逻辑
        self.main_kline_interval = KLINE_INTERVALS[0]
        log.info(f"主K线分析周期：{self.main_kline_interval}")
        # 初始化K线获取器（交易标的+主分析周期）
        self.kline_fetcher = KlineFetcher(SYMBOL, self.main_kline_interval)
        self.macro_fetcher = MacroFetcher()  # 宏观数据获取器（代理资产+备用API）

        # -------------------------------
        # 🛡 风控与仓位管理（安全底线）
        # -------------------------------
        self.trade_manager = TradeManager()  # 风控过滤+仓位管理

        # -------------------------------
        # ✋ 交易执行模块（下单操作）
        # -------------------------------
        self.order_executor = OrderExecutor()  # 模拟/真实下单执行

        # -------------------------------
        # 🖥 交互层（用户反馈）
        # -------------------------------
        self.notifier = Notifier(enable_voice=True)  # 语音通知模块
        self.dashboard = Dashboard(refresh_interval=2)  # 实时仪表盘
        kline_data = self.kline_fetcher.get_klines(self.main_kline_interval)
        # -------------------------------
        # 数据缓存（存储最新分析数据，供仪表盘展示）
        # -------------------------------
        trend = self.trend_analyzer.analyze({
            "close": [k["close"] for k in kline_data]
        })

    # ===============================
    # 🔄 系统主循环
    # ===============================
    def run(self):
        """
        主循环：持续运行，实现量化交易的自动化流程
        循环步骤：
        1. 获取最新K线数据（主分析周期）
        2. 多维度分析（趋势+盘口+主力+宏观）
        3. 生成交易决策
        4. 风控过滤+仓位管理
        5. 执行下单（如有有效信号）
        6. 通知用户+更新仪表盘
        7. 等待下一个循环周期
        """
        log.info("启动主控循环...")
        log.info(f"主循环间隔：{MAIN_LOOP_INTERVAL}秒 | 多周期配置：{KLINE_INTERVALS}")

        # -------------------------------
        # 开启 Dashboard 单独线程（不阻塞主循环）
        # -------------------------------
        dashboard_thread = threading.Thread(target=self.dashboard.start)
        dashboard_thread.daemon = True  # 守护线程：主程序退出时自动结束
        dashboard_thread.start()

        # 无限循环：持续运行量化交易系统
        while True:
            try:
                # -------------------------------
                # 1️⃣ 获取最新K线数据（主分析周期）
                # -------------------------------
                kline = self.kline_fetcher.fetch_latest()
                self.latest_data['tech'] = kline
                log.debug(f"获取最新K线数据 | 价格：{kline.get('price', 0)}")

                # -------------------------------
                # 2️⃣ 趋势分析（多周期共振判断）
                # -------------------------------
                trend = self.trend_analyzer.analyze(kline)
                self.latest_data['trend'] = trend
                log.debug(f"趋势分析结果 | 方向：{trend.get('direction', 'UNKNOWN')}")

                # -------------------------------
                # 3️⃣ 盘口微观结构分析（买卖力量对比）
                # -------------------------------
                micro = self.micro_analyzer.analyze()
                self.latest_data['micro'] = micro

                # -------------------------------
                # 4️⃣ 主力资金行为识别（大单成交分析）
                # -------------------------------
                orderflow = self.mainforce_analyzer.analyze()
                self.latest_data['orderflow'] = orderflow

                # -------------------------------
                # 5️⃣ 宏观联动分析（美元/日元等代理资产）
                # -------------------------------
                macro_bias = self.metals_link.get_macro_bias(kline['price'])
                self.latest_data['macro'] = macro_bias

                # -------------------------------
                # 6️⃣ 生成交易决策（综合多维度分析结果）
                # -------------------------------
                decision = self.decision_engine.make_decision(
                    tech=kline,
                    trend=trend,
                    orderflow=orderflow,
                    micro=micro,
                    macro_bias=macro_bias
                )
                self.latest_data['decision'] = decision
                log.info(f"交易决策 | 信号：{decision.get('signal', 'NO_SIGNAL')}")

                # -------------------------------
                # 7️⃣ 风控过滤 + 仓位管理（核心安全机制）
                # -------------------------------
                final_order = self.trade_manager.manage(decision)

                # -------------------------------
                # 8️⃣ 执行下单（仅当有有效多/空信号时）
                # -------------------------------
                if final_order and final_order['direction'] in ['LONG', 'SHORT']:
                    log.info(f"执行下单 | 方向：{final_order['direction']} | 金额：{final_order.get('amount', 0)}")
                    self.order_executor.execute(final_order)

                # -------------------------------
                # 9️⃣ 通知模块（语音播报交易信号）
                # -------------------------------
                self.notifier.send_trade_signal(decision)

                # -------------------------------
                # 10️⃣ 更新 Dashboard（实时展示分析结果）
                # -------------------------------
                self.dashboard.update('tech', kline)
                self.dashboard.update('trend', trend)
                self.dashboard.update('micro', micro)
                self.dashboard.update('orderflow', orderflow)
                self.dashboard.update('macro', macro_bias)
                self.dashboard.update('decision', decision)

                # -------------------------------
                # 🔄 循环等待（使用配置中的主循环间隔）
                # -------------------------------
                time.sleep(MAIN_LOOP_INTERVAL)

            except Exception as e:
                # 捕获所有异常，避免主循环崩溃
                log.warning(f"主循环异常: {e}", exc_info=True)  # 打印异常堆栈，便于调试
                time.sleep(MAIN_LOOP_INTERVAL)  # 异常时仍按配置间隔等待


# ===============================
# 🔥 脚本启动入口
# ===============================
if __name__ == "__main__":
    # 初始化并启动主控引擎
    try:
        engine = MainEngine()
        engine.run()
    except KeyboardInterrupt:
        # 捕获用户手动停止（Ctrl+C），优雅退出
        log.info("用户手动停止主控引擎")
    except Exception as e:
        log.error(f"引擎启动失败: {e}", exc_info=True)