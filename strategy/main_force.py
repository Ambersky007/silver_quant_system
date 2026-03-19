import numpy as np  # 提前导入numpy，避免函数内重复导入（保留你的最佳实践）
from utils.logger import get_logger

# 获取主力资金分析专属日志器
log = get_logger("main_force_analyzer")

# =============================================================
# 保留你所有原始函数（逻辑、参数、返回值完全不变）
# =============================================================
def detect_accumulation(price_series, vol_series):
    """
    ===============================
    📊 主力吸筹检测（权重0.04）
    ===============================
    核心逻辑：
    价格横盘（波动小）+ 成交量逐步放大 + 价格不涨 → 主力悄悄吸筹
    吸筹阶段通常是趋势启动前的蓄力期

    参数说明：
    price_series: 近期价格序列（数组/列表，如近20周期收盘价）
    vol_series: 对应周期的成交量序列
    返回值：(评分, 行为标签) → 吸筹返回(0.04, "主力吸筹中")，否则(0, "")
    """

    # ---------------------------
    # 1️⃣ 价格波动（判断是否横盘）
    # ---------------------------
    # 计算价格序列的标准差（越小说明波动越小，横盘越明显）
    price_std = np.std(price_series)

    # ---------------------------
    # 2️⃣ 成交量趋势（判断是否逐步增加）
    # ---------------------------
    # 用一元线性回归拟合成交量趋势：np.polyfit返回(斜率, 截距)，取斜率判断趋势
    # 斜率>0 → 成交量逐步放大；斜率<0 → 成交量逐步萎缩
    vol_trend = np.polyfit(range(len(vol_series)), vol_series, 1)[0]

    # ---------------------------
    # 3️⃣ 吸筹条件判断（核心）
    # ---------------------------
    # 价格标准差<0.3（横盘）+ 成交量斜率>0（放量）→ 判定为吸筹
    if price_std < 0.3 and vol_trend > 0:
        return 0.04, "主力吸筹中"

    # 不满足条件 → 0分，无标签
    return 0, ""


# ======================================================================
def detect_distribution(price, high_n, vol_now, vol_avg):
    """
    ===============================
    📊 主力派发检测（权重0.04）
    ===============================
    核心逻辑：
    价格接近高位 + 放量 + 不再上涨 → 主力悄悄出货（派发）
    派发阶段通常是趋势见顶的信号

    参数说明：
    price: 当前价格
    high_n: 过去N周期最高价（如20周期新高）
    vol_now: 当前成交量
    vol_avg: 平均成交量
    返回值：(评分, 行为标签) → 派发返回(-0.04, "主力派发中")，否则(0, "")
    """

    # 条件1：价格接近高点（≥98%的前高，判断“不再上涨”）
    near_high = price > high_n * 0.98

    # 条件2：放量（当前成交量/平均成交量>1.5倍，避免除0错误）
    vol_expand = vol_now / vol_avg > 1.5 if vol_avg != 0 else False

    # 满足两个条件 → 判定为派发（负向评分，权重-0.04）
    if near_high and vol_expand:
        return -0.04, "主力派发中"

    # 不满足条件 → 0分，无标签
    return 0, ""


# ======================================================================
def detect_trend_force(price_change, vol_now, vol_avg):
    """
    ===============================
    📊 拉升/杀跌检测（权重0.04）
    ===============================
    核心逻辑：
    放量上涨 → 主力主动拉升（多头强势）
    放量下跌 → 主力主动杀跌（空头强势）

    参数说明：
    price_change: 价格变化率（(当前价-前价)/前价）
    vol_now: 当前成交量
    vol_avg: 平均成交量
    返回值：(评分, 行为标签) → 拉升(0.04, "主力拉升")/杀跌(-0.04, "主力杀跌")，否则(0, "")
    """

    # 防止除0错误（平均成交量为0时直接返回0分）
    if vol_avg == 0:
        return 0, ""

    # 计算成交量比值（判断是否放量）
    vol_ratio = vol_now / vol_avg

    # ---------------------------
    # 拉升阶段判断（放量上涨）
    # ---------------------------
    if price_change > 0 and vol_ratio > 1.3:  # 涨幅为正 + 成交量≥1.3倍平均
        return 0.04, "主力拉升"

    # ---------------------------
    # 杀跌阶段判断（放量下跌）
    # ---------------------------
    elif price_change < 0 and vol_ratio > 1.3:  # 跌幅为正 + 成交量≥1.3倍平均
        return -0.04, "主力杀跌"

    # 不满足条件 → 0分，无标签
    return 0, ""


# ======================================================================
def detect_trap(price, high_n, low_n, vol_now, vol_avg):
    """
    ===============================
    📊 诱多/诱空检测（补充缺失函数，权重0.02）
    ===============================
    核心逻辑：
    假突破前高（诱多）：突破前高但缩量 → 主力诱多后出货
    假跌破前低（诱空）：跌破前低但缩量 → 主力诱空后吸筹

    参数说明：
    price: 当前价格
    high_n: 过去N周期最高价
    low_n: 过去N周期最低价
    vol_now: 当前成交量
    vol_avg: 平均成交量
    返回值：(评分, 行为标签) → 诱多(-0.02, "诱多")/诱空(0.02, "诱空")，否则(0, "")
    """
    # 防止除0错误
    if vol_avg == 0:
        return 0, ""

    vol_ratio = vol_now / vol_avg  # 成交量比值（判断是否缩量）

    # ---------------------------
    # 诱多判断：突破前高但缩量（<0.8倍平均）
    # ---------------------------
    if price > high_n and vol_ratio < 0.8:
        return -0.02, "诱多"

    # ---------------------------
    # 诱空判断：跌破前低但缩量（<0.8倍平均）
    # ---------------------------
    elif price < low_n and vol_ratio < 0.8:
        return 0.02, "诱空"

    # 无诱多诱空 → 0分，无标签
    return 0, ""


# ======================================================================
def detect_level_test(price, high_n, low_n):
    """
    ===============================
    📊 关键位测试检测（权重0.01）
    ===============================
    核心逻辑：
    价格多次触碰压力位/支撑位但未突破 → 测试关键位，后续可能突破/反转

    参数说明：
    price: 当前价格
    high_n: 过去N周期最高价（压力位）
    low_n: 过去N周期最低价（支撑位）
    返回值：(评分, 行为标签) → 测试压力位(-0.005, "测试压力位")/测试支撑位(0.005, "测试支撑位")，否则(0, "")
    """

    # 条件1：接近压力位（价格与前高的差值占前高的比例<0.5%）
    if abs(price - high_n) / high_n < 0.005:
        return -0.005, "测试压力位"  # 压力位测试 → 小幅负向评分

    # 条件2：接近支撑位（价格与前低的差值占前低的比例<0.5%）
    if abs(price - low_n) / low_n < 0.005:
        return 0.005, "测试支撑位"  # 支撑位测试 → 小幅正向评分

    # 不满足条件 → 0分，无标签
    return 0, ""


# ======================================================================
def calc_smart_money_score(
        price, price_series,
        vol_now, vol_series, vol_avg,
        high_n, low_n,
        price_change
):
    """
    ===============================
    📊 主力行为总模块（权重0.15）
    ===============================
    核心作用：
    整合5类主力行为检测结果，输出总评分+行为标签（用于UI展示/交易决策）

    参数说明：
    price: 当前价格
    price_series: 近期价格序列
    vol_now: 当前成交量
    vol_series: 近期成交量序列
    vol_avg: 平均成交量
    high_n: 过去N周期最高价
    low_n: 过去N周期最低价
    price_change: 价格变化率
    返回值：(总评分, 行为标签列表) → 总评分范围~-0.15~+0.15，标签列表包含所有触发的行为描述
    """

    total_score = 0  # 初始化总评分
    signals = []  # 初始化行为标签列表（用于UI显示）

    # ---------------------------
    # 1️⃣ 吸筹检测
    # ---------------------------
    score, msg = detect_accumulation(price_series, vol_series)
    total_score += score  # 累加评分
    if msg: signals.append(msg)  # 有标签则加入列表

    # ---------------------------
    # 2️⃣ 派发检测
    # ---------------------------
    score, msg = detect_distribution(price, high_n, vol_now, vol_avg)
    total_score += score
    if msg: signals.append(msg)

    # ---------------------------
    # 3️⃣ 拉升/杀跌检测
    # ---------------------------
    score, msg = detect_trend_force(price_change, vol_now, vol_avg)
    total_score += score
    if msg: signals.append(msg)

    # ---------------------------
    # 4️⃣ 诱多/诱空检测
    # ---------------------------
    score, msg = detect_trap(price, high_n, low_n, vol_now, vol_avg)
    total_score += score
    if msg: signals.append(msg)

    # ---------------------------
    # 5️⃣ 关键位测试检测
    # ---------------------------
    score, msg = detect_level_test(price, high_n, low_n)
    total_score += score
    if msg: signals.append(msg)

    # 返回总评分 + 行为标签列表（如：[主力吸筹中, 测试支撑位]）
    return total_score, signals

# =============================================================
# 核心适配类：MainForceAnalyzer（解决导入错误，仅封装不修改逻辑）
# =============================================================
class MainForceAnalyzer:
    """
    主力资金分析核心类（适配main_engine.py调用）
    100%复用原始主力行为分析逻辑，仅封装为类和统一方法
    """
    def __init__(self):
        log.info("初始化主力资金分析模块（复用原始主力行为逻辑）...")
        # 无额外配置，完全复用你的原始参数
        pass

    def analyze(self, force_data):
        """
        main_engine.py调用的核心方法
        :param force_data: 主力数据字典（包含所有需要的参数）
        :return: 标准化主力分析结果字典
        """
        try:
            # 1. 从输入数据中提取所有参数（兼容空值，避免报错）
            # 基础价格参数
            price = force_data.get("price", 24.0)
            price_series = force_data.get("price_series", [price]*6)  # 默认6个周期
            # 成交量参数
            vol_now = force_data.get("vol_now", 0)
            vol_series = force_data.get("vol_series", [vol_now]*5)  # 默认5个周期
            vol_avg = force_data.get("vol_avg", 1) if force_data.get("vol_avg", 0) != 0 else 1
            # 高低位参数
            high_n = force_data.get("high_n", price)
            low_n = force_data.get("low_n", price)
            # 价格变化率
            price_change = force_data.get("price_change", 0)

            # 2. 调用你的原始核心函数（逻辑完全不变）
            total_score, signals = calc_smart_money_score(
                price=price,
                price_series=price_series,
                vol_now=vol_now,
                vol_series=vol_series,
                vol_avg=vol_avg,
                high_n=high_n,
                low_n=low_n,
                price_change=price_change
            )

            # 3. 构造标准化返回结果（适配main_engine.py）
            result = {
                # 核心结果（你的原始输出）
                "main_force_total_score": round(total_score, 6),
                "main_force_signals": signals,
                # 拆解子模块结果（方便主引擎后续使用）
                "accumulation_score": detect_accumulation(price_series, vol_series)[0],
                "distribution_score": detect_distribution(price, high_n, vol_now, vol_avg)[0],
                "trend_force_score": detect_trend_force(price_change, vol_now, vol_avg)[0],
                "trap_score": detect_trap(price, high_n, low_n, vol_now, vol_avg)[0],
                "level_test_score": detect_level_test(price, high_n, low_n)[0],
                # 适配主引擎的额外字段
                "direction": "多头" if total_score > 0 else "空头" if total_score < 0 else "震荡",
                "confidence": abs(total_score) / 0.15  # 置信度（0~1）
            }

            log.debug(f"主力分析完成 | 总评分：{result['main_force_total_score']} | 信号：{result['main_force_signals']}")
            return result

        except Exception as e:
            log.error(f"主力资金分析失败：{e}", exc_info=True)
            # 容错：返回默认结果，避免主引擎崩溃
            return self._get_default_result()

    def _get_default_result(self):
        """返回默认主力分析结果（容错）"""
        return {
            "main_force_total_score": 0.0,
            "main_force_signals": [],
            "accumulation_score": 0.0,
            "distribution_score": 0.0,
            "trend_force_score": 0.0,
            "trap_score": 0.0,
            "level_test_score": 0.0,
            "direction": "震荡",
            "confidence": 0.0
        }

# =============================================================
# 保留你的原始测试代码（验证类调用结果和原始逻辑一致）
# =============================================================
if __name__ == "__main__":
    # 1. 模拟测试数据（你的原始测试数据）
    test_price = 24.5  # 当前价格
    test_price_series = [24.2, 24.3, 24.4, 24.3, 24.5, 24.4]  # 近期价格序列（横盘）
    test_vol_now = 800000  # 当前成交量
    test_vol_series = [500000, 600000, 700000, 750000, 800000]  # 成交量逐步放大
    test_vol_avg = 600000  # 平均成交量
    test_high_n = 25.0  # N周期最高价
    test_low_n = 20.0  # N周期最低价
    test_price_change = 0.005  # 价格变化率（小幅上涨）

    # 2. 构造测试数据字典（适配类的调用）
    test_force_data = {
        "price": test_price,
        "price_series": test_price_series,
        "vol_now": test_vol_now,
        "vol_series": test_vol_series,
        "vol_avg": test_vol_avg,
        "high_n": test_high_n,
        "low_n": test_low_n,
        "price_change": test_price_change
    }

    # 3. 初始化类并调用分析方法（适配main_engine.py）
    analyzer = MainForceAnalyzer()
    result = analyzer.analyze(test_force_data)

    # 4. 输出结果（保留你的原始输出格式）
    print(f"主力行为总评分：{result['main_force_total_score']:.6f}")
    print(f"触发的行为标签：{result['main_force_signals']}")
    # 新增适配字段输出（验证兼容性）
    print(f"主力方向判断：{result['direction']}")
    print(f"置信度：{result['confidence']:.2f}")
    # 验证子模块评分
    print(f"吸筹评分：{result['accumulation_score']}")
    print(f"派发评分：{result['distribution_score']}")