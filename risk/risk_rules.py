# ===============================
# risk_rules.py（风控规则🔥）
# 功能：
# - ATR过滤
# - 最大仓位
# - 宏观方向过滤
# ===============================

from utils.logger import get_logger

log = get_logger("risk_rules")

class RiskRules:

    def __init__(self):
        """
        初始化风控规则
        """
        self.max_atr = 5.0  # ATR 阈值
        self.max_position = 10

    def check(self, direction, current_position, max_position, macro_bias):
        """
        核心风控检查
        返回 True/False
        """
        try:
            # -------------------------------
            # 仓位限制
            # -------------------------------
            if abs(current_position) >= max_position:
                log.info("达到最大持仓，禁止开仓")
                return False

            # -------------------------------
            # 宏观方向限制
            # -------------------------------
            if macro_bias == 'BEARISH' and direction == 'LONG':
                log.info("宏观方向BEARISH，不允许多单")
                return False
            if macro_bias == 'BULLISH' and direction == 'SHORT':
                log.info("宏观方向BULLISH，不允许空单")
                return False

            # -------------------------------
            # ATR / 波动过滤（占位，可接入技术指标）
            # -------------------------------
            # 示例：暂时不阻止
            return True

        except Exception as e:
            log.warning(f"RiskRules check 异常: {e}")
            return False