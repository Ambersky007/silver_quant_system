# ===============================
# notifier.py（通知模块🔥）
# 支持：
# 1️⃣ 日志 + 控制台输出
# 2️⃣ 语音播报（实时）
# 3️⃣ 可拓展消息推送（Telegram/微信/Email）
# ===============================

import pyttsx3
import platform
import time
from utils.logger import get_logger

log = get_logger("notifier")

# ===============================
# 🔊 语音播报类
# ===============================
class VoiceNotifier:

    def __init__(self, rate=180, volume=1.0, voice=None):
        """
        初始化语音引擎
        """
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', rate)  # 语速
        self.engine.setProperty('volume', volume)  # 音量 0~1

        # 设置声音
        voices = self.engine.getProperty('voices')
        if voice:
            self.engine.setProperty('voice', voice)
        else:
            # 默认选择系统首个声音
            self.engine.setProperty('voice', voices[0].id)

    def say(self, text):
        """
        语音播报
        """
        try:
            log.info(f"[Voice] {text}")
            self.engine.say(text)
            self.engine.runAndWait()
        except Exception as e:
            log.warning(f"语音播报失败: {e}")


# ===============================
# 🔔 通知模块主类
# ===============================
class Notifier:

    def __init__(self, enable_voice=True):
        """
        初始化通知模块
        """
        self.voice_enabled = enable_voice
        if self.voice_enabled:
            self.voice = VoiceNotifier()

    # -------------------------------
    # 发送交易信号通知
    # -------------------------------
    def send_trade_signal(self, signal):
        """
        signal: dict
        {
            decision: BUY / SELL / HOLD
            price: 当前价格
            confidence: 信心分数
            stop_loss: 止损
            take_profit: 止盈
            macro: 宏观方向
        }
        """
        try:
            msg = (
                f"交易信号: {signal['decision']}\n"
                f"价格: {signal['price']}\n"
                f"置信度: {signal['confidence']}\n"
                f"止损: {signal['stop_loss']}\n"
                f"止盈: {signal['take_profit']}\n"
                f"宏观方向: {signal['macro']}"
            )

            # 控制台打印
            log.info(msg)

            # 语音播报
            if self.voice_enabled and signal['decision'] != "HOLD":
                self.voice.say(f"交易信号 {signal['decision']}")

            # TODO: 扩展消息推送（Telegram / 微信 / Email）
            # self.push_message(msg)

        except Exception as e:
            log.warning(f"发送交易信号失败: {e}")

    # -------------------------------
    # 推送消息占位（可拓展）
    # -------------------------------
    def push_message(self, msg):
        """
        这里可以集成 Telegram / WeChat / Email
        """
        try:
            # 示例占位
            log.info(f"推送消息: {msg}")
        except Exception as e:
            log.warning(f"消息推送失败: {e}")

    # -------------------------------
    # 普通通知
    # -------------------------------
    def send_info(self, msg):
        """
        普通信息通知
        """
        log.info(msg)
        if self.voice_enabled:
            self.voice.say(msg)