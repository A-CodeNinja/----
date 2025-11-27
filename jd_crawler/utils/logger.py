#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
日志管理工具
"""

import os
import sys
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

try:
    # 尝试直接导入根目录的config.py中的config实例
    from config import config
except ImportError:
    # 如果导入失败，使用importlib动态导入
    import importlib.util
    spec = importlib.util.spec_from_file_location("config", os.path.join(project_root, "config.py"))
    config_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config_module)
    config = config_module.config


def setup_logger(name=None, level=None):
    """
    设置日志记录器
    
    Args:
        name: 日志器名称
        level: 日志级别
        
    Returns:
        logging.Logger: 配置好的日志器实例
    """
    # 创建日志器
    logger = logging.getLogger(name)
    
    # 设置日志级别
    if level is None:
        level = config.get_log_level()
    logger.setLevel(level)
    
    # 避免重复添加处理器
    if logger.handlers:
        return logger
    
    # 确保日志目录存在
    config.ensure_log_dir()
    
    # 创建格式化器
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 创建控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # 创建文件处理器（带轮转）
    log_file = config.LOG_FILE
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,          # 保留5个备份
        encoding='utf-8'
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # 如果是开发模式，添加调试信息
    if config.DEV_MODE:
        logger.debug(f"日志器已初始化: {name or 'root'}")
        logger.debug(f"日志文件: {log_file}")
        logger.debug(f"日志级别: {logging.getLevelName(level)}")
    
    return logger


def get_logger(name=None):
    """
    获取已配置的日志器
    
    Args:
        name: 日志器名称
        
    Returns:
        logging.Logger: 日志器实例
    """
    return logging.getLogger(name)


def log_with_context(logger, level, message, **context):
    """
    带上下文信息的日志记录
    
    Args:
        logger: 日志器实例
        level: 日志级别
        message: 日志消息
        **context: 上下文信息
    """
    # 将上下文信息格式化为字符串
    context_str = ' | '.join([f"{k}={v}" for k, v in context.items()])
    full_message = f"{message} | {context_str}"
    
    # 记录日志
    if level == logging.DEBUG:
        logger.debug(full_message)
    elif level == logging.INFO:
        logger.info(full_message)
    elif level == logging.WARNING:
        logger.warning(full_message)
    elif level == logging.ERROR:
        logger.error(full_message)
    elif level == logging.CRITICAL:
        logger.critical(full_message)


def log_error(logger, error, message=None, **context):
    """
    记录错误信息
    
    Args:
        logger: 日志器实例
        error: 异常对象
        message: 错误消息
        **context: 上下文信息
    """
    if message:
        log_message = f"{message}: {str(error)}"
    else:
        log_message = str(error)
    
    # 记录错误日志
    log_with_context(logger, logging.ERROR, log_message, **context)
    
    # 记录异常堆栈
    logger.exception("异常详情:")


def create_task_logger(task_id):
    """
    创建任务专用日志器
    
    Args:
        task_id: 任务ID
        
    Returns:
        logging.Logger: 任务日志器
    """
    logger_name = f"task.{task_id}"
    logger = setup_logger(logger_name)
    
    # 创建任务专用日志文件
    task_log_dir = os.path.join(config.LOG_DIR, 'tasks')
    if not os.path.exists(task_log_dir):
        os.makedirs(task_log_dir)
    
    task_log_file = os.path.join(task_log_dir, f"task_{task_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    task_handler = RotatingFileHandler(
        task_log_file,
        maxBytes=5*1024*1024,  # 5MB
        backupCount=2,
        encoding='utf-8'
    )
    
    task_formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    task_handler.setFormatter(task_formatter)
    logger.addHandler(task_handler)
    
    return logger


def setup_central_logger():
    """
    设置中央日志器（用于整个应用）
    
    Returns:
        logging.Logger: 中央日志器实例
    """
    # 创建根日志器
    root_logger = logging.getLogger()
    root_logger.setLevel(config.get_log_level())
    
    # 确保日志目录存在
    config.ensure_log_dir()
    
    # 创建主日志文件
    main_log_file = config.LOG_FILE
    
    # 创建格式化器
    main_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(processName)s - %(threadName)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 创建文件处理器
    file_handler = RotatingFileHandler(
        main_log_file,
        maxBytes=50*1024*1024,  # 50MB
        backupCount=10,
        encoding='utf-8'
    )
    file_handler.setFormatter(main_formatter)
    root_logger.addHandler(file_handler)
    
    # 创建控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(main_formatter)
    root_logger.addHandler(console_handler)
    
    # 禁用第三方库的日志（可选）
    if not config.DEV_MODE:
        for logger_name in ['urllib3', 'requests', 'selenium', 'pymongo']:
            logging.getLogger(logger_name).setLevel(logging.WARNING)
    
    logging.info("中央日志器已初始化")
    return root_logger


# 导出常用的日志级别常量
DEBUG = logging.DEBUG
INFO = logging.INFO
WARNING = logging.WARNING
ERROR = logging.ERROR
CRITICAL = logging.CRITICAL