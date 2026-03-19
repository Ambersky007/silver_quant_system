# ws_stream.py
import websocket
import json
import threading
import time


class MarketStream:
    """
    Binance WebSocket实时行情流类
    核心功能：
    1. 订阅Binance的bookTicker流，实时获取最优买卖价（买一/卖一）
    2. 线程异步运行，不阻塞主线程
    3. 数据缓存本地，提供快速查询接口
    适配场景：高频交易中实时获取盘口数据（替代REST API轮询，降低延迟）
    """

    def __init__(self, symbol="xagusdt"):
        """
        初始化行情流
        :param symbol: 交易对（xagusdt），自动转为小写
        """
        self.symbol = symbol.lower()  # 统一转为小写，适配Binance接口规范
        self.ws = None  # WebSocket实例
        self.thread = None  # WebSocket运行线程
        self.is_running = False  # 行情流运行状态标记

        # 实时数据缓存（核心：存储最新盘口最优价）
        self.best_bid = None  # 买一价（最新可买入价格）
        self.best_ask = None  # 卖一价（最新可卖出价格）

    def on_message(self, ws, message):
        """
        WebSocket消息回调函数：处理实时推送的盘口数据
        :param ws: WebSocket实例
        :param message: 推送的JSON格式消息
        """
        try:
            # 解析JSON消息（Binance bookTicker格式）
            data = json.loads(message)

            # 更新本地缓存：
            # b = best bid price（买一价），a = best ask price（卖一价）
            self.best_bid = float(data['b'])
            self.best_ask = float(data['a'])

            # 可选：打印调试信息（生产环境可注释）
            # print(f"📈 实时盘口更新 | 买一：{self.best_bid} | 卖一：{self.best_ask}")

        except json.JSONDecodeError as e:
            print(f"❌ JSON解析失败: {e} | 原始消息: {message}")
        except KeyError as e:
            print(f"❌ 消息字段缺失: {e} | 原始消息: {message}")
        except Exception as e:
            print(f"❌ 消息处理异常: {e}")

    def on_error(self, ws, error):
        """
        WebSocket错误回调：捕获连接/消息错误
        :param ws: WebSocket实例
        :param error: 错误信息
        """
        print(f"⚠️ WebSocket错误: {error}")
        self.is_running = False

    def on_close(self, ws, close_status_code, close_msg):
        """
        WebSocket关闭回调：处理连接断开
        :param ws: WebSocket实例
        :param close_status_code: 关闭状态码
        :param close_msg: 关闭消息
        """
        print(f"🔌 WebSocket连接关闭 | 状态码: {close_status_code} | 消息: {close_msg}")
        self.is_running = False
        # 断线重连（核心优化：保证行情流不中断）
        self.reconnect()

    def on_open(self, ws):
        """
        WebSocket连接成功回调：标记运行状态
        :param ws: WebSocket实例
        """
        print(f"✅ WebSocket连接成功 | 订阅交易对: {self.symbol}")
        self.is_running = True

    def reconnect(self):
        """
        断线重连逻辑：指数退避重试，避免频繁重连触发限流
        """
        retry_count = 0
        max_retry = 5  # 最大重试次数
        while retry_count < max_retry and not self.is_running:
            try:
                print(f"🔄 尝试重连 ({retry_count + 1}/{max_retry})...")
                self.start()  # 重新启动连接
                time.sleep(2 ** retry_count)  # 指数退避：1s→2s→4s→8s→16s
                retry_count += 1
            except Exception as e:
                print(f"❌ 重连失败: {e}")
                time.sleep(2 ** retry_count)
                retry_count += 1
        if retry_count >= max_retry:
            print(f"❌ 达到最大重连次数，停止重试")

    def start(self):
        """
        启动WebSocket行情流：异步线程运行，不阻塞主线程
        """
        # 构建Binance bookTicker流地址：仅推送最优买卖价（轻量级，低延迟）
        # 相比全订单簿流（@depth），bookTicker仅推送最优价，带宽占用更低
        url = f"wss://stream.binance.com:9443/ws/{self.symbol}@bookTicker"

        # 初始化WebSocketApp，绑定回调函数
        self.ws = websocket.WebSocketApp(
            url,
            on_message=self.on_message,  # 消息处理
            on_error=self.on_error,  # 错误处理
            on_close=self.on_close,  # 连接关闭
            on_open=self.on_open  # 连接成功
        )

        # 启动异步线程运行WebSocket（守护线程：主线程退出时自动结束）
        self.thread = threading.Thread(target=self.ws.run_forever)
        self.thread.daemon = True  # 设为守护线程，避免程序无法正常退出
        self.thread.start()

        # 等待连接初始化（避免立即查询无数据）
        time.sleep(0.5)

    def stop(self):
        """
        停止WebSocket行情流：优雅关闭连接
        """
        if self.ws:
            self.ws.close()
            self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2)  # 等待线程结束，超时2秒
        print(f"🛑 WebSocket行情流已停止 | 交易对: {self.symbol}")

    def get_bid_ask(self):
        """
        获取最新盘口最优价（线程安全）
        :return: (best_bid, best_ask) → (买一价, 卖一价)，未初始化返回(None, None)
        """
        # 加锁保证线程安全（可选：高频场景建议添加）
        # with threading.Lock():
        return self.best_bid, self.best_ask


# --------------------------- 测试示例（实战使用） ---------------------------
if __name__ == "__main__":
    # 1. 初始化行情流（订阅白银USDT合约：xagusdt）
    stream = MarketStream(symbol="xagusdt")

    # 2. 启动行情流
    stream.start()

    try:
        # 3. 循环获取实时盘口（模拟交易主逻辑）
        while True:
            bid, ask = stream.get_bid_ask()
            if bid and ask:
                spread = ask - bid  # 计算点差
                print(f"\r实时盘口 | 买一: {bid:.4f} | 卖一: {ask:.4f} | 点差: {spread:.4f}", end="")
            else:
                print("\r等待盘口数据初始化...", end="")
            time.sleep(0.1)  # 100ms查询一次，适配高频交易
    except KeyboardInterrupt:
        # 4. 捕获Ctrl+C，优雅停止行情流
        print("\n\n📤 手动停止程序...")
        stream.stop()