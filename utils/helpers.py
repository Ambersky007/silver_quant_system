# ===============================
# helpers.py
# 通用工具函数库（318系统基础模块🔥）
# ===============================

import time
# 👉 时间相关（时间戳 / 延迟等）

from datetime import datetime
# 👉 时间格式转换

import math


# 👉 数学计算（如绝对值等）


# ===============================
# ⏱ 时间工具
# ===============================

def get_timestamp():
    """
    获取当前时间戳（秒）

    返回：
        int 时间戳（秒级）
    """
    return int(time.time())
    # 👉 返回当前Unix时间戳（秒）


def get_datetime_str():
    """
    获取当前时间字符串

    返回：
        str 格式化时间
    """
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # 👉 返回形如：2026-03-18 12:00:00


def sleep_seconds(seconds):
    """
    安全sleep（防止负数报错）

    参数：
        seconds: 睡眠秒数
    """
    if seconds > 0:
        time.sleep(seconds)
        # 👉 只有大于0才sleep，避免异常


# ===============================
# 📊 价格 & 涨跌幅计算
# ===============================

def calc_return(current_price, past_price):
    """
    计算涨跌幅（百分比）

    参数：
        current_price: 当前价格
        past_price: 过去价格

    返回：
        float 涨跌幅（如0.01=+1%）
    """
    if past_price == 0:
        return 0
        # 👉 防止除0错误

    return (current_price - past_price) / past_price
    # 👉 标准收益率计算


def calc_abs_change(current_price, past_price):
    """
    计算绝对价格变化

    返回：
        float 价格差
    """
    return current_price - past_price
    # 👉 当前价 - 过去价


def calc_volatility(price_list):
    """
    计算简单波动率（标准差）

    参数：
        price_list: 价格列表

    返回：
        float 波动率
    """
    if len(price_list) < 2:
        return 0
        # 👉 数据不足无法计算

    mean_price = sum(price_list) / len(price_list)
    # 👉 计算平均价格

    variance = sum((p - mean_price) ** 2 for p in price_list) / len(price_list)
    # 👉 方差

    return math.sqrt(variance)
    # 👉 标准差（波动率）


# ===============================
# 📈 信号判断工具（核心🔥）
# ===============================

def is_breakout(current_price, high, low):
    """
    判断是否突破

    参数：
        current_price: 当前价格
        high: 区间最高
        low: 区间最低

    返回：
        str "UP" / "DOWN" / None
    """
    if current_price > high:
        return "UP"
        # 👉 向上突破

    elif current_price < low:
        return "DOWN"
        # 👉 向下突破

    return None
    # 👉 未突破


def is_strong_move(change, threshold):
    """
    判断是否强波动

    参数：
        change: 涨跌幅
        threshold: 阈值

    返回：
        bool
    """
    return abs(change) >= threshold
    # 👉 绝对值判断（不分方向）


# ===============================
# 🧠 主力行为辅助判断（配合strategy🔥）
# ===============================

def detect_accumulation(volume_list, threshold):
    """
    判断是否存在持续放量（主力吸筹）

    参数：
        volume_list: 成交量列表
        threshold: 放量阈值

    返回：
        bool
    """
    if not volume_list:
        return False
        # 👉 空数据直接返回

    avg_volume = sum(volume_list) / len(volume_list)
    # 👉 平均成交量

    for v in volume_list:
        if v < avg_volume * threshold:
            return False
            # 👉 只要有一个不达标，就不是持续吸筹

    return True
    # 👉 全部放量 → 吸筹成立


# ===============================
# 💰 仓位/风险辅助
# ===============================

def calc_position_size(balance, ratio):
    """
    计算仓位大小

    参数：
        balance: 账户余额
        ratio: 使用比例

    返回：
        float 仓位金额
    """
    return balance * ratio
    # 👉 按比例计算仓位


def clamp(value, min_value, max_value):
    """
    限制数值范围

    参数：
        value: 输入值
        min_value: 最小值
        max_value: 最大值

    返回：
        float 限制后的值
    """
    return max(min_value, min(value, max_value))
    # 👉 限制在区间内


# ===============================
# 📦 数据安全处理
# ===============================

def safe_float(value):
    """
    安全转换为float

    参数：
        value: 输入

    返回：
        float
    """
    try:
        return float(value)
    except:
        return 0.0
        # 👉 转换失败返回0


def safe_div(a, b):
    """
    安全除法

    返回：
        float
    """
    if b == 0:
        return 0
    return a / b
    # 👉 防止除0


# ===============================
# 🧪 测试（可删除）
# ===============================
if __name__ == "__main__":
    print(get_timestamp())
    # 👉 打印时间戳

    print(get_datetime_str())
    # 👉 打印时间字符串

    print(calc_return(105, 100))
    # 👉 输出0.05（5%）

    print(is_breakout(110, 108, 95))
    # 👉 UP