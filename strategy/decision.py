# ===============================
# strategy/decision.py（决策引擎🔥）
# 功能：整合趋势/情绪/主力/宏观分析，生成最终交易决策
# 适配main_engine.py的调用：类名DecisionEngine + 方法make_decision
# ===============================

import numpy as np
from utils.logger import get_logger
from config import MACRO_WEIGHT, MIN_VOLATILITY_THRESHOLD

# 获取决策引擎专属日志器
log = get_logger("decision_engine")


# ===============================
# 内部工具函数（趋势/情绪/主力计算）
# ===============================
def calc_trend(price_series):
    """单周期趋势计算：线性回归斜率判断方向"""
    if len(price_series) < 5:
        return 0
    slope = np.polyfit(range(len(price_series)), price_series, 1)[0]
    return 1 if slope > 0 else (-1 if slope < 0 else 0)


def calc_multi_trend(data):
    """多周期趋势批量计算"""
    return {tf: calc_trend(series) for tf, series in data.items()}


def calc_trend_module(data):
    """多周期趋势融合：核心方向+风险判定"""
    trends = calc_multi_trend(data)
    long_trend = trends["30d"] + trends["20d"]
    mid_trend = trends["10d"] + trends["5d"] + trends["1h"]
    short_trend = trends["30m"] + trends["15m"] + trends["5m"]

    if long_trend > 0:
        direction = "多"
    elif long_trend < 0:
        direction = "空"
    else:
        direction = "震荡"

    if direction == "震荡":
        return {"risk": "观望", "direction": direction, "score": 0, "details": trends, "short_trend": short_trend}

    dir_coeff = 1 if direction == "多" else -1
    if mid_trend * dir_coeff > 0 and short_trend * dir_coeff > 0:
        score = 0.1
        risk = "低风险"
    elif mid_trend * dir_coeff > 0:
        score = 0.05
        risk = "中风险"
    else:
        score = -0.08
        risk = "高风险"

    return {
        "direction": direction,
        "score": score,
        "risk": risk,
        "details": trends,
        "short_trend": short_trend
    }


def calc_emotion_score(vol_now, vol_series, vol_avg, atr_now, atr_prev, price, high_150, low_150):
    """市场情绪评分"""
    mean = np.mean(vol_series)
    std = np.std(vol_series)
    z = (vol_now - mean) / std if std != 0 else 0
    vol_score = 0.015 if z > 2 else (-0.01 if z < -1.5 else 0)

    liquidity = -0.01 if vol_avg != 0 and vol_now / vol_avg < 0.5 else 0
    volatility = 0.01 if atr_prev != 0 and atr_now / atr_prev > 1.5 else 0
    position = (price - low_150) / (high_150 - low_150) if high_150 != low_150 else 0
    heat = 0.01 if position < 0.2 else (-0.015 if position > 0.8 else 0)

    return vol_score + liquidity + volatility + heat


def calc_smart_money(price, price_series, vol_now, vol_series, vol_avg, high_n, low_n, price_change=None):
    """主力行为检测"""
    signals = []
    score = 0

    if price_change is None and len(price_series) >= 2:
        price_change = (price - price_series[-2]) / price_series[-2]
    elif price_change is None:
        price_change = 0

    vol_avg = vol_avg if vol_avg != 0 else 1

    if np.std(price_series) < 0.3 and np.polyfit(range(len(vol_series)), vol_series, 1)[0] > 0:
        score += 0.04
        signals.append("吸筹")

    if price > high_n * 0.98 and vol_now / vol_avg > 1.5:
        score -= 0.04
        signals.append("派发")

    ratio = vol_now / vol_avg
    if price_change > 0 and ratio > 1.3:
        score += 0.04
        signals.append("拉升")
    elif price_change < 0 and ratio > 1.3:
        score -= 0.04
        signals.append("杀跌")

    if price > high_n and vol_now / vol_avg < 1.2:
        score -= 0.02
        signals.append("诱多")
    elif price < low_n and vol_now / vol_avg < 1.2:
        score += 0.02
        signals.append("诱空")

    return score, signals


def validate(short_trend, smart_signals):
    """趋势×主力交叉验证"""
    conf = 0
    risk = 0
    sm = " ".join(smart_signals)

    if "拉升" in sm and short_trend > 0:
        conf += 2
    if "杀跌" in sm and short_trend < 0:
        conf += 2

    if "诱多" in sm and short_trend > 0:
        risk += 2
    if "诱空" in sm and short_trend < 0:
        risk += 2

    if "派发" in sm and short_trend > 0:
        risk += 3

    return conf, risk


def calc_micro_trend(series):
    """1分钟微观趋势"""
    if len(series) < 5:
        return 0
    slope = np.polyfit(range(len(series)), series, 1)[0]
    return 1 if slope > 0 else (-1 if slope < 0 else 0)


# ===============================
# 核心决策类（必须和main_engine.py导入的类名一致）
# ===============================
class DecisionEngine:
    """
    决策引擎核心类：适配main_engine.py的调用
    方法：make_decision(tech, trend, orderflow, micro, macro_bias)
    """

    def __init__(self):
        log.info("初始化决策引擎（整合趋势/主力/情绪策略）...")
        # 初始化策略所需的默认参数
        self.default_data = {
            "trend": {
                "30d": [0] * 5, "20d": [0] * 5, "10d": [0] * 5,
                "5d": [0] * 5, "1h": [0] * 5, "30m": [0] * 5,
                "15m": [0] * 5, "5m": [0] * 5
            },
            "emotion": {
                "vol_now": 0, "vol_series": [0] * 4, "vol_avg": 1,
                "atr_now": 0, "atr_prev": 1, "price": 0,
                "high_150": 1, "low_150": 0
            },
            "smart": {
                "price": 0, "price_series": [0] * 4, "vol_now": 0,
                "vol_series": [0] * 4, "vol_avg": 1, "high_n": 1,
                "low_n": 0, "price_change": 0
            },
            "structure": 0.1,
            "tech": 0.1,
            "macro": 0.1,
            "1m": [0] * 5
        }

    def make_decision(self, tech, trend, orderflow, micro, macro_bias):
        """
        适配main_engine.py的调用方法
        :param tech: K线技术数据（包含price/volatility等）
        :param trend: 趋势分析结果
        :param orderflow: 主力资金数据
        :param micro: 盘口微观数据
        :param macro_bias: 宏观偏置数据
        :return: 标准化决策字典
        """
        try:
            # 1. 构造策略所需的全量数据
            full_data = self._build_full_data(tech, trend, orderflow, micro, macro_bias)

            # 2. 执行完整的交易决策流程
            signal, info = self._trading_decision(full_data)

            # 3. 转换为main_engine.py需要的标准化决策格式
            decision = {
                "signal": signal,
                "confidence": info.get("score", 0),
                "reason": info.get("signals", []),
                "price": tech.get("price", 0),
                "volatility": tech.get("volatility", 0),
                "suggested_amount": self._calc_amount(info.get("score", 0)),
                "stop_loss": tech.get("price", 0) * 0.999 if signal == "ENTER_多" else tech.get("price", 0) * 1.001,
                "take_profit": tech.get("price", 0) * 1.002 if signal == "ENTER_多" else tech.get("price", 0) * 0.998
            }

            # 4. 转换信号为main_engine.py识别的格式
            if signal == "ENTER_多":
                decision["signal"] = "LONG"
            elif signal == "ENTER_空":
                decision["signal"] = "SHORT"
            else:
                decision["signal"] = "NO_SIGNAL"

            log.debug(f"生成决策：{decision['signal']} | 置信度：{decision['confidence']}")
            return decision

        except Exception as e:
            log.error(f"决策生成失败：{e}", exc_info=True)
            # 返回默认空决策
            return {
                "signal": "NO_SIGNAL",
                "confidence": 0.0,
                "reason": f"决策异常：{str(e)}",
                "price": 0,
                "volatility": 0,
                "suggested_amount": 0,
                "stop_loss": 0,
                "take_profit": 0
            }

    def _build_full_data(self, tech, trend, orderflow, micro, macro_bias):
        """构造策略所需的全量数据字典"""
        full_data = self.default_data.copy()

        # 填充趋势数据
        full_data["trend"] = trend.get("multi_period", self.default_data["trend"])

        # 填充情绪数据
        full_data["emotion"]["vol_now"] = tech.get("volume", 0)
        full_data["emotion"]["vol_series"] = tech.get("vol_series", [0] * 4)
        full_data["emotion"]["vol_avg"] = tech.get("vol_avg", 1)
        full_data["emotion"]["atr_now"] = tech.get("atr", 0)
        full_data["emotion"]["atr_prev"] = tech.get("atr_prev", 1)
        full_data["emotion"]["price"] = tech.get("price", 0)
        full_data["emotion"]["high_150"] = tech.get("high_150", 1)
        full_data["emotion"]["low_150"] = tech.get("low_150", 0)

        # 填充主力数据
        full_data["smart"]["price"] = tech.get("price", 0)
        full_data["smart"]["price_series"] = tech.get("price_series", [0] * 4)
        full_data["smart"]["vol_now"] = tech.get("volume", 0)
        full_data["smart"]["vol_series"] = tech.get("vol_series", [0] * 4)
        full_data["smart"]["vol_avg"] = tech.get("vol_avg", 1)
        full_data["smart"]["high_n"] = tech.get("high_n", 1)
        full_data["smart"]["low_n"] = tech.get("low_n", 0)
        full_data["smart"]["price_change"] = tech.get("price_change", 0)

        # 填充宏观/结构/技术评分
        full_data["macro"] = macro_bias.get("score", 0.1)
        full_data["structure"] = micro.get("structure_score", 0.1)
        full_data["tech"] = trend.get("tech_score", 0.1)

        # 填充1分钟数据
        full_data["1m"] = micro.get("1m_series", [0] * 5)

        return full_data

    def _trading_decision(self, data):
        """完整交易决策流程（复用你提供的策略逻辑）"""
        # 1. 趋势Gate
        trend = calc_trend_module(data["trend"])
        if trend["risk"] == "观望":
            return "NO_SIGNAL", {"score": 0, "signals": ["无趋势"]}

        direction = trend["direction"]

        # 2. 情绪过滤
        emotion = calc_emotion_score(**data["emotion"])
        if emotion < -0.02:
            return "NO_SIGNAL", {"score": 0, "signals": ["情绪过冷"]}

        # 3. 主力行为检测
        smart_score, smart_signals = calc_smart_money(**data["smart"])

        # 4. 趋势×主力验证
        conf, risk = validate(trend["short_trend"], smart_signals)

        # 5. 总评分计算
        total_score = (
                data["structure"] * 0.2 +
                data["tech"] * 0.2 +
                smart_score * 0.15 +
                emotion * 0.05 +
                data["macro"] * 0.1
        )
        total_score += conf * 0.02
        total_score -= risk * 0.03

        # 6. 趋势强度强化
        if trend["score"] > 0.08:
            total_score *= 1.2
        if trend["score"] < 0:
            total_score *= 0.7

        # 7. 主力硬否决
        if "派发" in smart_signals and direction == "多":
            return "NO_SIGNAL", {"score": total_score, "signals": ["主力派发"]}

        # 8. 总评分过滤
        if total_score < 0.3:
            return "NO_SIGNAL", {"score": total_score, "signals": ["信号不足"]}

        # 9. 1分钟微观趋势确认
        trend_1m = calc_micro_trend(data["1m"])
        if direction == "多" and trend_1m <= 0:
            return "NO_SIGNAL", {"score": total_score, "signals": ["等待1分钟确认"]}
        if direction == "空" and trend_1m >= 0:
            return "NO_SIGNAL", {"score": total_score, "signals": ["等待1分钟确认"]}

        # 最终决策
        return f"ENTER_{direction}", {
            "score": round(total_score, 3),
            "signals": smart_signals
        }

    def _calc_amount(self, score):
        """计算建议交易金额"""
        from config import DEFAULT_TRADE_AMOUNT
        return min(DEFAULT_TRADE_AMOUNT, DEFAULT_TRADE_AMOUNT * score)


# --------------------------- 测试代码 ---------------------------
if __name__ == "__main__":
    # 测试类初始化和方法调用
    engine = DecisionEngine()
    test_tech = {"price": 24.5, "volume": 800000, "volatility": 0.003}
    test_trend = {"multi_period": {"30d": [24, 24.1, 24.2, 24.3, 24.4], "20d": [24.1, 24.2, 24.3, 24.4, 24.5]}}
    test_orderflow = {}
    test_micro = {"1m_series": [24.5, 24.51, 24.52, 24.53, 24.54]}
    test_macro = {"score": 0.1}

    decision = engine.make_decision(test_tech, test_trend, test_orderflow, test_micro, test_macro)
    print(f"测试决策结果：{decision}")