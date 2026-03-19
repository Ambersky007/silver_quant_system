# ===============================
# trade_executor.py
# 交易执行模块（最终执行🔥）
# ===============================

import time
# 👉 用于延迟 / 时间控制

from config import USE_REAL_TRADING
# 👉 是否启用真实交易

from utils.logger import get_logger

# 👉 日志模块


# ===============================
# 🔧 初始化日志
# ===============================

log = get_logger("executor")


# 👉 logs/executor.log


# ===============================
# 🚀 执行类
# ===============================

class TradeExecutor:
    """
    执行交易

    功能：
    - 下单
    - 平仓
    - 模拟交易
    """

    def __init__(self):

        self.position = None
        # 👉 当前持仓（None / LONG / SHORT）

        self.entry_price = None
        # 👉 开仓价格

        self.stop_loss = None
        # 👉 止损价

        self.take_profit = None
        # 👉 止盈价

    # ===============================
    # 📊 执行交易
    # ===============================
    def execute(self, decision_data, position_size):
        """
        执行决策

        参数：
            decision_data: 决策结果
            position_size: 仓位
        """

        decision = decision_data["decision"]
        price = decision_data["price"]

        # -------------------------------
        # HOLD 不做任何事
        # -------------------------------
        if decision == "HOLD":
            return

            # -------------------------------
        # 开多
        # -------------------------------
        if decision == "BUY":
            self.open_position("LONG", price, decision_data, position_size)

        # -------------------------------
        # 开空
        # -------------------------------
        elif decision == "SELL":
            self.open_position("SHORT", price, decision_data, position_size)

    # ===============================
    # 🟢 开仓
    # ===============================
    def open_position(self, direction, price, decision_data, size):
        """
        开仓

        参数：
            direction: LONG / SHORT
        """

        # 👉 已有仓位，不重复开仓
        if self.position is not None:
            return

        self.position = direction
        self.entry_price = price
        self.stop_loss = decision_data["stop_loss"]
        self.take_profit = decision_data["take_profit"]

        log.info(f"开仓: {direction} @ {price}, size={size}")

        # -------------------------------
        # 模拟交易
        # -------------------------------
        if not USE_REAL_TRADING:
            log.info("模拟交易执行")

            # -------------------------------
        # 真实交易（后续扩展）
        # -------------------------------
        else:
            self._send_order(direction, size)

    # ===============================
    # 🔴 平仓检查
    # ===============================
    def check_exit(self, current_price):
        """
        检查是否止损/止盈

        返回：
            pnl
        """

        if self.position is None:
            return 0

        pnl = 0

        # -------------------------------
        # 多单
        # -------------------------------
        if self.position == "LONG":

            # 👉 止损
            if current_price <= self.stop_loss:
                pnl = current_price - self.entry_price
                self.close_position(current_price, "STOP LOSS")

            # 👉 止盈
            elif current_price >= self.take_profit:
                pnl = current_price - self.entry_price
                self.close_position(current_price, "TAKE PROFIT")

        # -------------------------------
        # 空单
        # -------------------------------
        elif self.position == "SHORT":

            if current_price >= self.stop_loss:
                pnl = self.entry_price - current_price
                self.close_position(current_price, "STOP LOSS")

            elif current_price <= self.take_profit:
                pnl = self.entry_price - current_price
                self.close_position(current_price, "TAKE PROFIT")

        return pnl

        # ===============================

    # ❌ 平仓
    # ===============================
    def close_position(self, price, reason):
        """
        平仓
        """

        log.info(f"平仓: {self.position} @ {price} | 原因: {reason}")

        # 👉 清空持仓
        self.position = None
        self.entry_price = None
        self.stop_loss = None
        self.take_profit = None

        # ===============================

    # 🌐 真实下单（预留）
    # ===============================
    def _send_order(self, direction, size):
        """
        调用币安API（后续接入）
        """

        log.info(f"发送真实订单: {direction}, size={size}")

        # TODO: 接入 Binance API
        pass