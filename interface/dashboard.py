# ===============================
# dashboard.py（信息面板模块🔥）
# 实时展示：
# - 当前价格 / K线
# - 趋势指标
# - 主力行为
# - 盘口结构
# - 宏观评分
# - 决策信号
# ===============================

import time
from utils.logger import get_logger

log = get_logger("dashboard")


class Dashboard:

    def __init__(self, refresh_interval=2):
        """
        初始化信息面板
        refresh_interval: 刷新周期（秒）
        """
        self.refresh_interval = refresh_interval
        self.data = {}  # 存储各模块数据

    # -------------------------------
    # 更新数据接口
    # -------------------------------
    def update(self, key, value):
        """
        key: 数据来源标识，如 'trend' / 'micro' / 'macro' / 'decision'
        value: 对应数据
        """
        self.data[key] = value

    # -------------------------------
    # 渲染面板
    # -------------------------------
    def render(self):
        """
        控制台渲染信息
        """
        try:
            print("\n" + "="*60)
            print("🔥 量化交易系统 Dashboard 🔥")
            print("="*60)

            # 当前价格
            price = self.data.get('tech', {}).get('price', 'N/A')
            print(f"当前价格: {price}")

            # 趋势
            trend = self.data.get('trend', {}).get('trend', 'N/A')
            alignment = self.data.get('trend', {}).get('alignment', 'N/A')
            print(f"趋势: {trend} | 对齐方向: {alignment}")

            # 主力行为
            orderflow = self.data.get('orderflow', 'N/A')
            print(f"主力行为: {orderflow}")

            # 盘口结构
            micro = self.data.get('micro', {})
            print(f"盘口结构: {micro}")

            # 宏观评分
            macro = self.data.get('macro', 'N/A')
            print(f"宏观方向: {macro}")

            # 最终决策
            decision = self.data.get('decision', {}).get('decision', 'HOLD')
            confidence = self.data.get('decision', {}).get('confidence', 'N/A')
            print(f"最终决策: {decision} | 置信度: {confidence}")

            print("="*60 + "\n")

        except Exception as e:
            log.warning(f"Dashboard 渲染失败: {e}")

    # -------------------------------
    # 循环展示（可多线程运行）
    # -------------------------------
    def start(self):
        """
        循环刷新信息面板
        """
        while True:
            self.render()
            time.sleep(self.refresh_interval)