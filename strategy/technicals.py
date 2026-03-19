# ===============================
# technicals.py
# 技术指标模块（策略核心🔥）
# ===============================

from config import ATR_PERIOD, MA_SHORT, MA_MID, MA_LONG, USE_VWAP
# 👉 导入配置参数（统一控制）

from utils.logger import get_logger
# 👉 日志模块

from utils.helpers import calc_return

# 👉 涨跌幅计算


# ===============================
# 🔧 初始化日志
# ===============================

log = get_logger("technicals")


# 👉 logs/technicals.log


# ===============================
# 📊 技术指标类
# ===============================

class Technicals:
    """
    技术指标引擎

    输入：
        K线数据

    输出：
        ATR / 均线 / VWAP / 趋势等
    """

    # ===============================
    # 📈 计算ATR（波动率🔥）
    # ===============================
    def calculate_atr(self, klines):
        """
        计算ATR

        参数：
            klines: K线数据

        返回：
            float ATR值
        """

        if len(klines) < ATR_PERIOD + 1:
            return 0
            # 👉 数据不足

        trs = []
        # 👉 存储真实波幅（TR）

        for i in range(1, ATR_PERIOD + 1):
            high = klines[-i]["high"]
            # 👉 当前最高价

            low = klines[-i]["low"]
            # 👉 当前最低价

            prev_close = klines[-i - 1]["close"]
            # 👉 前一根收盘价

            tr = max(
                high - low,
                abs(high - prev_close),
                abs(low - prev_close)
            )
            # 👉 三者取最大 = TR

            trs.append(tr)
            # 👉 存入列表

        atr = sum(trs) / len(trs)
        # 👉 平均 = ATR

        return atr

        # ===============================

    # 📊 均线计算
    # ===============================
    def calculate_ma(self, klines, period):
        """
        计算均线

        参数：
            period: 周期

        返回：
            float
        """

        if len(klines) < period:
            return 0

        closes = [k["close"] for k in klines[-period:]]
        # 👉 取最近period个收盘价

        return sum(closes) / len(closes)
        # 👉 均值

    # ===============================
    # 📈 VWAP（主力成本🔥）
    # ===============================
    def calculate_vwap(self, klines):
        """
        计算VWAP

        返回：
            float
        """

        if not USE_VWAP:
            return None
            # 👉 未启用直接返回

        total_volume = 0
        total_value = 0

        for k in klines:
            price = (k["high"] + k["low"] + k["close"]) / 3
            # 👉 典型价格

            volume = k["volume"]

            total_volume += volume
            total_value += price * volume

        if total_volume == 0:
            return 0

        return total_value / total_volume
        # 👉 VWAP

    # ===============================
    # 🚀 趋势判断（核心🔥）
    # ===============================
    def analyze_trend(self, klines):
        """
        判断趋势方向

        返回：
            "UP" / "DOWN" / "SIDEWAYS"
        """

        ma_short = self.calculate_ma(klines, MA_SHORT)
        ma_mid = self.calculate_ma(klines, MA_MID)
        ma_long = self.calculate_ma(klines, MA_LONG)

        # 👉 多头排列
        if ma_short > ma_mid > ma_long:
            return "UP"

            # 👉 空头排列
        elif ma_short < ma_mid < ma_long:
            return "DOWN"

        return "SIDEWAYS"
        # 👉 震荡

    # ===============================
    # 📊 突破判断
    # ===============================
    def detect_breakout(self, klines):
        """
        判断是否突破

        返回：
            "UP" / "DOWN" / None
        """

        if len(klines) < 20:
            return None

        highs = [k["high"] for k in klines[-20:]]
        lows = [k["low"] for k in klines[-20:]]

        current_price = klines[-1]["close"]

        if current_price > max(highs[:-1]):
            return "UP"
            # 👉 向上突破

        if current_price < min(lows[:-1]):
            return "DOWN"
            # 👉 向下突破

        return None

        # ===============================

    # 🧠 综合指标输出（给decision🔥）
    # ===============================
    def analyze(self, klines):
        """
        输出所有技术指标

        返回：
            dict
        """

        atr = self.calculate_atr(klines)
        # 👉 波动

        ma_short = self.calculate_ma(klines, MA_SHORT)
        ma_mid = self.calculate_ma(klines, MA_MID)
        ma_long = self.calculate_ma(klines, MA_LONG)

        vwap = self.calculate_vwap(klines)
        # 👉 主力成本

        trend = self.analyze_trend(klines)
        # 👉 趋势方向

        breakout = self.detect_breakout(klines)
        # 👉 是否突破

        current_price = klines[-1]["close"]
        # 👉 当前价

        # -------------------------------
        # 价格相对VWAP
        # -------------------------------
        vwap_bias = None
        if vwap:
            vwap_bias = calc_return(current_price, vwap)
            # 👉 高于VWAP = 偏多

        result = {
            "atr": atr,
            "ma_short": ma_short,
            "ma_mid": ma_mid,
            "ma_long": ma_long,
            "vwap": vwap,
            "trend": trend,
            "breakout": breakout,
            "price": current_price,
            "vwap_bias": vwap_bias
        }

        return result
    