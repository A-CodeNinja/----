#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东爬虫主程序入口
"""

import os
import sys
import time
import random
import logging
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 导入配置
from config import config

# 确保日志目录存在
config.ensure_log_dir()

# 配置日志
logging.basicConfig(
    level=config.get_log_level(),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger('jd_crawler.main')


def setup_environment():
    """设置运行环境"""
    logger.info("正在设置运行环境...")
    
    # 显示启动信息
    logger.info(f"京东爬虫启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"运行模式: {'开发模式' if config.DEV_MODE else '生产模式'}")
    
    # 如果是开发模式，显示更多信息
    if config.DEV_MODE:
        logger.debug(f"本地测试模式: {config.LOCAL_TEST}")
        logger.debug(f"跳过数据库: {config.SKIP_DB}")
        logger.debug(f"线程数: {config.CRAWLER_THREADS}")
        logger.debug(f"请求延迟: {config.REQUEST_DELAY}秒")


def test_connection():
    """测试数据库连接（如果需要）"""
    if config.SKIP_DB:
        logger.info("跳过数据库连接测试")
        return True
    
    try:
        connections_ok = True
        
        # 测试Redis连接
        try:
            import redis
            redis_client = redis.Redis(
                host=config.REDIS_HOST,
                port=config.REDIS_PORT,
                db=config.REDIS_DB,
                password=config.REDIS_PASSWORD,
                socket_connect_timeout=5
            )
            redis_client.ping()
            logger.info(f"Redis连接成功: {config.REDIS_HOST}:{config.REDIS_PORT}")
        except Exception as e:
            logger.warning(f"Redis连接失败: {str(e)}")
            logger.warning("提示: Redis服务未运行，可以设置SKIP_DB=true跳过数据库依赖")
            connections_ok = False
        
        # 测试MongoDB连接
        try:
            from pymongo import MongoClient
            mongo_client = MongoClient(
                config.MONGO_URI,
                serverSelectionTimeoutMS=5000
            )
            mongo_client.server_info()
            logger.info(f"MongoDB连接成功: {config.MONGO_HOST}:{config.MONGO_PORT}")
        except Exception as e:
            logger.warning(f"MongoDB连接失败: {str(e)}")
            logger.warning("提示: MongoDB服务未运行，可以设置SKIP_DB=true跳过数据库依赖")
            connections_ok = False
        
        return connections_ok
        
    except Exception as e:
        logger.error(f"数据库连接测试失败: {str(e)}")
        return False


def sample_crawler():
    """示例爬虫功能（用于开发测试）"""
    logger.info("启动示例爬虫功能...")
    
    try:
        # 模拟爬虫操作
        sample_skus = ['1000123456', '1000234567', '1000345678']
        
        for sku in sample_skus:
            logger.info(f"正在处理商品SKU: {sku}")
            
            # 模拟请求延迟
            delay = config.REQUEST_DELAY + random.uniform(-config.RETRY_BACKOFF['jitter'], config.RETRY_BACKOFF['jitter'])
            logger.debug(f"请求延迟: {delay:.2f}秒")
            time.sleep(delay)
            
            # 模拟获取商品信息
            product_info = {
                'sku': sku,
                'name': f'测试商品_{sku}',
                'price': round(random.uniform(99, 9999), 2),
                'stock': random.randint(0, 1000),
                'url': f'https://item.jd.com/{sku}.html',
                'crawled_at': datetime.now().isoformat()
            }
            
            logger.info(f"获取到商品信息: {product_info['name']}, 价格: {product_info['price']}")
            
            # 如果不跳过数据库，可以尝试保存数据
            if not config.SKIP_DB:
                try:
                    # 这里只是模拟保存
                    logger.debug(f"准备保存商品信息到数据库")
                    # 在实际代码中，这里会有保存到MongoDB的逻辑
                except Exception as e:
                    logger.error(f"保存数据失败: {str(e)}")
        
        logger.info("示例爬虫功能执行完成")
        return True
        
    except Exception as e:
        logger.error(f"示例爬虫功能执行失败: {str(e)}")
        return False


def main():
    """主函数"""
    logger.info("京东爬虫启动")
    
    try:
        # 1. 设置环境
        setup_environment()
        
        # 2. 测试数据库连接
        test_connection()
        
        # 3. 如果是本地测试模式，运行示例爬虫
        if config.LOCAL_TEST:
            logger.info("进入本地测试模式")
            success = sample_crawler()
            if success:
                logger.info("示例爬虫运行成功")
                return 0
            else:
                logger.error("示例爬虫运行失败")
                return 1
        
        # 4. 正常运行模式（这里是占位，实际的爬虫逻辑会在这里实现）
        logger.info("准备启动正式爬虫任务")
        logger.info("注意: 目前处于开发阶段，正式爬虫功能正在开发中")
        
        # TODO: 实现正式的爬虫逻辑
        logger.info("可以开始开发爬虫核心功能了")
        
        return 0
        
    except KeyboardInterrupt:
        logger.info("用户中断爬虫")
        return 0
    except Exception as e:
        logger.error(f"爬虫运行出错: {str(e)}", exc_info=True)
        return 1
    finally:
        logger.info("京东爬虫程序结束")


if __name__ == '__main__':
    sys.exit(main())