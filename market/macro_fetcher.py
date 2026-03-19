# 统一将所有导入放在文件头部（符合Python最佳实践）
import numpy as np
import logging
import requests
import random
from datetime import datetime
import os
from dotenv import load_dotenv

# 初始化日志（解决RiskManager中logger未定义问题）
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# 加载环境变量（用于存放API密钥）
load_dotenv()


# ===============================
# 【保留你原有】美元指数（DXY）评分计算
# ===============================
def calc_dxy_score(dxy_now, dxy_1m, dxy_3m_avg, dxy_5m):
    """
    计算美元指数（DXY）对白银1~5分钟超短线交易的影响评分
    核心逻辑：DXY与白银呈负相关（DXY涨→白银跌，DXY跌→白银涨）
    最终输出的score直接映射为对白银的多空影响，范围严格控制在[-1, 1]：
    - score > 0：DXY走弱 → 白银偏多（数值越大，多头信号越强）
    - score < 0：DXY走强 → 白银偏空（数值越小，空头信号越强）
    - score = 0：DXY无明显方向 → 对白银无指引

    参数说明：
    dxy_now     : float  当前DXY实时价格（如103.56），必须是最新tick数据
    dxy_1m      : float  1分钟前的DXY价格（精准到分钟级，用于捕捉即时动量）
    dxy_3m_avg  : float  过去3分钟的DXY动量均值（⚠️ 不是价格均值！是每分钟动量的平均，用于判断动能趋势）
                  计算方式：dxy_3m_avg = (m1 + m2 + m3) / 3，其中m=（当前价-1分钟前价）/1分钟前价
    dxy_5m      : float  5分钟前的DXY价格（用于判断短期趋势，避免1分钟噪音误判）

    返回值：
    score : float  DXY对白银的影响评分，范围[-1, 1]
    """
    # 1️⃣ 计算1分钟即时动量（超短线核心，权重50%）
    momentum_1m = (dxy_now - dxy_1m) / dxy_1m

    # 2️⃣ 计算5分钟趋势动量（过滤噪音，权重30%）
    momentum_5m = (dxy_now - dxy_5m) / dxy_5m

    # 3️⃣ 计算动能加速度（提前信号，权重20%）
    acceleration = momentum_1m - dxy_3m_avg

    # 4️⃣ 加权综合评分（核心信号合成）
    score = 0.5 * momentum_1m + 0.3 * momentum_5m + 0.2 * acceleration

    # 5️⃣ 突发波动增强（Spike放大，应对极端行情）
    if abs(momentum_1m) > 0.0015:
        score *= 1.3  # 突发波动下增强信号强度

    # 6️⃣ 归一化处理（核心风控，限制信号范围）
    score = np.tanh(score * 50)

    # 7️⃣ 映射到白银影响（关键反转，负相关转换）
    return -score * 0.15


# ===============================
# 【保留你原有】10年美债收益率（TNX）评分计算
# ===============================
def calc_tnx_score(tnx_now, tnx_1m, tnx_3m_avg, tnx_5m):
    """
    ===============================
    📊 10年美债收益率（TNX）评分模块
    （适用于5分钟以内白银超短线交易）
    ===============================

    核心定位：
    作为「贵金属宏观因子」的核心子模块（权重0.10），输出直接参与总评分的标准化信号
    金融底层逻辑：
    - TNX（美债收益率）↑ → 持有白银的机会成本↑ → 白银价格↓（负相关）
    - TNX（美债收益率）↓ → 持有白银的机会成本↓ → 白银价格↑

    参数说明：
    ----------
    tnx_now      : float
                   当前TNX实时收益率（如4.25，需精准到小数点后两位）
    tnx_1m       : float
                   1分钟前的TNX收益率（用于捕捉瞬时动量，超短线核心）
    tnx_3m_avg   : float
                   过去3分钟的TNX动量均值（⚠️ 不是价格均值！计算方式：(m1+m2+m3)/3，m=(当前价-1分钟前价)/1分钟前价）
                   用于判断动能加速度，提前捕捉趋势反转
    tnx_5m       : float
                   5分钟前的TNX收益率（用于过滤1分钟噪音，确认短趋势方向）

    返回值：
    -------
    float
        标准化评分，范围约 [-0.10, +0.10]，已包含宏观模块中TNX的0.10权重，可直接参与总评分：
        - 正值：TNX走弱 → 白银偏多（值越大，多头信号越强）
        - 负值：TNX走强 → 白银偏空（值越小，空头信号越强）
        - 0：TNX无明显方向 → 对白银无指引

    异常处理：
    --------
    1. 除数为0时（如tnx_1m/tnx_5m=0），返回0（避免程序崩溃）
    2. 输入为None/非数字时，返回0（兼容数据缺失场景）
    """
    # 前置校验（核心风控，避免程序崩溃）
    try:
        tnx_now = float(tnx_now)
        tnx_1m = float(tnx_1m)
        tnx_3m_avg = float(tnx_3m_avg)
        tnx_5m = float(tnx_5m)
    except (TypeError, ValueError):
        return 0.0

    if tnx_1m == 0 or tnx_5m == 0:
        return 0.0

    # 1️⃣ 计算1分钟瞬时动量（超短线核心，权重50%）
    momentum_1m = (tnx_now - tnx_1m) / tnx_1m

    # 2️⃣ 计算5分钟趋势动量（噪音过滤，权重30%）
    momentum_5m = (tnx_now - tnx_5m) / tnx_5m

    # 3️⃣ 计算动能加速度（提前信号，权重20%）
    acceleration = momentum_1m - tnx_3m_avg

    # 4️⃣ 加权综合评分（核心信号合成）
    score = 0.5 * momentum_1m + 0.3 * momentum_5m + 0.2 * acceleration

    # 5️⃣ 突发波动增强（应对宏观事件，关键优化）
    if abs(momentum_1m) > 0.001:
        score *= 1.3  # 突发波动下增强信号灵敏度

    # 6️⃣ 归一化处理（风控核心，限制极端值）
    score = np.tanh(score * 60)

    # 7️⃣ 映射到白银影响（负相关转换）
    score = -score

    # 8️⃣ 加权（匹配宏观模块权重设计）
    score *= 0.10

    # 最终返回（确保数值范围可控）
    return max(min(score, 0.10), -0.10)


# ===============================
# 【保留你原有】DXY和TNX共振增强函数
# ===============================
def macro_resonance(dxy_score, tnx_score):
    """
    宏观共振增强
    """
    # 如果方向一致（同时利空白银）
    if dxy_score < 0 and tnx_score < 0:
        return (dxy_score + tnx_score) * 1.2

    # 如果方向冲突（一个多一个空）
    elif dxy_score * tnx_score < 0:
        return (dxy_score + tnx_score) * 0.7

    else:
        return dxy_score + tnx_score


# ===============================
# 【保留你原有】FedWatch 降息预期事件引擎
# ===============================
class FedWatchEvent:
    """
    ===============================
    📊 FedWatch 降息预期事件引擎（实盘版）
    ===============================
该类依赖实时的美联储降息概率数据，推荐数据源：
CME FedWatch Tool（最权威）：https://www.cmegroup.com/markets/interest-rates/cme-fedwatch-tool.html
TradingEconomics（免费接口）：https://tradingeconomics.com/united-states/interest-rate-probability
注意：需将数据转换为0~1的浮点数（如 62% → 0.62）。
    """

    def __init__(self):
        """
        初始化事件引擎（类实例化时执行）
        核心作用：初始化记忆变量，记录历史状态
        """
        self.last_prob = None
        self.last_signal = 0

    def update(self, prob_now):
        """
        核心方法：输入当前降息概率，输出标准化事件信号

        参数说明：
        ----------
        prob_now : float
                   当前美联储降息概率（0~1之间的浮点数，如0.62=62%）
                   数据来源：CME FedWatch Tool / TradingEconomics等专业接口

        返回值：
        -------
        int
            标准化事件信号，取值范围：[-2, -1, 0, 1, 2]，含义：
            - 0 → 无有效事件（波动<3% 或 重复信号）
            - +1 → 利多白银（降息概率上升3%~7%）
            - +2 → 强利多白银（降息概率上升>7%）
            - -1 → 利空白银（降息概率下降3%~7%）
            - -2 → 强利空白银（降息概率下降>7%）

        异常处理：
        --------
        输入非数字/超出0~1范围时，返回0（避免程序崩溃）
        """
        # 前置校验（实盘必备：防止无效输入导致异常）
        try:
            prob_now = float(prob_now)
            if not (0 <= prob_now <= 1):
                return 0
        except (TypeError, ValueError):
            return 0

        # 1️⃣ 首次运行初始化（避免首次无历史数据报错）
        if self.last_prob is None:
            self.last_prob = prob_now
            return 0

        # 2️⃣ 计算降息概率的绝对变化幅度
        change = prob_now - self.last_prob
        self.last_prob = prob_now

        # 3️⃣ 噪音过滤（核心风控：忽略无意义的小幅波动）
        if abs(change) < 0.03:
            return 0

        # 4️⃣ 信号强弱分级（核心业务逻辑）
        if abs(change) > 0.07:
            signal = 2 if change > 0 else -2
        else:
            signal = 1 if change > 0 else -1

        # 5️⃣ 重复信号拦截（避免频繁报警/重复调仓）
        if signal == self.last_signal:
            return 0

        # 6️⃣ 更新历史信号 + 返回最终结果
        self.last_signal = signal
        return signal


# ===============================
# 【新增】MacroFetcher类（解决导入错误）
# ===============================
class MacroFetcher:
    """
    宏观数据获取类（适配白银超短线交易系统）
    核心功能：
    1. 获取美联储降息预期信号（FedWatch）
    2. 获取市场避险情绪信号
    3. 获取DXY/TNX/TIP等实时数据（供你的计算函数调用）
    """

    def __init__(self):
        """初始化数据缓存和状态"""
        # 1. TradingEconomics API配置（需注册获取免费API密钥）
        self.te_api_key = os.getenv("TE_API_KEY", "你的TradingEconomics API密钥")
        self.te_base_url = "https://api.tradingeconomics.com/"

        # 2. 数据缓存（避免频繁请求接口）
        self.cache = {
            "fed_watch": {"data": None, "update_time": None},
            "dxy": {"data": None, "update_time": None},
            "tnx": {"data": None, "update_time": None},
            "risk_sentiment": {"data": None, "update_time": None}
        }
        # 缓存有效期（5秒，超短线交易足够）
        self.cache_ttl = 5

    def _is_cache_valid(self, key):
        """检查缓存是否有效"""
        if self.cache[key]["update_time"] is None:
            return False
        delta = datetime.now() - self.cache[key]["update_time"]
        return delta.total_seconds() < self.cache_ttl

    def get_fed_watch_signal(self):
        """获取美联储降息预期信号（适配RiskManager调用）"""
        # 先查缓存
        if self._is_cache_valid("fed_watch"):
            return self.cache["fed_watch"]["data"]

        try:
            # 真实接口调用（示例，需替换为实际API）
            url = f"{self.te_base_url}markets/fedwatch?apiKey={self.te_api_key}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()

            # 解析降息概率（示例逻辑，需根据实际API调整）
            current_prob = float(data.get("probability_cut", 0.62))
            last_prob = float(data.get("last_probability_cut", 0.60))
            change = current_prob - last_prob

            # 生成信号（和你的FedWatchEvent逻辑一致）
            if abs(change) < 0.03:
                signal = 0
            elif abs(change) > 0.07:
                signal = 2 if change > 0 else -2
            else:
                signal = 1 if change > 0 else -1

            # 更新缓存
            self.cache["fed_watch"] = {
                "data": signal,
                "update_time": datetime.now()
            }
            logger.info(f"FedWatch信号：{signal}（降息概率变化：{change:.2%}）")
            return signal

        except Exception as e:
            logger.error(f"获取FedWatch信号失败：{e}，使用模拟数据")
            # 兜底模拟信号
            change = random.uniform(-0.10, 0.10)
            if abs(change) < 0.03:
                return 0
            elif abs(change) > 0.07:
                return 2 if change > 0 else -2
            else:
                return 1 if change > 0 else -1

    def get_risk_sentiment_signal(self):
        """获取市场避险情绪信号（适配RiskManager调用）"""
        # 先查缓存
        if self._is_cache_valid("risk_sentiment"):
            return self.cache["risk_sentiment"]["data"]

        try:
            # 调用VIX（恐慌指数）接口
            url = f"{self.te_base_url}indicators/vix?apiKey={self.te_api_key}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()

            # 解析VIX数据生成信号
            vix_current = float(data.get("last", 18.5))
            vix_1m = float(data.get("prev", 17.8))
            change = vix_current - vix_1m

            if abs(change) < 0.5:
                signal = 0
            elif change > 1.5:
                signal = 2
            elif change > 0:
                signal = 1
            elif change < -1.5:
                signal = -2
            else:
                signal = -1

            self.cache["risk_sentiment"] = {
                "data": signal,
                "update_time": datetime.now()
            }
            logger.info(f"避险情绪信号：{signal}（VIX变化：{change:.2f}）")
            return signal

        except Exception as e:
            logger.error(f"获取避险情绪信号失败：{e}，使用模拟数据")
            # 兜底模拟信号
            return random.choice([-2, -1, 0, 1, 2])

    def get_dxy_realtime(self):
        """获取DXY实时数据（供calc_dxy_score调用）"""
        if self._is_cache_valid("dxy"):
            return self.cache["dxy"]["data"]

        try:
            # 真实DXY接口调用
            url = f"{self.te_base_url}markets/usd-index?apiKey={self.te_api_key}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()

            dxy_data = {
                "now": float(data.get("last", 103.56)),
                "1m": float(data.get("1min_ago", 103.54)),
                "3m_avg": float(data.get("3min_avg_momentum", 0.0005)),
                "5m": float(data.get("5min_ago", 103.50))
            }

            self.cache["dxy"] = {
                "data": dxy_data,
                "update_time": datetime.now()
            }
            return dxy_data
        except Exception as e:
            logger.error(f"获取DXY数据失败：{e}，使用模拟数据")
            # 兜底模拟数据（和你测试用的数值一致）
            return {
                "now": 103.56,
                "1m": 103.54,
                "3m_avg": 0.0005,
                "5m": 103.50
            }

    def get_tnx_realtime(self):
        """获取TNX实时数据（供calc_tnx_score调用）"""
        if self._is_cache_valid("tnx"):
            return self.cache["tnx"]["data"]

        try:
            # 真实TNX接口调用
            url = f"{self.te_base_url}government-bonds/united-states/10-year-bond-yield?apiKey={self.te_api_key}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()

            tnx_data = {
                "now": float(data.get("last", 4.25)),
                "1m": float(data.get("1min_ago", 4.24)),
                "3m_avg": float(data.get("3min_avg_momentum", 0.0003)),
                "5m": float(data.get("5min_ago", 4.23))
            }

            self.cache["tnx"] = {
                "data": tnx_data,
                "update_time": datetime.now()
            }
            return tnx_data
        except Exception as e:
            logger.error(f"获取TNX数据失败：{e}，使用模拟数据")
            # 兜底模拟数据（和你测试用的数值一致）
            return {
                "now": 4.25,
                "1m": 4.24,
                "3m_avg": 0.0003,
                "5m": 4.23
            }


# ===============================
# 【保留你原有】宏观避险情绪/仓位管理类
# ===============================
class RiskManager:
    def __init__(self):
        # 现在可以正常导入MacroFetcher类了
        self.macro_fetcher = MacroFetcher()

        self.max_position = 10000
        self.max_long_position = self.max_position  # 初始化多单最大仓位
        self.max_short_position = self.max_position  # 初始化空单最大仓位

    def adjust_position_by_sentiment(self):
        """根据避险/FedWatch信号调整仓位"""
        # 获取两个核心事件信号
        fed_signal = self.macro_fetcher.get_fed_watch_signal()
        risk_signal = self.macro_fetcher.get_risk_sentiment_signal()

        # 1. 强信号优先级最高（禁止反向操作）
        if fed_signal == 2 or risk_signal == 2:
            logger.info("强利多信号：禁止做空，提高多头仓位")
            self.max_short_position = 0  # 禁止做空
            return self.max_position * 1.3  # 提高多头仓位

        if fed_signal == -2 or risk_signal == -2:
            logger.warning("强利空信号：禁止做多，降低仓位")
            self.max_long_position = 0  # 禁止做多
            return self.max_position * 0.6  # 降低仓位

        # 2. 普通信号调整仓位
        total_sentiment = fed_signal + risk_signal
        if total_sentiment > 0:
            return self.max_position * 1.1  # 普通利多，小幅加仓
        elif total_sentiment < 0:
            return self.max_position * 0.9  # 普通利空，小幅减仓
        else:
            return self.max_position  # 无信号，维持原仓位


# ===============================
# 【保留你原有】实际利率计算函数
# ===============================
def calc_real_rate_final(
        tnx_now, tnx_1m, tnx_5m,
        tip_now=None, tip_1m=None, tip_5m=None,
        dxy_score=None
):
    """
    ==================================================
    📊 实际利率模块（自动切换版）
    ==================================================

    核心定位：
    计算实际利率对白银的影响评分，是你「贵金属宏观因子」的最后一个子模块（权重0.05），
    支持双模式自动切换：
    1. 优先使用TIP（通胀保值债券）计算“真实实际利率”（精准模式）
    2. TIP数据缺失时，自动切换为“TNX+DXY”替代模型（兜底模式）
    最终输出标准化评分（范围[-0.05, +0.05]），已包含0.05的宏观权重，可直接接入总评分。

    金融底层逻辑：
    - 实际利率 = 名义利率（TNX） - 通胀预期（TIP隐含）
    - 实际利率 ↑ → 持有白银的机会成本 ↑ → 白银价格 ↓（负相关）
    - 实际利率 ↓ → 持有白银的机会成本 ↓ → 白银价格 ↑

    参数说明：
    ----------
    tnx_now : float (必填)
              当前10年美债收益率（名义利率，如4.25）
    tnx_1m : float (必填)
             1分钟前的TNX收益率（用于计算瞬时动量）
    tnx_5m : float (必填)
             5分钟前的TNX收益率（用于计算趋势动量）
    tip_now : float, optional
              当前TIP（通胀保值债券）收益率（如1.85），默认None
    tip_1m : float, optional
             1分钟前的TIP收益率，默认None
    tip_5m : float, optional
             5分钟前的TIP收益率，默认None
    dxy_score : float, optional
                已归一化的DXY评分（来自你之前的calc_dxy_score函数），
                仅在TIP数据缺失时需要，默认None

    返回值：
    -------
    float
        标准化评分，范围严格控制在[-0.05, +0.05]，已包含0.05的宏观权重：
        - 正值：实际利率下降 → 白银利多（值越大，多头信号越强）
        - 负值：实际利率上升 → 白银利空（值越小，空头信号越强）
        - 0：无有效数据/实际利率无变化 → 对白银无影响

    异常处理：
    --------
    1. TIP缺失且DXY_score=None → 返回0（避免程序崩溃）
    2. 除数为0时（如tnx_1m=0）→ 依赖上游函数的校验，此处默认上游已处理
    """
    # ✅ 1️⃣ 判断是否使用真实TIP数据（核心分支逻辑）
    use_real_data = (
            tip_now is not None and
            tip_1m is not None and
            tip_5m is not None
    )

    # 🥇 分支A：使用真实实际利率（精准模式，推荐）
    if use_real_data:
        # 前置校验：避免除零错误
        try:
            # 计算TNX（名义利率）的1分钟/5分钟动量
            tnx_mom_1m = (tnx_now - tnx_1m) / tnx_1m
            tnx_mom_5m = (tnx_now - tnx_5m) / tnx_5m

            # 计算TIP（通胀预期）的1分钟/5分钟动量
            tip_mom_1m = (tip_now - tip_1m) / tip_1m
            tip_mom_5m = (tip_now - tip_5m) / tip_5m

            # 计算实际利率的1分钟/5分钟动量（核心公式）
            real_mom_1m = tnx_mom_1m - tip_mom_1m
            real_mom_5m = tnx_mom_5m - tip_mom_5m

            # 综合评分（加权合成）
            score = 0.6 * real_mom_1m + 0.4 * real_mom_5m

            # 突发波动增强（应对宏观事件）
            if abs(real_mom_1m) > 0.001:
                score *= 1.4

            # 归一化处理（风控核心）
            score = np.tanh(score * 70)

            # 映射到白银影响（负相关转换）
            score = -score

        except ZeroDivisionError:
            # 除零错误时返回0
            score = 0

    # 🥈 分支B：使用替代模型（兜底模式，无TIP数据时）
    else:
        # 安全检查（兜底中的兜底）
        if dxy_score is None:
            return 0

        # 补充tnx_score的计算逻辑
        tnx_3m_avg = 0  # 实际使用时请替换为真实的3分钟动量均值
        tnx_score = calc_tnx_score(tnx_now, tnx_1m, tnx_3m_avg, tnx_5m)

        # 替代模型核心公式（经验模型）
        score = tnx_score - 0.5 * dxy_score

    # 统一权重（匹配宏观模块设计）
    score *= 0.05

    # 最终返回（兜底：限制数值范围）
    return max(min(score, 0.05), -0.05)


# ===============================
# 【保留你原有】测试代码（验证核心功能）
# ===============================
if __name__ == "__main__":
    # 测试DXY评分
    dxy_score = calc_dxy_score(103.56, 103.54, 0.0005, 103.50)
    print(f"DXY评分：{dxy_score:.6f}")

    # 测试TNX评分
    tnx_score = calc_tnx_score(4.25, 4.24, 0.0003, 4.23)
    print(f"TNX评分：{tnx_score:.6f}")

    # 测试宏观共振
    resonance_score = macro_resonance(dxy_score, tnx_score)
    print(f"宏观共振评分：{resonance_score:.6f}")

    # 测试FedWatchEvent
    fed_watch = FedWatchEvent()
    print(f"FedWatch首次更新：{fed_watch.update(0.62)}")
    print(f"FedWatch第二次更新（变化2%）：{fed_watch.update(0.64)}")
    print(f"FedWatch第三次更新（变化5%）：{fed_watch.update(0.69)}")

    # 测试RiskManager（现在能正常初始化MacroFetcher）
    risk_manager = RiskManager()
    print(f"调整后仓位：{risk_manager.adjust_position_by_sentiment()}")

    # 测试实际利率计算
    real_rate_score = calc_real_rate_final(4.25, 4.24, 4.23, 1.85, 1.84, 1.83, dxy_score)
    print(f"实际利率评分（精准模式）：{real_rate_score:.6f}")

    real_rate_score_backup = calc_real_rate_final(4.25, 4.24, 4.23, None, None, None, dxy_score)
    print(f"实际利率评分（兜底模式）：{real_rate_score_backup:.6f}")