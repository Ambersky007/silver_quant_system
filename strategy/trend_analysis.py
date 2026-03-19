import numpy as np
import pandas as pd
from utils.logger import get_logger

# 获取趋势分析专属日志器
log = get_logger("trend_analyzer")


# ========================= 核心类：适配main_engine.py的导入 =========================
class TrendAnalyzer:
    """
    趋势分析核心类（适配main_engine.py调用）
    保留你原有逻辑：均线趋势判断 + 高周期斜率分析
    核心方法：analyze(kline_data) → 返回趋势分析结果字典
    """

    def __init__(self, short_window=20, long_window=60):
        log.info("初始化趋势分析模块（基于均线+高周期斜率）...")
        # 初始化均线周期参数
        self.short_window = short_window
        self.long_window = long_window

    # 保留你原有核心函数（改为类的内部方法）
    def _calc_ma_trend(self, price_series):
        """均线趋势判断（短期均线 vs 长期均线）"""
        # 数据校验：避免周期大于序列长度
        if len(price_series) < max(self.short_window, self.long_window):
            log.warning(f"价格序列长度不足，无法计算{self.short_window}/{self.long_window}周期均线")
            return 0  # 返回震荡

        # 计算均线
        ma_short = pd.Series(price_series).rolling(window=self.short_window).mean().iloc[-1]
        ma_long = pd.Series(price_series).rolling(window=self.long_window).mean().iloc[-1]

        # 判断趋势
        if ma_short > ma_long * 1.001:  # 短期均线上穿长期均线，多头趋势
            return 1
        elif ma_short < ma_long * 0.999:  # 短期均线下穿长期均线，空头趋势
            return -1
        else:  # 均线粘合，震荡
            return 0

    def _calc_htf_trend(self, price_series):
        """高周期趋势判断（通过价格斜率）"""
        if len(price_series) < 5:  # 数据不足时返回中性
            return 0.0

        # 线性回归计算价格斜率
        x = np.arange(len(price_series))
        slope = np.polyfit(x, price_series, 1)[0]

        # 归一化到-1~1区间（修复分母为0的情况）
        max_slope = np.max(np.abs(price_series)) * 0.01 if np.max(np.abs(price_series)) != 0 else 1
        trend_strength = np.clip(slope / max_slope, -1, 1)
        return trend_strength

    def _calc_trend_module(self, data):
        """趋势分析总模块（核心函数）"""
        # 提取数据（兼容空值）
        price_series = data.get("close", [0] * self.long_window)
        htf_price_series = data.get("htf_close", [0] * 10)

        # 计算子模块评分
        ma_trend_score = self._calc_ma_trend(price_series)
        htf_trend_score = self._calc_htf_trend(htf_price_series)

        # 综合趋势评分（均线趋势占60%，高周期趋势占40%）
        total_score = (ma_trend_score * 0.6) + (htf_trend_score * 0.4)
        # 归一化到-1~1
        total_score = np.clip(total_score, -1, 1)

        return {
            "ma_trend": "多头" if ma_trend_score == 1 else "空头" if ma_trend_score == -1 else "震荡",
            "htf_trend_strength": round(htf_trend_score, 3),
            "total_trend_score": round(total_score, 3),
            "direction": "多" if total_score > 0 else "空" if total_score < 0 else "震荡",
            "strength": abs(total_score),  # 趋势强度（0~1）
            "risk": "低风险" if abs(total_score) > 0.5 else "高风险"  # 风险等级
        }

    # ========================= 适配main_engine.py的核心方法 =========================
    def analyze(self, kline_data):
        """
        main_engine.py调用的核心方法
        :param kline_data: K线数据字典（兼容不同输入格式）
        :return: 标准化趋势分析结果
        """
        try:
            # 适配不同数据格式：优先提取close/htf_close，无则构造默认数据
            data = {}
            # 提取普通周期收盘价
            if "close" in kline_data:
                data["close"] = kline_data["close"]
            elif "price_series" in kline_data:
                data["close"] = kline_data["price_series"]
            else:
                # 无数据时生成默认序列，避免报错
                data["close"] = np.ones(self.long_window) * kline_data.get("price", 24.0)

            # 提取高周期收盘价
            if "htf_close" in kline_data:
                data["htf_close"] = kline_data["htf_close"]
            else:
                # 无高周期数据时，取普通周期的每4个点
                data["htf_close"] = data["close"][::4] if len(data["close"]) >= 4 else data["close"]

            # 调用核心趋势分析逻辑
            trend_result = self._calc_trend_module(data)

            # 补充标准化字段（适配main_engine.py的后续调用）
            trend_result["single_trend"] = 1 if trend_result["total_trend_score"] > 0 else -1 if trend_result[
                                                                                                     "total_trend_score"] < 0 else 0
            trend_result["multi_trend"] = {"htf": trend_result["htf_trend_strength"]}
            trend_result["short_trend"] = trend_result["single_trend"]
            trend_result["atr_value"] = kline_data.get("atr", 0)  # 兼容ATR字段
            trend_result["rsi_value"] = kline_data.get("rsi", 50.0)  # 兼容RSI字段
            trend_result["ma_status"] = trend_result["ma_trend"]
            trend_result["tech_score"] = trend_result["total_trend_score"] / 2 + 0.5  # 转换为0~1的技术评分

            log.debug(
                f"趋势分析完成 | 均线趋势：{trend_result['ma_trend']} | 综合评分：{trend_result['total_trend_score']}")
            return trend_result

        except Exception as e:
            log.error(f"趋势分析失败：{e}", exc_info=True)
            # 返回默认结果，避免主引擎崩溃
            return self._get_default_result()

    def _get_default_result(self):
        """返回默认趋势分析结果（容错）"""
        return {
            "ma_trend": "震荡",
            "htf_trend_strength": 0.0,
            "total_trend_score": 0.0,
            "direction": "震荡",
            "strength": 0.0,
            "risk": "观望",
            "single_trend": 0,
            "multi_trend": {"htf": 0.0},
            "short_trend": 0,
            "atr_value": 0,
            "rsi_value": 50.0,
            "ma_status": "震荡",
            "tech_score": 0.5
        }


# ========================= 测试代码（保留你的原始测试逻辑） =========================
if __name__ == "__main__":
    # 1. 构造测试数据（模拟白银价格数据）
    base_price = 24.0
    price_noise = np.random.randn(200) * 0.1  # 随机噪声
    price_trend = np.linspace(0, 2, 200)  # 长期上涨趋势
    close_prices = base_price + price_trend + price_noise

    # 高周期价格（比如4小时线，取收盘价的每4个点合并）
    htf_close_prices = close_prices[::4]

    # 定义data变量
    test_data = {
        "close": close_prices,  # 普通周期收盘价序列
        "htf_close": htf_close_prices,  # 高周期收盘价序列
        "price": 26.0  # 补充当前价格字段
    }

    # 2. 初始化类并调用分析方法（适配main_engine.py的调用方式）
    analyzer = TrendAnalyzer(short_window=20, long_window=60)
    result = analyzer.analyze(test_data)

    # 3. 输出结果（保留你的原始输出格式）
    print("=== 趋势分析结果 ===")
    print(f"均线趋势：{result['ma_trend']}")
    print(f"高周期趋势强度：{result['htf_trend_strength']}")
    print(f"趋势综合评分：{result['total_trend_score']}")
    # 新增适配字段输出（验证兼容性）
    print(f"标准化方向：{result['direction']}")
    print(f"趋势强度：{result['strength']}")