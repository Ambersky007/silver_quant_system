import numpy as np  # 提前导入numpy，避免函数内重复导入（最佳实践）


def calc_volume_score(vol_now, vol_avg):
    """
    ===============================
    📊 成交量模块（核心）
    ===============================

    作用：
    判断是否有“主力介入”

    参数说明：
    vol_now: 当前周期成交量
    vol_avg: 近期平均成交量
    返回值：成交量评分（归一化后，权重0.05）
    """

    # 计算当前成交量与平均成交量的比值（放量/缩量程度）
    ratio = vol_now / vol_avg

    # ---------------------------
    # 放量/缩量判断逻辑
    # ---------------------------
    if ratio > 1.5:  # 显著放量（1.5倍以上）→ 主力介入信号强
        score = 1.0
    elif ratio > 1.2:  # 温和放量（1.2-1.5倍）→ 主力介入信号中等
        score = 0.6
    elif ratio < 0.8:  # 缩量（0.8倍以下）→ 资金离场/观望
        score = -0.3
    else:  # 成交量正常（0.8-1.2倍）→ 无明显信号
        score = 0

    # 使用tanh函数压缩评分（将score限制在[-1,1]区间，避免极端值）
    score = np.tanh(score)

    # 最终成交量评分（权重0.05，控制该模块对总分的影响程度）
    return score * 0.05


# =================================================================================
def calc_oi_score(oi_now, oi_prev, price_change):
    """
    ===============================
    📊 持仓量模块（OI）
    ===============================

    核心逻辑：
    价格↑ + OI↑ → 多头进场（强）
    价格↓ + OI↑ → 空头进场（强）
    价格↑ + OI↓ → 空头回补（短期利多）
    价格↓ + OI↓ → 多头止损（短期利空）

    参数说明：
    oi_now: 当前持仓量
    oi_prev: 上一周期持仓量
    price_change: 价格涨跌幅（(当前价-前价)/前价）
    返回值：持仓量评分（直接给出权重后结果）
    """

    # 计算持仓量变化率（相对变化，而非绝对变化，更具可比性）
    change = (oi_now - oi_prev) / oi_prev

    # ---------------------------
    # 结合价格判断持仓量变化的多空含义
    # ---------------------------
    if change > 0.01:  # 持仓量明显增加（>1%）
        if price_change > 0:
            return 0.03  # 价涨仓增 → 多头主动进场，正向评分
        else:
            return -0.03  # 价跌仓增 → 空头主动进场，负向评分

    elif change < -0.01:  # 持仓量明显减少（<-1%）
        if price_change > 0:
            return 0.02  # 价涨仓减 → 空头被动回补，小幅正向
        else:
            return -0.02  # 价跌仓减 → 多头被动止损，小幅负向

    return 0  # 持仓量变化不明显（±1%内），无评分


# ===========================================================================
def calc_cot_score(spec_ratio):
    """
    ===============================
    📊 COT（投机净多比例）
    ===============================

    周级数据，只做极端判断
    COT报告：美国商品期货交易委员会发布的持仓报告
    spec_ratio: 投机者净多头占总持仓的比例（0-1之间）

    参数说明：
    spec_ratio: 投机净多比例（0=极端空头，1=极端多头）
    返回值：COT极端情绪评分
    """

    # 极端多头（投机净多>75%，市场过热，可能见顶）→ 反向看空
    if spec_ratio > 0.75:
        return -0.02

    # 极端空头（投机净多<25%，市场过冷，可能见底）→ 反向看多
    elif spec_ratio < 0.25:
        return 0.02

    return 0  # 投机情绪中性（25%-75%），无评分


# ===========================================================================
def calc_single_market_score(
        vol_now, vol_avg,
        oi_now, oi_prev,
        price_now, price_prev,
        spec_ratio
):
    """
    单市场评分（伦敦 or COMEX）
    整合成交量、持仓量、COT三个模块的评分

    参数说明：
    vol_now/vol_avg: 成交量当前值/平均值
    oi_now/oi_prev: 持仓量当前值/前值
    price_now/price_prev: 价格当前值/前值
    spec_ratio: COT投机净多比例
    返回值：单个市场的综合评分
    """

    # ---------------------------
    # 计算价格涨跌幅（相对变化）
    # ---------------------------
    price_change = (price_now - price_prev) / price_prev

    # ---------------------------
    # 计算各模块评分
    # ---------------------------
    vol_score = calc_volume_score(vol_now, vol_avg)  # 成交量评分
    oi_score = calc_oi_score(oi_now, oi_prev, price_change)  # 持仓量评分
    cot_score = calc_cot_score(spec_ratio)  # COT情绪评分

    # 单市场总评分 = 各模块评分之和
    return vol_score + oi_score + cot_score


# ===========================================================================
def calc_global_silver_structure(
        # 伦敦市场参数
        l_price_now, l_price_prev,  # 伦敦银当前价格/前一周期价格
        l_vol_now, l_vol_avg,  # 伦敦银成交量当前值/平均值
        l_oi_now, l_oi_prev,  # 伦敦银持仓量当前值/前一周期值
        l_cot,  # 伦敦银COT投机净多比例

        # COMEX市场参数（美国纽约商品交易所）
        c_price_now, c_price_prev,  # COMEX银当前价格/前一周期价格
        c_vol_now, c_vol_avg,  # COMEX银成交量当前值/平均值
        c_oi_now, c_oi_prev,  # COMEX银持仓量当前值/前一周期值
        c_cot  # COMEX银COT投机净多比例
):
    """
    ===============================
    🌍 全球白银市场结构模块（总权重0.2）
    ===============================
    整合伦敦和COMEX两大白银交易市场的评分
    返回值：全球白银市场结构总评分
    """

    # 计算伦敦市场的综合评分
    london_score = calc_single_market_score(
        l_vol_now, l_vol_avg,  # 成交量参数
        l_oi_now, l_oi_prev,  # 持仓量参数
        l_price_now, l_price_prev,  # 价格参数
        l_cot  # COT参数
    )

    # 计算COMEX市场的综合评分
    comex_score = calc_single_market_score(
        c_vol_now, c_vol_avg,  # 成交量参数
        c_oi_now, c_oi_prev,  # 持仓量参数
        c_price_now, c_price_prev,  # 价格参数
        c_cot  # COT参数
    )

    # 全球白银市场总评分 = 伦敦评分 + COMEX评分
    return london_score + comex_score