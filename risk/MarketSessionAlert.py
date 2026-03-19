import datetime  # 处理日期和时间的核心库
import time  # 用于时间相关操作（如循环等待）
import pyttsx3  # 语音合成库，实现文字转语音播报


class MarketSessionAlert:
    """
    📈 交易时段多节点预警模块（基于北京时间）
    - 亚洲盘 / 欧洲盘 / 美国盘开盘和闭盘
    - 提前30、15、5、1分钟提示
    - 输出消息 + 语音播报
    """

    def __init__(self):
        """类的初始化方法：初始化语音引擎、预警参数、交易时段和提醒状态"""
        # 初始化语音播报引擎（pyttsx3）
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', 150)  # 设置语速：150词/分钟（正常语速）
        self.engine.setProperty('volume', 1.0)  # 设置音量：1.0为最大音量（0.0-1.0）

        # 初始化字典：记录上一次提醒状态，避免重复播报（key=提醒类型，value=是否已提醒）
        self.last_alert = {}

        # 定义提前提醒的时间节点（单位：分钟）：30/15/5/1分钟前分别提醒
        self.pre_times = [30, 15, 5, 1]

        # ========================= 修正：24:00改为0:00（跨天处理） =========================
        # 时区换算逻辑：UTC时间 + 8小时 = 北京时间
        # 原UTC时间       换算后北京时间    时段说明
        # Asia: 0:00→9:00 → 8:00→17:00    亚洲盘（东京/香港）
        # Europe:7:00→16:00→15:00→24:00   欧洲盘（伦敦）→ 24:00等价于次日0:00
        # US:13:30→20:00 →21:30→次日4:00  美国盘（纽约）
        self.sessions = {
            "Asia": {"open": datetime.time(8, 0), "close": datetime.time(17, 0)},  # 亚洲盘：北京时间 8:00开盘，17:00闭盘
            "Europe": {"open": datetime.time(15, 0), "close": datetime.time(0, 0)},  # 欧洲盘：北京时间 15:00开盘，次日0:00闭盘（原24:00）
            "US": {"open": datetime.time(21, 0), "close": datetime.time(4, 0)},  # 美国盘：北京时间 21:30开盘，次日4:00闭盘
        }

        # 初始化所有提醒类型的状态为False（未提醒），避免重复播报
        for name in self.sessions.keys():  # 遍历每个交易时段（Asia/Europe/US）
            # 初始化开盘前的提前提醒状态
            for pre in self.pre_times:
                self.last_alert[f"{name}_open_pre_{pre}"] = False
            # 初始化开盘时的提醒状态
            self.last_alert[f"{name}_open"] = False
            # 初始化闭盘前的提前提醒状态
            for pre in self.pre_times:
                self.last_alert[f"{name}_close_pre_{pre}"] = False
            # 初始化闭盘时的提醒状态
            self.last_alert[f"{name}_close"] = False

    def speak(self, msg):
        """
        语音播报功能
        参数：msg - 需要播报的文字内容
        """
        self.engine.say(msg)  # 将文字转为语音指令
        self.engine.runAndWait()  # 执行语音播报（阻塞直到播报完成）

    def check_alert(self):
        """
        核心功能：检查当前北京时间是否触发预警
        逻辑：
        1. 获取当前北京时间
        2. 遍历每个交易时段，判断是否到达提前提醒/正点提醒节点
        3. 处理跨天时段（欧洲盘24:00=次日0:00、美国盘次日4:00）
        4. 未提醒过的节点触发语音+文字提醒，并标记为已提醒
        返回值：alerts - 本次触发的所有提醒消息列表
        """
        # 强制使用东八区时间（不受系统时区影响）
        tz_utc_8 = datetime.timezone(datetime.timedelta(hours=8))
        now_dt = datetime.datetime.now(tz_utc_8)
        now = now_dt.time()  # 提取当前时间（仅小时+分钟+秒）
        today = now_dt.date()  # 提取当前日期
        alerts = []  # 初始化空列表，存储本次触发的提醒消息

        # 遍历每个交易时段（Asia/Europe/US），逐个检查提醒节点
        for name, session in self.sessions.items():
            # --------------------------- 处理跨天时段（核心修正） ---------------------------
            # 闭盘时间早于开盘时间 → 闭盘日期=当前日期+1天（跨天）
            close_date = today
            if session["close"] < session["open"]:
                close_date = today + datetime.timedelta(days=1)

            # --------------------------- 开盘相关提醒 ---------------------------
            # 将开盘时间转为datetime（结合当天日期+东八区）
            open_dt = datetime.datetime.combine(today, session["open"], tzinfo=tz_utc_8)
            # 遍历所有提前提醒节点（30/15/5/1分钟）
            for pre in self.pre_times:
                # 计算开盘前N分钟的提醒时间
                pre_alert_dt = open_dt - datetime.timedelta(minutes=pre)
                pre_alert_time = pre_alert_dt.time()
                pre_alert_date = pre_alert_dt.date()

                # 构建当前提醒类型的key（如Asia_open_pre_30）
                key = f"{name}_open_pre_{pre}"

                # 核心判断条件：日期匹配+时间在提醒窗口内+未提醒过
                if (pre_alert_date == today and
                        pre_alert_time <= now < session["open"] and
                        not self.last_alert[key]):
                    msg = f"{name}期货即将开盘，{pre}分钟前提示，警惕爆量变盘"
                    alerts.append(msg)
                    self.speak(msg)
                    self.last_alert[key] = True

            # 开盘正点提醒（±1分钟窗口）
            key_open = f"{name}_open"
            open_window_start = open_dt - datetime.timedelta(minutes=1)
            open_window_end = open_dt + datetime.timedelta(minutes=1)
            if (open_window_start <= now_dt <= open_window_end) and not self.last_alert[key_open]:
                msg = f"{name}期货开盘，注意盘面波动"
                alerts.append(msg)
                self.speak(msg)
                self.last_alert[key_open] = True

            # --------------------------- 闭盘相关提醒 ---------------------------
            # 将闭盘时间转为datetime（处理跨天+东八区）
            close_dt = datetime.datetime.combine(close_date, session["close"], tzinfo=tz_utc_8)
            # 遍历所有提前提醒节点（30/15/5/1分钟）
            for pre in self.pre_times:
                # 计算闭盘前N分钟的提醒时间
                pre_alert_dt = close_dt - datetime.timedelta(minutes=pre)
                pre_alert_time = pre_alert_dt.time()
                pre_alert_date = pre_alert_dt.date()

                key = f"{name}_close_pre_{pre}"
                # 判断条件：日期匹配+时间在提醒窗口内+未提醒过
                if (pre_alert_date == close_date and
                        pre_alert_time <= now < session["close"] and
                        not self.last_alert[key]):
                    msg = f"{name}期货即将闭盘，{pre}分钟前提示，注意收盘波动"
                    alerts.append(msg)
                    self.speak(msg)
                    self.last_alert[key] = True

            # 闭盘正点提醒（±1分钟窗口）
            key_close = f"{name}_close"
            close_window_start = close_dt - datetime.timedelta(minutes=1)
            close_window_end = close_dt + datetime.timedelta(minutes=1)
            if (close_window_start <= now_dt <= close_window_end) and not self.last_alert[key_close]:
                msg = f"{name}期货闭盘"
                alerts.append(msg)
                self.speak(msg)
                self.last_alert[key_close] = True

        # ========================= 每日重置提醒状态 =========================
        # 每天0点重置所有提醒状态，确保次日重新触发
        if now >= datetime.time(0, 0) and now < datetime.time(0, 1):
            for key in self.last_alert.keys():
                self.last_alert[key] = False

        return alerts  # 返回本次触发的所有提醒消息


# --------------------------- 测试代码 ---------------------------
if __name__ == "__main__":
    # 初始化预警类（修复了24:00的时间错误）
    alert = MarketSessionAlert()
    # 循环检查（实际使用时可放在后台运行）
    while True:
        alerts = alert.check_alert()
        if alerts:  # 如果有触发的提醒，打印消息
            print(f"[{datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))}] 北京时间提醒：{alerts}")
        time.sleep(10)  # 每10秒检查一次，避免高频占用CPU