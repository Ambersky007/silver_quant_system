# execution/execution_report.py

import time
from utils.logger import Logger

class ExecutionReport:
    def __init__(self, log_file='logs/execution_report.log'):
        """
        初始化成交回报模块
        :param log_file: 日志文件路径
        """
        self.logger = Logger(log_file)
        self.reports = []  # 内存保存成交记录列表

    def add_report(self, order_result, symbol, side, quantity, order_type, price=None):
        """
        添加单笔成交回报
        :param order_result: dict，OrderExecutor 返回结果
        :param symbol: 交易对
        :param side: 'BUY' / 'SELL'
        :param quantity: 下单数量
        :param order_type: 'MARKET' / 'LIMIT'
        :param price: 下单价格（LIMIT 单）
        """
        report = {
            'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
            'symbol': symbol,
            'side': side,
            'quantity': quantity,
            'order_type': order_type,
            'price': price if price else order_result.get('avg_price', 0.0),
            'status': order_result.get('status', 'error'),
            'order_id': order_result.get('order_id', None),
            'filled_qty': order_result.get('filled_qty', 0.0),
            'message': order_result.get('message', '')
        }

        # 保存到内存
        self.reports.append(report)

        # 打印日志
        log_msg = (f"{report['timestamp']} | {symbol} | {side} | "
                   f"{order_type} | qty: {quantity} | price: {report['price']} | "
                   f"status: {report['status']} | filled: {report['filled_qty']} | "
                   f"msg: {report['message']}")
        self.logger.info(log_msg)

        return report

    def get_latest_reports(self, n=10):
        """
        获取最近 n 条成交记录
        :param n: int，条数
        :return: list[dict]
        """
        return self.reports[-n:]

    def clear_reports(self):
        """
        清空内存成交记录
        """
        self.reports = []