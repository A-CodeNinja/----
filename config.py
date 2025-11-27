#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东爬虫配置管理模块
"""

import os
import logging
from dotenv import load_dotenv

# 加载.env文件中的环境变量
load_dotenv()


class Config:
    """爬虫配置类"""
    
    # ===== Redis配置 =====
    REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
    REDIS_PORT = int(os.getenv('REDIS_PORT', '6379'))
    REDIS_DB = int(os.getenv('REDIS_DB', '0'))
    REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', '')
    
    # Redis键名配置
    REDIS_KEY_PREFIX = 'jd_crawler:'
    REDIS_TASK_QUEUE = f'{REDIS_KEY_PREFIX}task_queue'
    REDIS_FAILED_QUEUE = f'{REDIS_KEY_PREFIX}failed_queue'
    REDIS_COMPLETED_KEY = f'{REDIS_KEY_PREFIX}completed'
    REDIS_COUNTER_KEY = f'{REDIS_KEY_PREFIX}counter'
    REDIS_DUPEFILTER_KEY = f'{REDIS_KEY_PREFIX}dupefilter'
    REDIS_CAPTCHA_CACHE = f'{REDIS_KEY_PREFIX}captcha_cache'
    
    # ===== MongoDB配置 =====
    MONGO_HOST = os.getenv('MONGO_HOST', 'localhost')
    MONGO_PORT = int(os.getenv('MONGO_PORT', '27017'))
    MONGO_DB = os.getenv('MONGO_DB', 'jd_product')
    MONGO_COLLECTION = os.getenv('MONGO_COLLECTION', 'products')
    MONGO_USER = os.getenv('MONGO_USER', '')
    MONGO_PASSWORD = os.getenv('MONGO_PASSWORD', '')
    
    # MongoDB连接URI构建
    @property
    def MONGO_URI(self):
        if self.MONGO_USER and self.MONGO_PASSWORD:
            return f"mongodb://{self.MONGO_USER}:{self.MONGO_PASSWORD}@{self.MONGO_HOST}:{self.MONGO_PORT}/{self.MONGO_DB}?authSource=admin"
        else:
            return f"mongodb://{self.MONGO_HOST}:{self.MONGO_PORT}/{self.MONGO_DB}"
    
    # ===== 爬虫配置 =====
    CRAWLER_THREADS = int(os.getenv('CRAWLER_THREADS', '10'))
    REQUEST_DELAY = float(os.getenv('REQUEST_DELAY', '2.0'))
    RETRY_TIMES = int(os.getenv('RETRY_TIMES', '3'))
    TIMEOUT = int(os.getenv('TIMEOUT', '30'))
    
    # ===== 代理配置 =====
    USE_PROXY = os.getenv('USE_PROXY', 'false').lower() == 'true'
    PROXY_API = os.getenv('PROXY_API', '')
    
    # ===== 验证码配置 =====
    CAPTCHA_API_KEY = os.getenv('CAPTCHA_API_KEY', '')
    CAPTCHA_TIMEOUT = int(os.getenv('CAPTCHA_TIMEOUT', '60'))
    
    # ===== 日志配置 =====
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
    LOG_FILE = os.path.join(LOG_DIR, 'jd_crawler.log')
    
    # ===== 开发模式配置 =====
    DEV_MODE = os.getenv('DEV_MODE', 'false').lower() == 'true'
    LOCAL_TEST = os.getenv('LOCAL_TEST', 'false').lower() == 'true'
    SKIP_DB = os.getenv('SKIP_DB', 'false').lower() == 'true'  # 跳过数据库连接，用于测试
    
    # ===== 京东网站配置 =====
    JD_BASE_URL = 'https://www.jd.com'
    JD_ITEM_URL = 'https://item.jd.com/{sku}.html'
    JD_SEARCH_URL = 'https://search.jd.com/Search?keyword={keyword}&page={page}'
    
    # ===== 用户代理池 =====
    USER_AGENTS = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Firefox/121.0',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15'
    ]
    
    # ===== 错误类型配置 =====
    ERROR_CATEGORIES = {
        'captcha': {'priority': 1, 'max_retries': 5, 'description': '验证码错误'},
        'timeout': {'priority': 2, 'max_retries': 3, 'description': '请求超时'},
        'connection': {'priority': 3, 'max_retries': 3, 'description': '连接错误'},
        'http': {'priority': 4, 'max_retries': 2, 'description': 'HTTP错误'},
        'parse': {'priority': 5, 'max_retries': 2, 'description': '解析错误'},
        'data': {'priority': 6, 'max_retries': 1, 'description': '数据错误'},
        'other': {'priority': 7, 'max_retries': 1, 'description': '其他错误'}
    }
    
    # ===== 重试策略配置 =====
    RETRY_BACKOFF = {
        'base_delay': 1.0,  # 基础延迟（秒）
        'max_delay': 60.0,  # 最大延迟（秒）
        'exponent': 2.0,    # 指数因子
        'jitter': 0.3       # 随机抖动因子
    }
    
    @classmethod
    def get_log_level(cls):
        """获取日志级别"""
        level_map = {
            'DEBUG': logging.DEBUG,
            'INFO': logging.INFO,
            'WARNING': logging.WARNING,
            'ERROR': logging.ERROR,
            'CRITICAL': logging.CRITICAL
        }
        return level_map.get(cls.LOG_LEVEL, logging.INFO)
    
    @classmethod
    def ensure_log_dir(cls):
        """确保日志目录存在"""
        if not os.path.exists(cls.LOG_DIR):
            os.makedirs(cls.LOG_DIR)


# 创建全局配置实例
config = Config()


if __name__ == '__main__':
    # 打印配置信息（用于调试）
    print("京东爬虫配置信息:")
    print(f"Redis: {config.REDIS_HOST}:{config.REDIS_PORT}/{config.REDIS_DB}")
    print(f"MongoDB: {config.MONGO_URI}")
    print(f"线程数: {config.CRAWLER_THREADS}")
    print(f"请求延迟: {config.REQUEST_DELAY}秒")
    print(f"重试次数: {config.RETRY_TIMES}")
    print(f"超时时间: {config.TIMEOUT}秒")
    print(f"使用代理: {config.USE_PROXY}")
    print(f"开发模式: {config.DEV_MODE}")
    print(f"本地测试: {config.LOCAL_TEST}")
    print(f"跳过数据库: {config.SKIP_DB}")