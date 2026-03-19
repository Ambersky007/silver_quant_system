# ===============================
# 🚀 Trade Manager（终极优化版）
# 核心定位：交易全生命周期管理，包含前置风控、仓位管理、止损止盈、风控状态更新
# 设计目标：通过严格的风控规则控制回撤，通过智能出场规则放大盈利
# ===============================

class TradeManager:
    def __init__(self):
        """初始化交易管理系统状态（风控核心变量）"""
        # 连续亏损次数：用于触发连亏保护（避免情绪化加仓）
        self.consecutive_losses = 0

        # 当日累计盈亏：用于控制单日最大亏损（避免单日大幅回撤）
        self.daily_loss = 0

        # 交易模式：NORMAL（正常交易）/ SIMULATION（模拟交易，连亏后触发）
        self.mode = "NORMAL"

        # 当前交易最大盈利：用于移动止盈计算（记录单笔交易的最高盈利）
        self.max_profit = 0

    # ===============================
    # 📊 是否允许交易（前置风控：入场前最后一道过滤）
    # ===============================
    def allow_trade(self, atr_now, atr_mean, balance):
        """
        前置风控核心：过滤掉高风险/无交易价值的行情，避免无效交易
        参数：
        atr_now: 当前ATR值（衡量即时波动）
        atr_mean: ATR均值（近期平均波动，用于判断波动是否异常）
        balance: 账户总资金（用于计算单日亏损阈值）
        返回：(是否允许交易, 原因说明) → (True/False, "原因")
        """

        # ❌ 风控规则1：波动太低（震荡行情）→ 不交易
        # 逻辑：ATR<0.8倍均值 → 市场无趋势，交易胜率低，避免频繁止损
        if atr_now < 0.8 * atr_mean:
            return False, "ATR过低（震荡）"

        # ❌ 风控规则2：波动异常（极端行情）→ 不交易
        # 逻辑：ATR>3倍均值 → 黑天鹅/突发行情，滑点风险极高，禁止入场
        if atr_now > 3 * atr_mean:
            return False, "ATR异常（极端行情）"

        # ❌ 风控规则3：当日亏损超限 → 不交易
        # 逻辑：单日亏损超过总资金5% → 强制停止交易，避免单日大幅回撤
        if self.daily_loss < -0.05 * balance:
            return False, "当日亏损超限"

        # ❌ 风控规则4：连续亏损保护 → 不交易
        # 逻辑：连续亏损≥3次 → 系统可能失效/行情风格切换，暂停交易
        if self.consecutive_losses >= 3:
            return False, "连续亏损保护"

        # ✅ 所有风控规则通过 → 允许交易
        return True, "允许交易"

    # ===============================
    # 📊 动态仓位管理（根据信号强度调整仓位/杠杆，风控+收益平衡）
    # ===============================
    def calc_position(self, score, direction):
        """
        动态仓位核心：信号越强，仓位/杠杆越高；信号越弱，仓位/杠杆越低
        参数：
        score: 总交易信号评分（0~1，越高信号越强）
        direction: 交易方向（多/空）
        返回：仓位配置字典 → {"direction":多/空, "leverage":杠杆倍数, "position":仓位比例}
        """

        # 强信号（评分>0.8）：高杠杆+高仓位（最大化盈利）
        if score > 0.8:
            return {"direction": direction, "leverage": 5, "position": 0.8}

        # 中信号（评分>0.6）：中杠杆+中仓位（平衡风险收益）
        elif score > 0.6:
            return {"direction": direction, "leverage": 4, "position": 0.5}

        # 弱信号（评分≤0.6）：低杠杆+低仓位（控制风险）
        else:
            return {"direction": direction, "leverage": 3, "position": 0.3}

    # ===============================
    # 📊 ATR + 结构止损（融合止损：既防噪音又防大回撤）
    # ===============================
    def calc_stop_loss(self, entry_price, atr, swing_point, direction):
        """
        智能止损核心：取ATR止损和结构止损的极值，兼顾“防噪音”和“防大回撤”
        参数：
        entry_price: 入场价格
        atr: 当前ATR值（衡量合理波动幅度）
        swing_point: 结构拐点（支撑/压力位，技术面关键止损位）
        direction: 交易方向（多/空）
        返回：最终止损价格
        """

        # 做多止损逻辑：
        # ATR止损=入场价-1.5*ATR（过滤正常波动，避免被假止损）
        # 结构止损=支撑位（swing_point）→ 跌破支撑位说明趋势失效
        # 最终止损=两者最大值 → 既不被噪音止损，又不承受过大回撤
        if direction == "多":
            atr_stop = entry_price - 1.5 * atr
            structure_stop = swing_point
            stop = max(atr_stop, structure_stop)

        # 做空止损逻辑：
        # ATR止损=入场价+1.5*ATR
        # 结构止损=压力位（swing_point）→ 突破压力位说明趋势失效
        # 最终止损=两者最小值 → 同理
        else:
            atr_stop = entry_price + 1.5 * atr
            structure_stop = swing_point
            stop = min(atr_stop, structure_stop)

        return stop

    # ===============================
    # 📊 动态止盈（根据趋势强度调整止盈目标，趋势越强止盈越大）
    # ===============================
    def dynamic_take_profit(self, trend_score):
        """
        动态止盈核心：趋势强度决定止盈幅度，避免“早止盈”或“贪多亏损”
        参数：
        trend_score: 趋势强度评分（来自calc_trend_module的score）
        返回：止盈比例（如0.015=1.5%）
        """

        # 强趋势（score>0.08）：止盈1.5%（放大盈利，吃满趋势）
        if trend_score > 0.08:
            return 0.015   # 强趋势 → 1.5%

        # 中趋势（score>0.03）：止盈1%（平衡盈利和落袋为安）
        elif trend_score > 0.03:
            return 0.01    # 中趋势 → 1%

        # 弱趋势（score≤0.03）：止盈0.6%（快速落袋，避免趋势反转）
        else:
            return 0.006   # 弱趋势 → 0.6%

    # ===============================
    # 📊 移动止盈（核心盈利模块🔥🔥🔥：让盈利奔跑，截断回撤）
    # ===============================
    def trailing_exit(self, current_profit):
        """
        移动止盈核心逻辑：
        1. 盈利时不主动出场，让利润最大化；
        2. 仅当盈利回撤超过阈值时出场，锁定已有利润；
        3. 必须先盈利≥0.3%才触发（避免小盈利就回撤出场）
        参数：
        current_profit: 当前盈利比例（如0.01=1%）
        返回：(是否出场, 原因说明)
        """

        # 第一步：更新最大盈利（记录单笔交易的最高盈利）
        if current_profit > self.max_profit:
            self.max_profit = current_profit

        # 第二步：盈利门槛校验（必须先赚≥0.3%才触发移动止盈）
        if self.max_profit > 0.003:
            # 计算当前盈利相对于最大盈利的回撤幅度
            drawdown = self.max_profit - current_profit

            # 回撤超过0.3% → 出场，锁定剩余利润
            if drawdown > 0.003:
                return True, "移动止盈"

        # 未触发移动止盈 → 继续持有
        return False, ""

    # ===============================
    # 📊 止损判断（硬止损：防止极端情况，控制单笔最大亏损）
    # ===============================
    def should_stop_loss(self, profit_ratio):
        """
        硬止损核心：单笔亏损超过0.5%强制出场，避免单笔交易大幅亏损
        参数：
        profit_ratio: 当前盈利/亏损比例（负数为亏损）
        返回：(是否止损, 原因说明)
        """

        # 亏损超过0.5% → 强制止损
        if profit_ratio < -0.005:
            return True, "硬止损"

        # 未触发硬止损 → 继续持有
        return False, ""

    # ===============================
    # 🚀 出场决策（最关键🔥：优先级明确的出场规则）
    # ===============================
    def exit_decision(self, profit_ratio, trend_score):
        """
        出场决策核心：严格的优先级规则，先控风险，再赚利润
        优先级：1.硬止损 → 2.移动止盈 → 3.动态止盈
        参数：
        profit_ratio: 当前盈利/亏损比例
        trend_score: 趋势强度评分（用于动态止盈计算）
        返回：(是否出场, 出场原因)
        """

        # ---------------------------
        # ❗ 1. 止损（最高优先级：控制风险，避免大亏）
        # ---------------------------
        sl, msg = self.should_stop_loss(profit_ratio)
        if sl:
            return True, msg

        # ---------------------------
        # 🔥 2. 移动止盈（核心：让盈利奔跑，截断回撤）
        # ---------------------------
        trail, msg = self.trailing_exit(profit_ratio)
        if trail:
            return True, msg

        # ---------------------------
        # 🛡 3. 动态止盈（最后一道出场规则：落袋为安）
        # ---------------------------
        tp_level = self.dynamic_take_profit(trend_score)
        # 盈利达到动态止盈目标 → 出场
        if profit_ratio > tp_level:
            return True, f"动态止盈({tp_level*100:.1f}%)"

        # 未触发任何出场规则 → 继续持有
        return False, None

    # ===============================
    # 📊 交易后更新（风控核心：维护系统状态，避免连续亏损/单日大亏）
    # ===============================
    def update_after_trade(self, pnl):
        """
        交易后状态更新：核心风控机制，确保系统状态实时反映交易结果
        参数：
        pnl: 单笔交易盈亏（正数盈利，负数亏损）
        """

        # 1. 更新连续亏损次数：盈利则清零，亏损则+1
        if pnl > 0:
            self.consecutive_losses = 0  # 盈利→重置连亏
        else:
            self.consecutive_losses += 1  # 亏损→连亏+1

        # 2. 更新当日累计盈亏：用于单日亏损超限控制
        self.daily_loss += pnl

        # 3. 连亏保护：连续亏损≥3次 → 切换到模拟交易模式（暂停真实交易）
        if self.consecutive_losses >= 3:
            self.mode = "SIMULATION"

        # 4. 恢复机制：模拟模式下盈利 → 恢复正常交易模式
        if self.mode == "SIMULATION" and pnl > 0:
            self.mode = "NORMAL"

        # 5. 重置最大盈利：为下一笔交易的移动止盈做准备
        self.max_profit = 0

# --------------------------- 类使用示例（实战场景模拟） ---------------------------
if __name__ == "__main__":
    # 初始化交易管理器
    tm = TradeManager()

    # 1. 前置风控检查（模拟正常行情）
    allow, reason = tm.allow_trade(atr_now=2.0, atr_mean=2.0, balance=10000)
    print(f"是否允许交易：{allow} | 原因：{reason}")  # 预期：True | 允许交易

    # 2. 动态仓位计算（强信号）
    position = tm.calc_position(score=0.85, direction="多")
    print(f"仓位配置：{position}")  # 预期：杠杆5，仓位0.8

    # 3. 计算止损价（做多）
    sl_price = tm.calc_stop_loss(entry_price=24.5, atr=2.0, swing_point=24.0, direction="多")
    print(f"做多止损价：{sl_price}")  # 预期：max(24.5-3=21.5, 24.0) → 24.0

    # 4. 出场决策模拟（盈利1.5%，强趋势）
    exit_flag, exit_reason = tm.exit_decision(profit_ratio=0.015, trend_score=0.1)
    print(f"是否出场：{exit_flag} | 原因：{exit_reason}")  # 预期：True | 动态止盈(1.5%)

    # 5. 交易后更新（盈利）
    tm.update_after_trade(pnl=0.01)
    print(f"连续亏损次数：{tm.consecutive_losses} | 模式：{tm.mode}")  # 预期：0 | NORMAL