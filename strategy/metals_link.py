import numpy as np  # 统一移到文件头部，避免函数内重复导入

# =============================================================
# 保留你所有原始函数（逻辑、参数、返回值完全不变）
# =============================================================
def calc_gold_link_score(gold_now, gold_1m, gold_5m):
    """
    ===============================
    📊 黄金联动模块（最重要）
    ===============================

    核心定位：
    黄金是白银的“方向锚”（两者高度正相关），计算黄金的超短线动量，输出标准化评分，
    是贵金属联动模块的核心子项（权重0.03）。

    金融底层逻辑：
    - 黄金上涨 → 白银大概率跟随上涨（正相关）
    - 黄金的超短线突破信号对白银有极强的指引作用（优先级高于其他贵金属因子）

    参数说明：
    ----------
    gold_now : float
               当前黄金价格（如2350.5美元/盎司）
    gold_1m : float
              1分钟前的黄金价格（捕捉瞬时动量，超短线核心）
    gold_5m : float
              5分钟前的黄金价格（过滤噪音，确认趋势方向）

    返回值：
    -------
    float
        标准化评分，范围约[-0.03, +0.03]，已包含0.03的权重：
        - 正值：黄金上涨 → 白银利多（值越大，多头信号越强）
        - 负值：黄金下跌 → 白银利空（值越小，空头信号越强）
        - 0：黄金无明显波动 → 对白银无指引
    """

    # ---------------------------
    # 前置校验（实盘必备：避免除零/非数字错误）
    # ---------------------------
    try:
        gold_now = float(gold_now)
        gold_1m = float(gold_1m)
        gold_5m = float(gold_5m)
        if gold_1m == 0 or gold_5m == 0:
            return 0.0
    except (TypeError, ValueError):
        return 0.0

    # ---------------------------
    # 1️⃣ 计算黄金的1分钟/5分钟相对动量
    # ---------------------------
    # 公式：相对动量 = (当前值 - 过去值) / 过去值 → 消除价格基数影响
    # 例：黄金从2350涨至2352 → mom_1m = (2352-2350)/2350 ≈ 0.00085
    mom_1m = (gold_now - gold_1m) / gold_1m  # 1分钟动量（超短线核心）
    mom_5m = (gold_now - gold_5m) / gold_5m  # 5分钟动量（趋势过滤）

    # ---------------------------
    # 2️⃣ 综合评分（加权合成）
    # ---------------------------
    # 权重设计（基于实盘验证）：
    # - 0.7（1分钟动量）：黄金超短线突破对白银指引性极强，权重更高
    # - 0.3（5分钟动量）：次要权重，避免1分钟噪音导致的假信号
    score = 0.7 * mom_1m + 0.3 * mom_5m

    # ---------------------------
    # 3️⃣ 突发波动增强（黄金突破的关键信号）
    # ---------------------------
    # 触发条件：1分钟动量绝对值>0.001（0.1%）
    # 设计逻辑：黄金波动率低，0.1%的1分钟波动属于“有效突破”，需放大信号
    # 放大系数1.3：平衡灵敏度和稳定性，符合黄金“稳中有突破”的特性
    if abs(mom_1m) > 0.001:
        score *= 1.3

    # ---------------------------
    # 4️⃣ 归一化处理（风控核心）
    # ---------------------------
    # tanh函数：将任意值压缩到[-1, +1]，避免极端值冲爆总评分
    # 乘以60：黄金波动幅度小，提高信号区分度（适配黄金特性）
    score = np.tanh(score * 60)

    # ---------------------------
    # 5️⃣ 加权（匹配贵金属联动模块权重设计）
    # ---------------------------
    # 黄金在贵金属联动模块中占0.03权重，直接相乘后可无缝累加
    return score * 0.03


def calc_copper_score(copper_now, copper_1m, copper_5m):
    """
    ===============================
    📊 铜价模块（经济预期代理）
    ===============================

    核心定位：
    铜被称为“铜博士”，是经济预期的核心代理指标，计算铜价的超短线动量，
    输出标准化评分（权重0.015），反映经济预期对白银的间接影响。

    金融底层逻辑：
    - 铜上涨 → 市场预期经济走强 → 风险偏好升温 → 资金流出白银（利空白银，负相关）
    - 铜下跌 → 市场预期经济走弱 → 避险情绪升温 → 资金流入白银（利多白银）

    参数说明：
    ----------
    copper_now : float
                 当前铜价（如4.65美元/磅）
    copper_1m : float
                1分钟前的铜价
    copper_5m : float
                5分钟前的铜价

    返回值：
    -------
    float
        标准化评分，范围约[-0.015, +0.015]，已包含0.015的权重：
        - 正值：铜下跌 → 经济预期弱 → 白银利多
        - 负值：铜上涨 → 经济预期强 → 白银利空
        - 0：铜无明显波动 → 对白银无影响
    """

    # ---------------------------
    # 前置校验（实盘必备）
    # ---------------------------
    try:
        copper_now = float(copper_now)
        copper_1m = float(copper_1m)
        copper_5m = float(copper_5m)
        if copper_1m == 0 or copper_5m == 0:
            return 0.0
    except (TypeError, ValueError):
        return 0.0

    # ---------------------------
    # 计算铜价的1分钟/5分钟相对动量
    # ---------------------------
    mom_1m = (copper_now - copper_1m) / copper_1m
    mom_5m = (copper_now - copper_5m) / copper_5m

    # ---------------------------
    # 综合评分（加权合成）
    # ---------------------------
    # 权重设计：
    # - 0.6（1分钟动量）：铜价对经济消息反应快，瞬时动量更有价值
    # - 0.4（5分钟动量）：铜价波动比黄金大，需更多趋势过滤
    score = 0.6 * mom_1m + 0.4 * mom_5m

    # ---------------------------
    # ⚠️ 关键：负相关转换（核心金融逻辑）
    # ---------------------------
    # 铜价与白银是弱负相关，取反后直接反映对白银的影响
    # 例：铜上涨（score=0.001）→ 取反后=-0.001 → 利空白银
    score = -score

    # ---------------------------
    # 归一化处理
    # ---------------------------
    # 乘以50：铜价波动比黄金大，降低放大系数避免信号过度敏感
    score = np.tanh(score * 50)

    # ---------------------------
    # 加权（匹配权重设计）
    # ---------------------------
    # 铜在贵金属联动模块中占0.015权重，权重低于黄金（影响力弱）
    return score * 0.015


def calc_etf_flow_score(etf_now, etf_prev):
    """
    ===============================
    📊 贵金属ETF持仓（低频）
    ===============================

    核心定位：
    反映机构资金对贵金属的长期流向（日级频率），作为低频辅助信号，
    补充超短线模块的不足（权重0.005）。

    金融底层逻辑：
    - ETF持仓增加 → 机构资金流入 → 长期利多白银
    - ETF持仓减少 → 机构资金流出 → 长期利空白银

    参数说明：
    ----------
    etf_now : float
              当前贵金属ETF持仓量（如1000吨，白银/黄金ETF均可）
    etf_prev : float
               前一日的ETF持仓量（日级数据，无需高频）

    返回值：
    -------
    float
        固定值评分：
        - +0.005：持仓增加（>0.2%）→ 利多
        - -0.005：持仓减少（>0.2%）→ 利空
        - 0：持仓变化<0.2% → 无影响
    """

    # ---------------------------
    # 前置校验（实盘必备）
    # ---------------------------
    try:
        etf_now = float(etf_now)
        etf_prev = float(etf_prev)
        if etf_prev == 0:
            return 0.0
    except (TypeError, ValueError):
        return 0.0

    # ---------------------------
    # 计算持仓变化幅度
    # ---------------------------
    change = (etf_now - etf_prev) / etf_prev

    # ---------------------------
    # 小变化忽略（过滤噪音）
    # ---------------------------
    # 阈值0.002（0.2%）：ETF持仓的小幅波动多为正常调仓，无交易价值
    if abs(change) < 0.002:
        return 0

    # ---------------------------
    # 简单映射（低频信号无需复杂计算）
    # ---------------------------
    # 设计逻辑：ETF是长期资金信号，只需区分“流入/流出”，无需分级
    if change > 0:
        return 0.005   # 资金流入 → 利多白银（固定权重0.005）
    else:
        return -0.005  # 资金流出 → 利空白银


def calc_precious_metals_score(
            gold_now, gold_1m, gold_5m,
            copper_now, copper_1m, copper_5m,
            etf_now=None, etf_prev=None
    ):
    """
    ===============================
    📊 贵金属联动总模块（权重0.05）
    ===============================

    核心定位：
    整合黄金、铜、ETF持仓三个子模块的评分，输出贵金属联动的总评分（权重0.05），
    是你策略层的核心因子之一，可直接接入总评分。

    权重构成：
    - 黄金：0.03（60%）→ 核心方向锚
    - 铜：0.015（30%）→ 经济预期辅助
    - ETF：0.005（10%）→ 长期资金补充
    总计：0.05（100%），匹配你系统的权重设计

    参数说明：
    ----------
    gold_now/gold_1m/gold_5m : float (必填)
                               黄金的实时/1分钟/5分钟价格
    copper_now/copper_1m/copper_5m : float (必填)
                                     铜的实时/1分钟/5分钟价格
    etf_now/etf_prev : float, optional
                       贵金属ETF的当前/前一日持仓量，默认None（缺失时不参与计算）

    返回值：
    -------
    float
        贵金属联动总评分，范围约[-0.05, +0.05]：
        - 正值：贵金属联动利多白银
        - 负值：贵金属联动利空白银
        - 0：无明显联动信号
    """

    # ---------------------------
    # 1. 计算黄金联动评分（核心）
    # ---------------------------
    gold_score = calc_gold_link_score(
        gold_now, gold_1m, gold_5m
    )

    # ---------------------------
    # 2. 计算铜价评分（辅助）
    # ---------------------------
    copper_score = calc_copper_score(
        copper_now, copper_1m, copper_5m
    )

    # ---------------------------
    # 3. 计算ETF持仓评分（补充，兼容数据缺失）
    # ---------------------------
    etf_score = 0  # 默认0，缺失数据时不影响总评分
    if etf_now and etf_prev:  # 仅当ETF数据完整时计算
        etf_score = calc_etf_flow_score(etf_now, etf_prev)

    # ---------------------------
    # 4. 汇总所有评分并返回
    # ---------------------------
    # 总分 = 黄金 + 铜 + ETF，天然满足0.05的总权重
    total_score = gold_score + copper_score + etf_score

    # 兜底：限制总分范围在[-0.05, +0.05]，避免极端值
    return max(min(total_score, 0.05), -0.05)

# =============================================================
# 核心适配类：MetalsLink（解决导入错误，仅封装不修改逻辑）
# =============================================================
class MetalsLink:
    """
    贵金属联动分析类（和导入语句完全匹配）
    100%复用你的原始贵金属联动计算逻辑
    """
    def __init__(self):
        # 初始化无额外逻辑，仅标记模块加载
        self.module_name = "贵金属联动分析模块"

    # 主引擎调用的核心方法：计算贵金属联动总评分
    def calculate_link_score(self, link_data):
        """
        封装你的calc_precious_metals_score函数，适配主引擎调用
        :param link_data: 字典，包含所有需要的参数：
                - gold_now/gold_1m/gold_5m
                - copper_now/copper_1m/copper_5m
                - etf_now/etf_prev（可选）
        :return: 贵金属联动总评分 + 子模块评分详情
        """
        try:
            # 从字典提取参数（兼容缺失值）
            gold_now = link_data.get("gold_now", 0.0)
            gold_1m = link_data.get("gold_1m", 0.0)
            gold_5m = link_data.get("gold_5m", 0.0)
            copper_now = link_data.get("copper_now", 0.0)
            copper_1m = link_data.get("copper_1m", 0.0)
            copper_5m = link_data.get("copper_5m", 0.0)
            etf_now = link_data.get("etf_now")
            etf_prev = link_data.get("etf_prev")

            # 调用你的原始总函数
            total_score = calc_precious_metals_score(
                gold_now=gold_now, gold_1m=gold_1m, gold_5m=gold_5m,
                copper_now=copper_now, copper_1m=copper_1m, copper_5m=copper_5m,
                etf_now=etf_now, etf_prev=etf_prev
            )

            # 补充子模块评分（方便主引擎复盘）
            gold_sub_score = calc_gold_link_score(gold_now, gold_1m, gold_5m)
            copper_sub_score = calc_copper_score(copper_now, copper_1m, copper_5m)
            etf_sub_score = calc_etf_flow_score(etf_now, etf_prev) if (etf_now and etf_prev) else 0.0

            return {
                "total_link_score": round(total_score, 6),
                "gold_score": round(gold_sub_score, 6),
                "copper_score": round(copper_sub_score, 6),
                "etf_score": round(etf_sub_score, 6),
                "direction": "多头" if total_score > 0 else "空头" if total_score < 0 else "中性"
            }
        except Exception as e:
            # 容错：返回默认值，避免主引擎崩溃
            print(f"计算贵金属联动评分出错：{e}")
            return {
                "total_link_score": 0.0,
                "gold_score": 0.0,
                "copper_score": 0.0,
                "etf_score": 0.0,
                "direction": "中性"
            }

    # 兼容通用的analyze方法（主引擎可能调用）
    def analyze(self, link_data):
        return self.calculate_link_score(link_data)

# =============================================================
# 测试代码（验证导入和调用）
# =============================================================
if __name__ == "__main__":
    # 验证类可正常导入和实例化
    link_analyzer = MetalsLink()
    print(f"类导入成功：{link_analyzer.module_name}")

    # 模拟测试数据
    test_data = {
        "gold_now": 2350.5,
        "gold_1m": 2350.0,
        "gold_5m": 2349.8,
        "copper_now": 4.65,
        "copper_1m": 4.66,
        "copper_5m": 4.67,
        "etf_now": 1005.0,
        "etf_prev": 1000.0
    }

    # 验证方法调用
    result = link_analyzer.calculate_link_score(test_data)
    print("\n贵金属联动分析结果：")
    print(f"总评分：{result['total_link_score']}")
    print(f"黄金子评分：{result['gold_score']}")
    print(f"铜价子评分：{result['copper_score']}")
    print(f"ETF子评分：{result['etf_score']}")
    print(f"整体方向：{result['direction']}")