# ===============================
# kline_fetcher.py
# K线数据获取模块（318系统核心数据层🔥）
# 新增：WebSocket实时数据支持（兼容原有HTTP接口）
# ===============================

import requests
# 👉 用于发送HTTP请求（获取K线）
import time
# 👉 控制请求节奏 / 重试等待
import websocket
# 👉 WebSocket客户端（新增）
import json
# 👉 JSON数据解析（新增）
import threading
# 👉 多线程处理WebSocket（新增）
from collections import deque
# 👉 高效队列缓存实时数据（新增）

from config import BASE_URL, SYMBOL, KLINE_LIMIT
# 👉 从配置文件读取全局参数（统一管理）
from utils.logger import get_logger
# 👉 引入日志模块（记录运行情况）
from utils.helpers import safe_float
# 👉 安全转换float（防止数据异常）


# ===============================
# 🔧 初始化日志
# ===============================
log = get_logger("kline_fetcher")

# 👉 单独一个日志文件 logs/kline_fetcher.log


# ===============================
# 📡 K线获取类（新增WebSocket支持）
# ===============================
class KlineFetcher:
    """
    K线数据获取类

    功能：
    - 获取单周期K线（HTTP/WS双模式）
    - 获取多周期K线
    - 自动重试
    - 异常处理
    - WebSocket实时数据推送（新增）
    - 盘口深度数据获取（新增）
    """

    # 核心修改：__init__方法新增WebSocket初始化
    def __init__(self, symbol=None, kline_interval=None):
        # 基础参数初始化（原有逻辑保留）
        self.symbol = symbol or SYMBOL  # 兼容全局SYMBOL
        self.kline_interval = kline_interval  # 保存传入的周期（可选）
        self.session = requests.Session()  # HTTP Session复用

        # WebSocket相关初始化（新增）
        self.ws_url = "wss://fstream.binance.com/ws"  # 币安期货WebSocket地址
        self.ws = None  # WebSocket连接对象
        self.ws_thread = None  # WebSocket线程
        self.ws_running = False  # WebSocket运行状态

        # 实时数据缓存（线程安全）
        self.data_cache = {
            "klines": {  # 各周期K线实时缓存
                "1m": deque(maxlen=KLINE_LIMIT),
                "5m": deque(maxlen=KLINE_LIMIT),
                "15m": deque(maxlen=KLINE_LIMIT),
                "30m": deque(maxlen=KLINE_LIMIT),
                "1h": deque(maxlen=KLINE_LIMIT),
                "1d": deque(maxlen=KLINE_LIMIT)
            },
            "ticker": None,  # 最新行情ticker
            "depth": None,  # 盘口深度数据
            "lock": threading.Lock()  # 数据锁（线程安全）
        }

        # 自动启动WebSocket（可选：通过参数控制）
        self.start_websocket()

        # 初始化历史数据（HTTP接口补充）
        self.init_historical_data()

    # ===============================
    # 🆕 WebSocket核心方法（新增）
    # ===============================
    def _on_ws_message(self, ws, message):
        """WebSocket消息处理回调函数"""
        try:
            data = json.loads(message)

            with self.data_cache["lock"]:
                # 处理K线数据
                if "kline" in data.get("e", ""):
                    kline = data["k"]
                    interval = kline["i"]
                    if interval in self.data_cache["klines"]:
                        # 格式化K线数据（兼容原有结构）
                        kline_data = {
                            "open_time": int(kline["t"]),
                            "open": safe_float(kline["o"]),
                            "high": safe_float(kline["h"]),
                            "low": safe_float(kline["l"]),
                            "close": safe_float(kline["c"]),
                            "volume": safe_float(kline["v"])
                        }
                        # 更新实时缓存
                        self.data_cache["klines"][interval].append(kline_data)
                        log.debug(f"WS更新{interval}K线 | 最新价格：{kline_data['close']}")

                # 处理行情ticker
                elif "ticker" in data.get("e", ""):
                    self.data_cache["ticker"] = data
                    log.debug(f"WS更新ticker | 最新价格：{data.get('c', 'N/A')}")

                # 处理盘口深度数据
                elif "depthUpdate" in data.get("e", ""):
                    self.data_cache["depth"] = data
                    log.debug("WS更新盘口深度数据")

        except Exception as e:
            log.error(f"WebSocket消息处理错误: {e}")

    def _on_ws_error(self, ws, error):
        """WebSocket错误处理"""
        log.error(f"WebSocket错误: {error}")

    def _on_ws_close(self, ws, close_status_code, close_msg):
        """WebSocket关闭处理（自动重连）"""
        log.warning(f"WebSocket连接关闭 | 状态码：{close_status_code} | 消息：{close_msg}")
        self.ws_running = False
        # 5秒后自动重连
        time.sleep(5)
        self.start_websocket()

    def _on_ws_open(self, ws):
        """WebSocket连接成功回调（订阅数据）"""
        log.info("WebSocket连接成功，开始订阅数据")

        # 订阅ticker
        ticker_sub = {
            "method": "SUBSCRIBE",
            "params": [f"{self.symbol.lower()}@ticker"],
            "id": 1
        }
        ws.send(json.dumps(ticker_sub))

        # 订阅多周期K线
        kline_intervals = ["1m", "5m", "15m", "30m", "1h", "1d"]
        kline_subs = [f"{self.symbol.lower()}@kline_{interval}" for interval in kline_intervals]
        ws.send(json.dumps({
            "method": "SUBSCRIBE",
            "params": kline_subs,
            "id": 2
        }))

        # 订阅盘口深度（20档）
        depth_sub = {
            "method": "SUBSCRIBE",
            "params": [f"{self.symbol.lower()}@depth20"],
            "id": 3
        }
        ws.send(json.dumps(depth_sub))

    def start_websocket(self):
        """启动WebSocket客户端（独立线程）"""
        if self.ws_running:
            log.warning("WebSocket已在运行，无需重复启动")
            return

        try:
            websocket.enableTrace(False)  # 关闭调试日志
            self.ws = websocket.WebSocketApp(
                self.ws_url,
                on_open=self._on_ws_open,
                on_message=self._on_ws_message,
                on_error=self._on_ws_error,
                on_close=self._on_ws_close
            )

            # 启动WebSocket线程（守护线程）
            self.ws_thread = threading.Thread(target=self.ws.run_forever, daemon=True)
            self.ws_thread.start()
            self.ws_running = True
            log.info("WebSocket线程启动成功")

        except Exception as e:
            log.error(f"WebSocket启动失败: {e}")
            self.ws_running = False

    def stop_websocket(self):
        """停止WebSocket连接"""
        if self.ws and self.ws_running:
            self.ws_running = False
            self.ws.close()
            log.info("WebSocket连接已停止")

    # ===============================
    # 🆕 历史数据初始化（新增）
    # ===============================
    def init_historical_data(self):
        """初始化历史K线数据（HTTP接口补充）"""
        log.info("正在初始化历史K线数据...")
        intervals = ["1m", "5m", "15m", "30m", "1h", "1d"]

        for interval in intervals:
            try:
                # 区分现货/合约接口
                if "USDT" in self.symbol and self.symbol != self.symbol.replace("USDT", ""):
                    # 合约接口
                    url = f"{BASE_URL}/fapi/v1/klines"
                else:
                    # 现货接口
                    url = f"{BASE_URL}/api/v3/klines"

                params = {
                    "symbol": self.symbol,
                    "interval": interval,
                    "limit": KLINE_LIMIT
                }

                response = self.session.get(url, params=params, timeout=10)
                response.raise_for_status()
                raw_data = response.json()

                # 格式化并缓存历史数据
                formatted_data = self._format_klines(raw_data)
                with self.data_cache["lock"]:
                    self.data_cache["klines"][interval].extend(formatted_data)

                log.info(f"{interval}历史K线初始化完成 | 数量：{len(formatted_data)}")

            except Exception as e:
                log.error(f"{interval}历史K线初始化失败: {e}")

    # ===============================
    # 📊 获取单个周期K线（兼容HTTP/WS）
    # ===============================
    def get_klines(self, interval, use_ws=True):
        """
        获取指定周期K线

        参数：
            interval: K线周期（如1m / 5m / 1h）
            use_ws: 是否使用WebSocket实时数据（默认True）

        返回：
            list K线数据
        """
        # 优先使用WebSocket实时数据
        if use_ws and self.ws_running:
            with self.data_cache["lock"]:
                ws_data = list(self.data_cache["klines"][interval])
            if ws_data:
                log.debug(f"从WS获取{interval}K线 | 数量：{len(ws_data)}")
                return ws_data

        # WS不可用时，降级为HTTP接口（原有逻辑）
        log.debug(f"WS不可用，降级为HTTP获取{interval}K线")

        # 区分现货/合约接口URL
        if "USDT" in self.symbol and self.symbol != self.symbol.replace("USDT", ""):
            url = f"{BASE_URL}/fapi/v1/klines"  # 合约
        else:
            url = f"{BASE_URL}/api/v3/klines"   # 现货

        params = {
            "symbol": self.symbol,
            "interval": interval,
            "limit": KLINE_LIMIT
        }

        retry = 0
        while retry < 3:
            try:
                response = self.session.get(url, params=params, timeout=5)

                if response.status_code != 200:
                    log.warning(f"K线接口异常: {response.status_code}")
                    retry += 1
                    time.sleep(1)
                    continue

                data = response.json()
                return self._format_klines(data)

            except Exception as e:
                log.error(f"K线获取异常: {e}")
                retry += 1
                time.sleep(1)

        log.error(f"K线获取失败（{interval}）")
        return []

    # ===============================
    # 🔄 获取多周期K线（兼容原有逻辑）
    # ===============================
    def get_multi_klines(self, intervals, use_ws=True):
        """
        获取多个周期K线

        参数：
            intervals: 周期列表
            use_ws: 是否使用WebSocket实时数据（默认True）

        返回：
            dict {周期: K线数据}
        """
        result = {}
        for interval in intervals:
            klines = self.get_klines(interval, use_ws)
            result[interval] = klines
        return result

    # ===============================
    # 🧩 数据格式化（原有逻辑保留）
    # ===============================
    def _format_klines(self, raw_data):
        """格式化K线数据（兼容币安原始格式）"""
        formatted = []
        for k in raw_data:
            kline = {
                "open_time": int(k[0]),
                "open": safe_float(k[1]),
                "high": safe_float(k[2]),
                "low": safe_float(k[3]),
                "close": safe_float(k[4]),
                "volume": safe_float(k[5])
            }
            formatted.append(kline)
        return formatted

    # ===============================
    # 🆕 新增实时数据获取方法（兼容主循环）
    # ===============================
    def fetch_latest(self, interval="1m", use_ws=True):
        """
        获取最新一根K线（适配主循环）
        :param interval: K线周期（默认1m）
        :param use_ws: 是否使用WS实时数据
        :return: 最新K线字典 | None
        """
        klines = self.get_klines(interval, use_ws)
        if klines:
            return klines[-1]
        else:
            log.warning(f"无{interval}K线数据返回")
            return None

    def get_latest_price(self):
        """获取最新成交价（从WS/HTTP降级）"""
        # 优先从WS ticker获取
        with self.data_cache["lock"]:
            ticker = self.data_cache["ticker"]
        if ticker:
            return safe_float(ticker.get("c"))

        # 降级为K线收盘价
        latest_kline = self.fetch_latest()
        if latest_kline:
            return latest_kline.get("close")

        log.warning("无法获取最新价格")
        return None

    def get_order_book(self):
        """获取最新盘口深度数据"""
        with self.data_cache["lock"]:
            return self.data_cache["depth"]

    # ===============================
    # 🧪 测试（可删除）
    # ===============================
if __name__ == "__main__":
    # 初始化K线获取器（带WS）
    fetcher = KlineFetcher(symbol="XAGUSDT")

    # 等待WS数据加载
    time.sleep(5)

    # 获取1m实时K线
    data_1m = fetcher.get_klines("1m")
    print(f"1m K线数量: {len(data_1m)}")
    if data_1m:
        print(f"最新1m K线: {data_1m[-1]}")

    # 获取多周期K线
    multi_data = fetcher.get_multi_klines(["1m", "5m"])
    print(f"\n5m K线数量: {len(multi_data['5m'])}")

    # 获取最新价格
    latest_price = fetcher.get_latest_price()
    print(f"\n最新价格: {latest_price}")

    # 保持运行（测试WS实时更新）
    try:
        while True:
            time.sleep(5)
            new_price = fetcher.get_latest_price()
            print(f"实时价格更新: {new_price}")
    except KeyboardInterrupt:
        fetcher.stop_websocket()
        print("测试结束，关闭WS连接")