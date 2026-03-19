import time


class OrderExecutor:
    """
    订单执行核心类（优化版）
    核心升级：
    1. 假Maker策略：基于实时盘口挂单，大幅提升限价单成交概率
    2. 盘口自动获取：无需手动传入价格，适配行情实时变化
    3. 动态偏移可选：根据盘口点差智能调整挂单价格偏移
    适用场景：白银/外汇等低波动、小点差品种的高频交易
    """
    def __init__(self, exchange=None):  # 核心修改：给exchange加默认值None
        """
        初始化订单执行器
        :param exchange: 交易所接口（ccxt实例/自定义API封装）
                         需实现：fetch_order_book/create_limit_order/fetch_order/cancel_order/create_market_order
        """
        # 核心修改：新增模拟交易所兜底逻辑（兼容无参数调用）
        if exchange is None:
            # 构建模拟交易所实例（完全模拟ccxt接口，不影响原有逻辑）
            self.exchange = self._create_simulate_exchange()
            print("⚠️ 使用模拟交易所（无真实下单）")
        else:
            self.exchange = exchange  # 原有逻辑：传入真实交易所实例

        # 假Maker价格偏移（单位：USDT）：挂单价格相对于盘口的偏移量
        # 买单：买一价+offset，卖单：卖一价-offset → 提高成交概率
        self.price_offset = 0.01

        # Maker等待时间（秒）：限价单最长等待成交时间，超时则撤单改市价
        self.timeout = 3

    # ===============================
    # 🆕 新增：模拟交易所（兼容无参数调用，无删减原有代码）
    # ===============================
    def _create_simulate_exchange(self):
        """
        构建模拟交易所实例（完全适配ccxt接口规范）
        用于无参数初始化时的兜底，不影响真实交易所逻辑
        """
        class SimulateExchange:
            def fetch_order_book(self, symbol):
                """模拟获取盘口（固定返回白银盘口，适配XAG/USD）"""
                return {
                    'bids': [[24.50, 10], [24.49, 5]],  # 买一价24.50，数量10
                    'asks': [[24.51, 10], [24.52, 5]]   # 卖一价24.51，数量10
                }

            def create_limit_order(self, symbol, side, quantity, price):
                """模拟创建限价单"""
                return {
                    'id': f'SIM_LIMIT_{int(time.time())}',
                    'symbol': symbol,
                    'side': side,
                    'type': 'limit',
                    'price': price,
                    'amount': quantity,
                    'status': 'open'
                }

            def fetch_order(self, order_id, symbol):
                """模拟查询订单状态（前2秒open，之后closed）"""
                time.sleep(0.1)  # 模拟网络延迟
                if time.time() - int(order_id.split('_')[-1]) > 2:
                    return {'status': 'closed', 'id': order_id}
                else:
                    return {'status': 'open', 'id': order_id}

            def cancel_order(self, order_id, symbol):
                """模拟撤单"""
                print(f"📤 模拟撤单：{order_id}")
                return {'status': 'canceled', 'id': order_id}

            def create_market_order(self, symbol, side, quantity):
                """模拟创建市价单"""
                return {
                    'id': f'SIM_MARKET_{int(time.time())}',
                    'symbol': symbol,
                    'side': side,
                    'type': 'market',
                    'amount': quantity,
                    'status': 'closed'
                }

        return SimulateExchange()

    # ===============================
    # 📊 获取盘口（买一卖一）：实时行情基础
    # ===============================
    def get_best_bid_ask(self, symbol):
        """
        获取当前盘口最优价格（买一/卖一），是假Maker策略的核心基础
        :param symbol: 交易对（如XAG/USD、BTC/USDT）
        :return: (bid, ask) → (买一价, 卖一价)，失败返回(None, None)
        """
        try:
            # 获取盘口订单簿（默认深度10，取第一个就是最优价）
            orderbook = self.exchange.fetch_order_book(symbol)

            bid = orderbook['bids'][0][0]  # 买一价：市场最高买单价格
            ask = orderbook['asks'][0][0]  # 卖一价：市场最低卖单价格

            return bid, ask

        except Exception as e:
            print("❌ 获取盘口失败:", e)
            return None, None

    # ===============================
    # 🟢 入场（假Maker + fallback降级策略）：核心优化逻辑
    # ===============================
    def enter(self, symbol, side, quantity):
        """
        入场逻辑：假Maker策略（高成交概率+低手续费），超时降级为市价单
        假Maker定义：挂单价格紧贴盘口（买一+offset/卖一-offset），既享受Maker低手续费，又大幅提升成交概率
        :param symbol: 交易对
        :param side: 交易方向 → "buy"（做多/买入）/"sell"（做空/卖出）
        :param quantity: 下单数量（合约张数/现货数量）
        :return: (执行状态, 订单详情)
                 状态枚举：FILLED_MAKER/FILLED_TAKER/ERROR
        """

        try:
            # 1️⃣ 第一步：获取实时盘口（买一/卖一）
            bid, ask = self.get_best_bid_ask(symbol)

            # 盘口获取失败 → 直接市价单（兜底策略）
            if bid is None or ask is None:
                print("⚠️ 无盘口数据，直接市价")
                order = self.exchange.create_market_order(symbol, side, quantity)
                return "FILLED_TAKER", order

            # ===============================
            # 2️⃣ 第二步：计算“假Maker价格”（核心优化）
            # 逻辑：挂单价格紧贴盘口，比最优价更有优势，大幅提升成交概率
            # ===============================
            if side == "buy":
                # 买单（做多）：比买一价高一点点 → 优先成交（对手方的卖单会先吃你的单）
                price = bid + self.price_offset

            else:
                # 卖单（做空）：比卖一价低一点点 → 优先成交（对手方的买单会先吃你的单）
                price = ask - self.price_offset

            # ===============================
            # 3️⃣ 第三步：挂限价单（假Maker）→ 享受Maker低手续费
            # ===============================
            order = self.exchange.create_limit_order(
                symbol, side, quantity, price
            )

            print(f"📌 假Maker挂单: {side} @ {price}")

            start = time.time()  # 记录挂单开始时间，用于超时判断

            # ===============================
            # 4️⃣ 第四步：轮询监控订单状态（等待成交）
            # ===============================
            while time.time() - start < self.timeout:
                # 查询最新订单状态（通过订单ID+交易对）
                status = self.exchange.fetch_order(order['id'], symbol)

                # 订单状态为closed → 已成交（ccxt标准状态）
                if status['status'] == "closed":
                    print("✅ Maker成交（低手续费）")
                    return "FILLED_MAKER", status

                time.sleep(0.3)  # 0.3秒轮询一次，避免高频请求触发交易所限流

            # ===============================
            # 5️⃣ 第五步：超时未成交 → 撤单（避免挂单在市场外错失行情）
            # ===============================
            print("⏰ 超时未成交，撤单...")
            self.exchange.cancel_order(order['id'], symbol)

            # ===============================
            # 6️⃣ 第六步：降级为市价单（Taker）→ 保证成交，不浪费信号
            # ===============================
            order = self.exchange.create_market_order(
                symbol, side, quantity
            )

            print("⚡ Taker成交（保证入场）")

            return "FILLED_TAKER", order

        except Exception as e:
            print("❌ 入场异常:", e)
            return "ERROR", str(e)

    # ===============================
    # 🔴 出场（必须市价）：安全优先，确保快速离场
    # ===============================
    def exit(self, symbol, side, quantity):
        """
        平仓逻辑：强制市价单（Taker），优先保证成交速度，不计手续费成本
        :param symbol: 交易对
        :param side: 平仓方向 → 平多=sell，平空=buy
        :param quantity: 平仓数量（需与入场数量一致）
        :return: (执行状态, 订单详情) → EXIT_DONE/ERROR
        """

        try:
            print("🚨 市价平仓（Taker）→ 优先保证离场")

            # 强制市价单：出场的核心目标是“快速平仓”，而非“节省手续费”
            # 避免限价单因行情快速反转无法成交，导致亏损扩大
            order = self.exchange.create_market_order(
                symbol, side, quantity
            )

            return "EXIT_DONE", order

        except Exception as e:
            print("❌ 平仓异常:", e)
            return "ERROR", str(e)

    # ===============================
    # 🧠 可选增强：动态偏移（高级策略）
    # ===============================
    def dynamic_offset(self, spread):
        """
        根据盘口点差动态调整价格偏移量，平衡“成交概率”和“成本”
        点差大时：增大偏移，确保成交；点差小时：减小偏移，降低成本
        :param spread: 盘口点差 → ask - bid
        :return: 动态调整后的偏移量（USDT）
        """

        if spread > 0.05:
            # 大点差（>0.05）：市场流动性差，增大偏移至0.02，提高成交概率
            return 0.02
        elif spread > 0.02:
            # 中点差（0.02~0.05）：默认偏移0.01
            return 0.01
        else:
            # 小点差（<0.02）：市场流动性好，减小偏移至0.005，降低挂单成本
            return 0.005

# --------------------------- 类使用示例（实战对接） ---------------------------
if __name__ == "__main__":
    # 1. 导入ccxt并初始化交易所（以Binance合约为例）
    import ccxt
    exchange = ccxt.binance({
        'apiKey': 'YOUR_API_KEY',
        'secret': 'YOUR_API_SECRET',
        'enableRateLimit': True,
        'options': {'defaultType': 'future'}
    })

    # 2. 初始化订单执行器（兼容真实交易所）
    executor = OrderExecutor(exchange)

    # 3. 测试动态偏移（点差0.03）
    dynamic_offset = executor.dynamic_offset(spread=0.03)
    print(f"动态偏移量：{dynamic_offset}")  # 预期：0.01

    # 4. 模拟入场（做多白银XAG/USD）
    enter_status, enter_detail = executor.enter(
        symbol='XAG/USD',
        side='buy',
        quantity=1
    )
    print(f"入场状态：{enter_status}")

    # 5. 模拟出场（平多）
    exit_status, exit_detail = executor.exit(
        symbol='XAG/USD',
        side='sell',
        quantity=1
    )
    print(f"出场状态：{exit_status}")

    # 新增：测试无参数初始化（兼容main_engine.py的调用方式）
    print("\n--- 测试模拟交易所初始化 ---")
    sim_executor = OrderExecutor()  # 无参数调用
    sim_enter_status, sim_enter_detail = sim_executor.enter(
        symbol='XAG/USD',
        side='buy',
        quantity=1
    )
    print(f"模拟入场状态：{sim_enter_status}")