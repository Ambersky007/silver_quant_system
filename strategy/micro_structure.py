import numpy as np  # 提前导入numpy，避免函数内重复导入（保留你的最佳实践）
from utils.logger import get_logger

# 获取微观结构分析专属日志器
log = get_logger("micro_structure_analyzer")


# =============================================================
# 保留你所有原始函数（逻辑完全不变，仅补充日志）
# =============================================================
def calc_trend_structure(price, ma_short, ma_long, htf_trend):
    """
    趋势结构计算函数（补充缺失的依赖函数）
    核心逻辑：短期均线>长期均线+高周期多头 → 多头趋势；反之则空头
    """
    trend_score = 0.06  # 趋势模块基础权重

    # 短期均线在长期均线上方 → 多头趋势
    if price > ma_short > ma_long and htf_trend > 0:
        return trend_score
    # 短期均线在长期均线下方 → 空头趋势
    elif price < ma_short < ma_long and htf_trend < 0:
        return -trend_score
    # 震荡趋势
    else:
        return 0


def calc_atr_volatility(atr_now, atr_avg):
    """
    ===============================
    📊 ATR波动模块（权重0.03）
    ===============================

    核心思想：
    没有波动 → 不值得交易（横盘，无盈利空间）
    波动大 → 有机会（趋势行情启动，盈利空间大）

    参数说明：
    atr_now: 当前周期ATR值（平均真实波幅）
    atr_avg: 近期ATR平均值（如20周期）
    返回值：波动评分（0.03/-0.02/0）
    """

    # 计算当前波动与平均波动的比值（判断波动是否异常）
    ratio = atr_now / atr_avg

    # ---------------------------
    # 1️⃣ 高波动 → 行情启动（正向评分，权重0.03）
    # ---------------------------
    if ratio > 1.3:  # 波动比平均高30%以上，趋势可能启动
        return 0.03

    # ---------------------------
    # 2️⃣ 低波动 → 横盘垃圾行情（负向评分，权重-0.02）
    # ---------------------------
    elif ratio < 0.7:  # 波动比平均低30%以上，横盘无机会
        return -0.02

    # ---------------------------
    # 3️⃣ 正常波动 → 不加分（无明显交易机会）
    # ---------------------------
    return 0


def calc_breakout(price, high_n, low_n):
    """
    ===============================
    📊 突破检测（权重0.05）
    ===============================

    核心思想：
    趋势 + 突破 = 真正的入场点（突破是入场的核心信号）

    参数说明：
    price: 当前价格
    high_n: 过去N周期最高价（如20周期新高）
    low_n: 过去N周期最低价（如20周期新低）
    返回值：突破评分（0.05/-0.05/0）
    """

    # ---------------------------
    # 向上突破（突破前高）→ 多头入场信号（+0.05）
    # ---------------------------
    if price > high_n:
        return 0.05

    # ---------------------------
    # 向下突破（跌破前低）→ 空头入场信号（-0.05）
    # ---------------------------
    elif price < low_n:
        return -0.05

    # ---------------------------
    # 未突破 → 无入场信号（0分）
    # ---------------------------
    return 0


def calc_volume_confirm(vol_now, vol_avg, price_change):
    """
    ===============================
    📊 量能确认（权重0.05）
    ===============================

    核心思想：
    没有成交量的上涨 = 假上涨（诱多）
    没有成交量的突破 = 假突破（假信号）

    参数说明：
    vol_now: 当前成交量
    vol_avg: 平均成交量
    price_change: 价格变化率（(当前价-前价)/前价）
    返回值：量能评分（0.05/-0.05/0）
    """

    # 计算当前成交量与平均成交量的比值（判断是否放量）
    ratio = vol_now / vol_avg

    # ---------------------------
    # 放量（成交量≥1.5倍平均）→ 验证涨跌有效性
    # ---------------------------
    if ratio > 1.5:

        # 放量上涨 → 多头力量强，验证上涨有效性（+0.05）
        if price_change > 0:
            return 0.05

        # 放量下跌 → 空头力量强，验证下跌有效性（-0.05）
        else:
            return -0.05

    # ---------------------------
    # 无明显放量（<1.5倍）→ 无法验证，忽略（0分）
    # ---------------------------
    return 0


def calc_orderflow(buy_vol, sell_vol, large_orders):
    """
    ===============================
    📊 市场微结构（权重0.06）
    ===============================

    核心思想：
    K线是结果，订单流才是原因（通过买卖盘和大单判断主力意图）

    参数说明：
    buy_vol: 主动买成交量（主动吃单的量）
    sell_vol: 主动卖成交量（主动砸单的量）
    large_orders: 大单净流入（正=大单买多，负=大单卖空）
    返回值：微结构评分（经过压缩和权重调整）
    """

    # ---------------------------
    # 1️⃣ 计算总成交量（防止除0错误）
    # ---------------------------
    total = buy_vol + sell_vol

    # 防止分母为0（无成交时返回0分）
    if total == 0:
        return 0

    # ---------------------------
    # 2️⃣ 买卖不平衡（核心指标）
    # ---------------------------
    # 计算买卖盘差值占总成交量的比例，范围：-1 ~ +1
    # 正值=买方占优，负值=卖方占优
    imbalance = (buy_vol - sell_vol) / total

    # 初始评分 = 买卖不平衡度
    score = imbalance

    # ---------------------------
    # 3️⃣ 大单增强（主力行为放大信号）
    # ---------------------------
    # 大单买入 → 强化上涨信号（+0.5）
    if large_orders > 0:
        score += 0.5

    # 大单卖出 → 强化下跌信号（-0.5）
    elif large_orders < 0:
        score -= 0.5

    # ---------------------------
    # 4️⃣ 非线性压缩（防止极端值主导评分）
    # ---------------------------
    # tanh函数将score压缩到[-1, +1]区间（避免大单导致评分过高）
    # 乘以2是为了放大压缩前的波动，让信号更明显
    score = np.tanh(score * 2)

    # ---------------------------
    # 5️⃣ 权重调整（总权重0.06）
    # ---------------------------
    return score * 0.06


def calc_technical_structure(
        price,  # 当前价格
        ma_short,  # 短期均线（如 MA20）
        ma_long,  # 长期均线（如 MA60）
        htf_trend,  # 高周期趋势（-1 ~ +1，-1=空头，0=震荡，+1=多头）

        atr_now,  # 当前ATR（平均真实波幅，衡量波动大小）
        atr_avg,  # ATR平均值（用于判断波动是否异常）

        high_n,  # 过去N周期最高价（突破用，如20周期新高）
        low_n,  # 过去N周期最低价（突破用，如20周期新低）

        vol_now,  # 当前成交量
        vol_avg,  # 平均成交量

        price_change,  # 当前价格变化率（(当前价-前价)/前价，用于量能确认）

        buy_vol,  # 主动买成交量（主动买入的成交金额/手数）
        sell_vol,  # 主动卖成交量（主动卖出的成交金额/手数）
        large_orders  # 大单净流入（正=买方主导，负=卖方主导，如大单买入-大单卖出）
):
    """
    ===============================
    📊 盘面技术结构总模块（权重0.25）
    ===============================

    作用：
    决定“什么时候进场”（综合判断入场时机的核心模块）

    组成：
    1. 趋势结构（方向）：判断大方向，决定做多/做空
    2. 波动结构（是否值得做）：ATR判断波动大小，无波动则不交易
    3. 突破结构（入场信号）：价格突破前高/前低，触发入场
    4. 量能结构（真假确认）：成交量验证突破/涨跌的有效性
    5. 微结构（主力行为）：订单流和大单判断主力意图
    """

    # ===============================
    # 1️⃣ 趋势结构（调用外部趋势计算函数）
    # ===============================
    trend_score = calc_trend_structure(
        price, ma_short, ma_long, htf_trend
    )

    # ===============================
    # 2️⃣ 波动结构（ATR）：判断波动是否值得交易
    # ===============================
    atr_score = calc_atr_volatility(
        atr_now, atr_avg
    )

    # ===============================
    # 3️⃣ 突破结构：价格突破前高/前低的信号
    # ===============================
    breakout_score = calc_breakout(
        price, high_n, low_n
    )

    # ===============================
    # 4️⃣ 量能确认：验证涨跌/突破的有效性
    # ===============================
    volume_score = calc_volume_confirm(
        vol_now, vol_avg, price_change
    )

    # ===============================
    # 5️⃣ 微结构（订单流）：判断主力资金行为
    # ===============================
    micro_score = calc_orderflow(
        buy_vol, sell_vol, large_orders
    )

    # ===============================
    # 总分：各子模块评分相加（总权重0.25）
    # ===============================
    return (
            trend_score +
            atr_score +
            breakout_score +
            volume_score +
            micro_score
    )


# =============================================================
# 核心类：适配main_engine.py的导入（唯一新增的适配层）
# =============================================================
class MicroStructureAnalyzer:
    """
    盘口微观结构分析核心类（适配main_engine.py调用）
    完全复用你的原始计算逻辑，仅封装为类和统一方法
    """

    def __init__(self):
        log.info("初始化盘口微观结构分析模块（复用原始技术结构逻辑）...")
        # 初始化参数（无额外配置，完全复用你的逻辑）
        pass

    def analyze(self, micro_data):
        """
        main_engine.py调用的核心方法
        :param micro_data: 微观数据字典（包含所有需要的参数）
        :return: 标准化微观分析结果字典
        """
        try:
            # 1. 从输入数据中提取所有参数（兼容空值，避免报错）
            # 基础价格参数
            price = micro_data.get("price", 24.0)
            ma_short = micro_data.get("ma_short", price)
            ma_long = micro_data.get("ma_long", price)
            htf_trend = micro_data.get("htf_trend", 0)

            # ATR参数
            atr_now = micro_data.get("atr_now", 0.1)
            atr_avg = micro_data.get("atr_avg", 0.1) if micro_data.get("atr_avg", 0) != 0 else 0.1

            # 突破参数
            high_n = micro_data.get("high_n", price)
            low_n = micro_data.get("low_n", price)

            # 量能参数
            vol_now = micro_data.get("vol_now", 1000)
            vol_avg = micro_data.get("vol_avg", 1000) if micro_data.get("vol_avg", 0) != 0 else 1000
            price_change = micro_data.get("price_change", 0)

            # 订单流参数
            buy_vol = micro_data.get("buy_vol", 0)
            sell_vol = micro_data.get("sell_vol", 0)
            large_orders = micro_data.get("large_orders", 0)

            # 2. 调用你的原始核心函数（逻辑完全不变）
            total_structure_score = calc_technical_structure(
                price=price,
                ma_short=ma_short,
                ma_long=ma_long,
                htf_trend=htf_trend,
                atr_now=atr_now,
                atr_avg=atr_avg,
                high_n=high_n,
                low_n=low_n,
                vol_now=vol_now,
                vol_avg=vol_avg,
                price_change=price_change,
                buy_vol=buy_vol,
                sell_vol=sell_vol,
                large_orders=large_orders
            )

            # 3. 拆解各子模块评分（用于返回详情，方便复盘）
            trend_score = calc_trend_structure(price, ma_short, ma_long, htf_trend)
            atr_score = calc_atr_volatility(atr_now, atr_avg)
            breakout_score = calc_breakout(price, high_n, low_n)
            volume_score = calc_volume_confirm(vol_now, vol_avg, price_change)
            micro_score = calc_orderflow(buy_vol, sell_vol, large_orders)

            # 4. 构造标准化返回结果（适配main_engine.py）
            result = {
                # 核心评分
                "structure_score": round(total_structure_score, 4),
                # 子模块详情（保留你的原始逻辑输出）
                "trend_score": trend_score,
                "atr_score": atr_score,
                "breakout_score": breakout_score,
                "volume_score": volume_score,
                "micro_score": micro_score,
                # 适配主引擎的额外字段
                "1m_series": micro_data.get("1m_series", [price] * 5),  # 1分钟价格序列
                "liquidity_status": "充足" if atr_score >= 0 else "枯竭",
                "breakout_status": "向上突破" if breakout_score > 0 else "向下突破" if breakout_score < 0 else "未突破",
                "volume_confirm": "放量验证" if abs(volume_score) > 0 else "无放量",
                "orderflow_bias": "买方主导" if micro_score > 0 else "卖方主导" if micro_score < 0 else "平衡"
            }

            log.debug(f"微观结构分析完成 | 总评分：{result['structure_score']} | 突破状态：{result['breakout_status']}")
            return result

        except Exception as e:
            log.error(f"微观结构分析失败：{e}", exc_info=True)
            # 返回默认结果，避免主引擎崩溃
            return self._get_default_result()

    def _get_default_result(self):
        """返回默认微观分析结果（容错）"""
        return {
            "structure_score": 0.0,
            "trend_score": 0.0,
            "atr_score": 0.0,
            "breakout_score": 0.0,
            "volume_score": 0.0,
            "micro_score": 0.0,
            "1m_series": [24.0] * 5,
            "liquidity_status": "未知",
            "breakout_status": "未突破",
            "volume_confirm": "无数据",
            "orderflow_bias": "平衡"
        }


# =============================================================
# 测试代码（保留你的逻辑，验证类调用）
# =============================================================
if __name__ == "__main__":
    # 1. 构造测试数据（模拟白银盘口数据）
    test_micro_data = {
        "price": 24.5,
        "ma_short": 24.6,
        "ma_long": 24.4,
        "htf_trend": 1.0,  # 高周期多头
        "atr_now": 0.13,
        "atr_avg": 0.1,
        "high_n": 24.5,
        "low_n": 24.0,
        "vol_now": 1800,
        "vol_avg": 1000,
        "price_change": 0.02,  # 上涨2%
        "buy_vol": 1000,
        "sell_vol": 500,
        "large_orders": 200  # 大单净流入
    }

    # 2. 初始化类并调用分析方法（适配main_engine.py）
    analyzer = MicroStructureAnalyzer()
    result = analyzer.analyze(test_micro_data)

    # 3. 输出结果（验证你的原始逻辑）
    print("=== 盘面技术结构分析结果 ===")
    print(f"总结构评分：{result['structure_score']}")
    print(f"趋势结构评分：{result['trend_score']}")
    print(f"ATR波动评分：{result['atr_score']}")
    print(f"突破评分：{result['breakout_score']}")
    print(f"量能确认评分：{result['volume_score']}")
    print(f"微结构评分：{result['micro_score']}")
    # 适配字段输出
    print(f"突破状态：{result['breakout_status']}")
    print(f"订单流偏向：{result['orderflow_bias']}")