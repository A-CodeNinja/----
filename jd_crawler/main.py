#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东爬虫模块主入口
集成任务队列、爬虫核心和数据存储
"""

import os
import sys
import logging
import time
import threading
import queue
from datetime import datetime
from typing import Dict, Optional, List, Any

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import config
from jd_crawler.utils.logger import setup_logger, get_logger
from jd_crawler.utils.database import (
    init_redis, init_mongodb, get_mongo_collection,
    check_database_health
)
from jd_crawler.spiders.product_spider import ProductSpider
from jd_crawler.middlewares.cookies import get_cookie_manager, init_cookie_manager
from jd_crawler.middlewares.proxy import get_proxy_manager, init_proxy_manager

# 设置日志
logger = setup_logger('jd_crawler.main')

# 全局爬虫控制变量
crawler_running = False
crawler_paused = False
crawler_stop_event = None


class CrawlerService:
    """爬虫服务类"""
    
    def __init__(self, db_connections: Dict = None):
        """
        初始化爬虫服务
        
        Args:
            db_connections: 数据库连接字典 {'redis': ..., 'mongodb': ...}
        """
        self.db_connections = db_connections or {}
        self.redis_client = self.db_connections.get('redis')
        self.mongo_client = self.db_connections.get('mongodb')
        self.mongo_collection = None
        
        if self.mongo_client:
            self.mongo_collection = get_mongo_collection(self.mongo_client)
        
        # 初始化 Cookie 和代理管理器
        self.cookie_manager = init_cookie_manager()
        self.proxy_manager = init_proxy_manager()
        
        # 爬虫实例
        self.spider = None
        
        # 状态
        self.is_running = False
        self.is_paused = False
        self.stop_event = threading.Event()
        
        # 统计
        self.stats = {
            'start_time': None,
            'end_time': None,
            'total_tasks': 0,
            'completed_tasks': 0,
            'failed_tasks': 0,
            'skipped_tasks': 0
        }
        
        logger.info("CrawlerService 初始化完成")
    
    def _init_spider(self) -> ProductSpider:
        """初始化爬虫实例"""
        # 获取 Cookie
        cookie = self.cookie_manager.get_cookie()
        if not cookie:
            logger.warning("没有可用的 Cookie，将以游客模式运行")
        
        # 获取代理
        proxy = None
        if self.proxy_manager.is_enabled():
            proxy = self.proxy_manager.get_proxy()
        
        spider = ProductSpider(cookies=cookie, proxy=proxy)
        return spider
    
    def _get_task_from_queue(self) -> Optional[str]:
        """从 Redis 队列获取任务"""
        if not self.redis_client:
            return None
        
        try:
            # 从队列获取任务（阻塞式，超时1秒）
            task = self.redis_client.blpop(config.REDIS_TASK_QUEUE, timeout=1)
            if task:
                _, sku = task
                return sku if isinstance(sku, str) else sku.decode('utf-8')
        except Exception as e:
            logger.error(f"获取任务失败: {str(e)}")
        
        return None
    
    def _save_product(self, product_data: Dict) -> bool:
        """保存商品数据到 MongoDB"""
        if not self.mongo_collection:
            logger.debug("MongoDB 未连接，跳过保存")
            return False
        
        try:
            # 添加元数据
            product_data['updated_at'] = datetime.now().isoformat()
            
            # 使用 upsert 避免重复
            result = self.mongo_collection.update_one(
                {'sku': product_data['sku']},
                {'$set': product_data},
                upsert=True
            )
            
            logger.debug(f"商品 {product_data['sku']} 保存成功")
            return True
            
        except Exception as e:
            logger.error(f"保存商品数据失败: {str(e)}")
            return False
    
    def _add_to_failed_queue(self, sku: str, error: str):
        """将失败的任务添加到失败队列"""
        if not self.redis_client:
            return
        
        try:
            import json
            failed_task = json.dumps({
                'sku': sku,
                'error': error,
                'failed_at': datetime.now().isoformat(),
                'retry_count': 0
            }, ensure_ascii=False)
            
            self.redis_client.rpush(config.REDIS_FAILED_QUEUE, failed_task)
            logger.debug(f"SKU {sku} 已添加到失败队列")
            
        except Exception as e:
            logger.error(f"添加失败任务失败: {str(e)}")
    
    def _process_task(self, sku: str) -> bool:
        """处理单个爬取任务"""
        try:
            # 爬取商品
            product_data = self.spider.crawl_product(sku)
            
            if product_data.get('success'):
                # 保存到数据库
                self._save_product(product_data)
                self.stats['completed_tasks'] += 1
                return True
            else:
                # 爬取失败
                error = product_data.get('error', '未知错误')
                self._add_to_failed_queue(sku, error)
                self.stats['failed_tasks'] += 1
                
                # 如果是 Cookie 失效，标记并轮换
                if '登录' in error or '403' in error:
                    self.cookie_manager.mark_invalid()
                    # 获取新的 Cookie
                    new_cookie = self.cookie_manager.get_cookie(rotate=True)
                    if new_cookie:
                        self.spider.set_cookies(new_cookie)
                
                return False
                
        except Exception as e:
            logger.error(f"处理任务 {sku} 异常: {str(e)}", exc_info=True)
            self._add_to_failed_queue(sku, str(e))
            self.stats['failed_tasks'] += 1
            return False
    
    def start(self, threads: int = 1, delay: float = 2.0, running_mode: str = 'normal'):
        """
        启动爬虫服务
        
        Args:
            threads: 线程数（当前版本仅支持单线程）
            delay: 请求延迟
            running_mode: 运行模式
        """
        global crawler_running, crawler_paused
        
        if self.is_running:
            logger.warning("爬虫服务已在运行中")
            return
        
        logger.info(f"启动爬虫服务: threads={threads}, delay={delay}, mode={running_mode}")
        
        self.is_running = True
        crawler_running = True
        self.is_paused = False
        crawler_paused = False
        self.stop_event.clear()
        
        self.stats['start_time'] = datetime.now().isoformat()
        
        # 初始化爬虫
        self.spider = self._init_spider()
        
        # 主循环
        try:
            while self.is_running and not self.stop_event.is_set():
                # 检查暂停状态
                while self.is_paused and self.is_running and not self.stop_event.is_set():
                    time.sleep(0.5)
                
                if not self.is_running or self.stop_event.is_set():
                    break
                
                # 获取任务
                sku = self._get_task_from_queue()
                
                if sku:
                    self.stats['total_tasks'] += 1
                    logger.info(f"处理任务: {sku} (已处理: {self.stats['total_tasks']})")
                    
                    # 处理任务
                    self._process_task(sku)
                else:
                    # 队列为空，等待
                    logger.debug("任务队列为空，等待新任务...")
                    time.sleep(2)
        
        except KeyboardInterrupt:
            logger.info("收到中断信号")
        except Exception as e:
            logger.error(f"爬虫服务异常: {str(e)}", exc_info=True)
        finally:
            self.stop()
    
    def stop(self, force: bool = False):
        """停止爬虫服务"""
        global crawler_running
        
        logger.info(f"停止爬虫服务 (force={force})")
        
        self.is_running = False
        crawler_running = False
        self.stop_event.set()
        
        self.stats['end_time'] = datetime.now().isoformat()
        
        if self.spider:
            self.spider.close()
            self.spider = None
        
        logger.info(f"爬虫服务已停止，统计: {self.stats}")
    
    def pause(self):
        """暂停爬虫服务"""
        global crawler_paused
        
        if self.is_running:
            self.is_paused = True
            crawler_paused = True
            logger.info("爬虫服务已暂停")
    
    def resume(self):
        """恢复爬虫服务"""
        global crawler_paused
        
        if self.is_running and self.is_paused:
            self.is_paused = False
            crawler_paused = False
            logger.info("爬虫服务已恢复")
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        stats = self.stats.copy()
        stats['is_running'] = self.is_running
        stats['is_paused'] = self.is_paused
        if self.spider:
            stats['spider_stats'] = self.spider.get_stats()
        return stats


# ===== 供 API 调用的全局函数 =====

_crawler_service: Optional[CrawlerService] = None
_crawler_thread: Optional[threading.Thread] = None


def initialize_crawler() -> Dict:
    """初始化爬虫环境"""
    logger.info("正在初始化爬虫环境...")
    
    db_connections = {}
    
    if not config.SKIP_DB:
        try:
            # 初始化 Redis
            redis_client = init_redis()
            if redis_client:
                db_connections['redis'] = redis_client
                logger.info("Redis 连接成功")
            else:
                logger.warning("Redis 连接失败")
            
            # 初始化 MongoDB
            mongo_client = init_mongodb()
            if mongo_client:
                db_connections['mongodb'] = mongo_client
                logger.info("MongoDB 连接成功")
            else:
                logger.warning("MongoDB 连接失败")
                
        except Exception as e:
            logger.error(f"数据库初始化失败: {str(e)}")
    else:
        logger.info("跳过数据库连接 (SKIP_DB=true)")
    
    logger.info("爬虫环境初始化完成")
    return db_connections


def start_crawler_service(connections: Dict, **kwargs):
    """启动爬虫服务（供 API 调用）"""
    global _crawler_service
    
    _crawler_service = CrawlerService(db_connections=connections)
    _crawler_service.start(**kwargs)


def stop_crawler_service(connections: Dict = None, force: bool = False):
    """停止爬虫服务（供 API 调用）"""
    global _crawler_service
    
    if _crawler_service:
        _crawler_service.stop(force=force)


def pause_crawler_service(connections: Dict = None):
    """暂停爬虫服务（供 API 调用）"""
    global _crawler_service
    
    if _crawler_service:
        _crawler_service.pause()


def resume_crawler_service(connections: Dict = None):
    """恢复爬虫服务（供 API 调用）"""
    global _crawler_service
    
    if _crawler_service:
        _crawler_service.resume()


def get_crawler_stats() -> Dict:
    """获取爬虫统计信息"""
    global _crawler_service
    
    if _crawler_service:
        return _crawler_service.get_stats()
    return {'is_running': False}


# ===== 独立运行模式 =====

def run_standalone(sku_list: List[str] = None, sku_file: str = None):
    """
    独立运行模式（不依赖 Redis 队列）
    
    Args:
        sku_list: SKU 列表
        sku_file: SKU 文件路径
    """
    logger.info("启动独立运行模式")
    
    # 加载 SKU
    skus = sku_list or []
    
    if sku_file and os.path.exists(sku_file):
        with open(sku_file, 'r', encoding='utf-8') as f:
            for line in f:
                sku = line.strip()
                if sku and not sku.startswith('#') and sku.isdigit():
                    skus.append(sku)
    
    if not skus:
        logger.error("没有要爬取的 SKU")
        return
    
    logger.info(f"共 {len(skus)} 个 SKU 待爬取")
    
    # 初始化 Cookie 管理器
    cookie_manager = init_cookie_manager()
    cookie = cookie_manager.get_cookie()
    
    # 创建爬虫
    spider = ProductSpider(cookies=cookie)
    
    # 初始化 MongoDB（可选）
    mongo_collection = None
    if not config.SKIP_DB:
        mongo_client = init_mongodb()
        if mongo_client:
            mongo_collection = get_mongo_collection(mongo_client)
    
    # 爬取结果回调
    def save_callback(product_data):
        if mongo_collection and product_data.get('success'):
            product_data['updated_at'] = datetime.now().isoformat()
            mongo_collection.update_one(
                {'sku': product_data['sku']},
                {'$set': product_data},
                upsert=True
            )
    
    # 批量爬取
    try:
        results = spider.crawl_batch(skus, callback=save_callback)
        
        # 统计结果
        success_count = sum(1 for r in results if r.get('success'))
        fail_count = len(results) - success_count
        
        logger.info(f"爬取完成: 成功={success_count}, 失败={fail_count}")
        
        # 输出失败的 SKU
        failed_skus = [r['sku'] for r in results if not r.get('success')]
        if failed_skus:
            logger.warning(f"失败的 SKU: {failed_skus[:10]}{'...' if len(failed_skus) > 10 else ''}")
        
    except KeyboardInterrupt:
        logger.info("用户中断")
    finally:
        spider.close()


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='京东商品爬虫')
    parser.add_argument('--mode', choices=['queue', 'standalone', 'test'], 
                       default='queue', help='运行模式')
    parser.add_argument('--sku', nargs='+', help='要爬取的 SKU 列表')
    parser.add_argument('--sku-file', help='SKU 文件路径')
    parser.add_argument('--threads', type=int, default=1, help='线程数')
    parser.add_argument('--delay', type=float, default=2.0, help='请求延迟')
    
    args = parser.parse_args()
    
    logger.info(f"京东爬虫启动: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"运行模式: {args.mode}")
    
    try:
        if args.mode == 'test':
            # 测试模式：爬取少量商品测试
            test_skus = args.sku or ['100012043978']
            logger.info(f"测试模式，爬取 SKU: {test_skus}")
            run_standalone(sku_list=test_skus)
            
        elif args.mode == 'standalone':
            # 独立模式：从参数或文件读取 SKU
            run_standalone(sku_list=args.sku, sku_file=args.sku_file)
            
        else:
            # 队列模式：从 Redis 读取任务
            connections = initialize_crawler()
            
            if not connections.get('redis'):
                logger.error("Redis 连接失败，无法使用队列模式")
                logger.info("提示: 可以使用 --mode standalone 模式运行")
                return 1
            
            service = CrawlerService(db_connections=connections)
            service.start(threads=args.threads, delay=args.delay)
        
        return 0
        
    except KeyboardInterrupt:
        logger.info("用户中断")
        return 0
    except Exception as e:
        logger.error(f"运行出错: {str(e)}", exc_info=True)
        return 1
    finally:
        logger.info("京东爬虫结束")


if __name__ == '__main__':
    sys.exit(main())
