# ===============================
# logger.py
# 日志系统（318量化系统核心基础模块🔥）
# ===============================

import logging
# 👉 Python内置日志库（核心）

import os
# 👉 用于文件夹检测 / 创建

from logging.handlers import RotatingFileHandler
# 👉 日志轮转（防止日志文件过大🔥）

from datetime import datetime

# 👉 用于时间格式控制

# ===============================
# 📁 确保日志目录存在
# ===============================

LOG_DIR = "logs"
# 👉 日志文件夹名称（与项目结构一致）

if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)


# 👉 如果logs目录不存在，则自动创建（避免报错）


# ===============================
# 🔧 创建日志器函数（核心🔥）
# ===============================

def get_logger(name: str):
    """
    获取一个日志实例（按模块划分）

    参数：
        name: 日志名称（一般用模块名，如 strategy / execution）

    返回：
        logger对象（全系统统一使用）
    """

    logger = logging.getLogger(name)
    # 👉 获取（或创建）一个logger实例

    logger.setLevel(logging.DEBUG)
    # 👉 设置最低日志级别（DEBUG最详细）

    # ===============================
    # ❗ 防止重复添加Handler（非常关键🔥）
    # ===============================
    if logger.handlers:
        return logger
        # 👉 如果已经有handler，直接返回（防止重复打印）

    # ===============================
    # 🖥 控制台输出（Console Handler）
    # ===============================

    console_handler = logging.StreamHandler()
    # 👉 输出到控制台（终端）

    console_handler.setLevel(logging.INFO)
    # 👉 控制台只显示INFO以上（避免刷屏）

    # ===============================
    # 📁 文件输出（File Handler）
    # ===============================

    log_file_path = os.path.join(LOG_DIR, f"{name}.log")
    # 👉 每个模块一个日志文件（例如 strategy.log）

    file_handler = RotatingFileHandler(
        log_file_path,
        maxBytes=5 * 1024 * 1024,  # 👉 单个文件最大5MB
        backupCount=3,  # 👉 最多保留3个历史文件
        encoding="utf-8"  # 👉 防止中文乱码
    )

    file_handler.setLevel(logging.DEBUG)
    # 👉 文件记录全部日志（用于回溯）

    # ===============================
    # 🎨 日志格式（非常关键🔥）
    # ===============================

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    # 👉 格式说明：
    # 时间 | 模块名 | 等级 | 内容

    # ===============================
    # 🧩 绑定格式到Handler
    # ===============================

    console_handler.setFormatter(formatter)
    # 👉 控制台格式

    file_handler.setFormatter(formatter)
    # 👉 文件格式

    # ===============================
    # 🔗 添加Handler到Logger
    # ===============================

    logger.addHandler(console_handler)
    # 👉 添加控制台输出

    logger.addHandler(file_handler)
    # 👉 添加文件输出

    # ===============================
    # 🚫 关闭向上传播（防止重复打印🔥）
    # ===============================

    logger.propagate = False
    # 👉 防止日志被root logger重复处理

    return logger
    # 👉 返回日志对象


# ===============================
# 🚀 快捷调用（全局默认日志）
# ===============================

default_logger = get_logger("system")
# 👉 系统主日志（main_engine用）


# ===============================
# 🧪 示例（可删除）
# ===============================
if __name__ == "__main__":
    log = get_logger("test")
    # 👉 获取测试日志器

    log.debug("这是DEBUG日志")
    # 👉 调试信息（只写文件）

    log.info("这是INFO日志")
    # 👉 普通信息（控制台+文件）

    log.warning("这是WARNING日志")
    # 👉 警告

    log.error("这是ERROR日志")
    # 👉 错误