# ===============================
# orderflow_analyzer.py
# 大单流 / 主力行为分析模块（核心Alpha🔥）
# ===============================

import time
# 👉 用于时间窗口控制

from collections import deque
# 👉 高效队列（用于滑动窗口）

from config import LARGE_ORDER_THRESHOLD, ACCUMULATION_WINDOW, PUMP_THRESHOLD
# 👉 导入配置（大单阈值 / 吸筹窗口 / 拉升阈值）

from utils.logger import get_logger
# 👉 日志模块

from utils.helpers import calc_return

# 👉 计算涨跌幅


# ===============================
# 🔧 初始化日志
# ===============================

log = get_logger("orderflow")


# 👉 logs/orderflow.log


# ===============================
# 📊 主力行为分析类
# ===============================

class OrderFlowAnalyzer:
    """
    主力行为分析

    功能：
    - 大单检测
    - 吸筹识别
    - 出货识别
    - 拉升/砸盘检测
    """

    def __init__(self):

        # -------------------------------
        # 滑动窗口数据（核心🔥）
        # -------------------------------
        self.trades = deque()
        # 👉 存储最近成交（时间窗口）

        self.large_orders = deque()
        # 👉 存储大单记录

        self.price_history = deque()
        # 👉 价格序列（用于判断拉升）

        self.last_signal = None
        # 👉 上一次信号（防止重复）

    # ===============================
    # 📥 更新成交数据（由WS调用🔥）
    # ===============================
    def update_trade(self, price, volume):
        """
        输入一笔成交

        参数：
            price: 成交价
            volume: 成交量
        """

        now = time.time()
        # 👉 当前时间（秒）

        trade_value = price * volume
        # 👉 成交金额（USDT）

        # -------------------------------
        # 存储成交
        # -------------------------------
        self.trades.append((now, price, volume, trade_value))
        # 👉 加入队列

        self.price_history.append((now, price))
        # 👉 存储价格

        # -------------------------------
        # 检测大单
        # -------------------------------
        if trade_value >= LARGE_ORDER_THRESHOLD:
            self.large_orders.append((now, trade_value))
            log.debug(f"检测到大单: {trade_value:.2f}")

        # -------------------------------
        # 清理过期数据（滑动窗口🔥）
        # -------------------------------
        self._clean_old_data(now)

    # ===============================
    # 🧹 清理旧数据
    # ===============================
    def _clean_old_data(self, now):
        """
        清理超过时间窗口的数据
        """

        # 👉 清理普通成交
        while self.trades and now - self.trades[0][0] > ACCUMULATION_WINDOW:
            self.trades.popleft()

        # 👉 清理大单
        while self.large_orders and now - self.large_orders[0][0] > ACCUMULATION_WINDOW:
            self.large_orders.popleft()

        # 👉 清理价格
        while self.price_history and now - self.price_history[0][0] > ACCUMULATION_WINDOW:
            self.price_history.popleft()

    # ===============================
    # 🔍 主力吸筹检测
    # ===============================
    def detect_accumulation(self):
        """
        判断是否主力吸筹

        返回：
            bool
        """

        if len(self.large_orders) < 3:
            return False
            # 👉 大单太少，不算吸筹

        total_large = sum(v for _, v in self.large_orders)
        # 👉 大单总金额

        total_all = sum(t[3] for t in self.trades)
        # 👉 所有成交金额

        if total_all == 0:
            return False

        ratio = total_large / total_all
        # 👉 大单占比

        return ratio > 0.4
        # 👉 超过40%认为主力在吸筹

    # ===============================
    # 🔍 主力出货检测
    # ===============================
    def detect_distribution(self):
        """
        判断是否主力出货

        返回：
            bool
        """

        if len(self.trades) < 5:
            return False

            # 👉 价格变化
        start_price = self.price_history[0][1]
        end_price = self.price_history[-1][1]

        change = calc_return(end_price, start_price)
        # 👉 涨跌幅

        # 👉 如果价格上涨但伴随大单减少 → 出货
        if change > 0 and len(self.large_orders) < 2:
            return True

        return False

        # ===============================

    # 🚀 拉升 / 砸盘检测
    # ===============================
    def detect_pump_dump(self):
        """
        检测快速拉升或砸盘

        返回：
            "PUMP" / "DUMP" / None
        """

        if len(self.price_history) < 2:
            return None

        start_price = self.price_history[0][1]
        end_price = self.price_history[-1][1]

        change = calc_return(end_price, start_price)
        # 👉 计算涨跌幅

        if change >= PUMP_THRESHOLD:
            return "PUMP"
            # 👉 快速拉升

        elif change <= -PUMP_THRESHOLD:
            return "DUMP"
            # 👉 快速砸盘

        return None

        # ===============================

    # 🧠 综合信号输出（给strategy🔥）
    # ===============================
    def get_signal(self):
        """
        输出主力行为信号

        返回：
            str 信号
        """

        # -------------------------------
        # 优先级：拉升 > 吸筹 > 出货
        # -------------------------------

        pump_dump = self.detect_pump_dump()
        if pump_dump:
            signal = pump_dump

        elif self.detect_accumulation():
            signal = "ACCUMULATION"

        elif self.detect_distribution():
            signal = "DISTRIBUTION"

        else:
            signal = None

            # -------------------------------
        # 防止重复信号（降噪🔥）
        # -------------------------------
        if signal == self.last_signal:
            return None

        self.last_signal = signal
        return signal