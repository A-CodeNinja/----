#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
初始化队列工具脚本
功能：向Redis队列中添加初始的SKU任务，支持从文件导入、批量添加和验证
"""

import os
import sys
import json
import argparse
import redis
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import List, Set, Optional

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('init_queue.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('init_queue')


def load_config() -> dict:
    """加载配置信息"""
    # 尝试从环境变量或配置文件加载
    try:
        # 优先从环境变量加载
        redis_host = os.getenv('REDIS_HOST', 'localhost')
        redis_port = int(os.getenv('REDIS_PORT', 6379))
        redis_db = int(os.getenv('REDIS_DB', 0))
        redis_password = os.getenv('REDIS_PASSWORD', '')
        
        # 队列配置（与全局配置 jd_crawler:task_queue 保持一致）
        task_queue = os.getenv('REDIS_TASK_QUEUE', 'jd_crawler:task_queue')
        
        return {
            'redis': {
                'host': redis_host,
                'port': redis_port,
                'db': redis_db,
                'password': redis_password
            },
            'queues': {
                'task_queue': task_queue
            }
        }
    except Exception as e:
        logger.error(f"加载配置失败: {e}")
        # 返回默认配置
        return {
            'redis': {
                'host': 'localhost',
                'port': 6379,
                'db': 0,
                'password': ''
            },
            'queues': {
                'task_queue': 'jd_crawler:task_queue'
            }
        }


def connect_redis(config: dict) -> redis.Redis:
    """连接Redis"""
    try:
        r = redis.Redis(
            host=config['redis']['host'],
            port=config['redis']['port'],
            db=config['redis']['db'],
            password=config['redis']['password'],
            decode_responses=True,
            socket_connect_timeout=10,
            socket_timeout=10
        )
        # 测试连接
        r.ping()
        logger.info(f"成功连接到Redis: {config['redis']['host']}:{config['redis']['port']}")
        return r
    except Exception as e:
        logger.error(f"连接Redis失败: {e}")
        raise


def validate_sku(sku: str) -> bool:
    """验证SKU格式是否正确"""
    # 京东SKU通常是纯数字，长度在6-10位之间
    return sku.isdigit() and 6 <= len(sku) <= 10


def load_skus_from_file(file_path: str) -> List[str]:
    """从文件加载SKU列表"""
    skus = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                sku = line.strip()
                if sku and not sku.startswith('#'):
                    if validate_sku(sku):
                        skus.append(sku)
                    else:
                        logger.warning(f"文件行{line_num}: SKU格式无效: {sku}")
        logger.info(f"从文件{file_path}加载了{len(skus)}个有效的SKU")
        return skus
    except Exception as e:
        logger.error(f"读取文件{file_path}失败: {e}")
        raise


def get_existing_skus(redis_client: redis.Redis, task_queue: str) -> Set[str]:
    """获取队列中已存在的SKU（用于去重）"""
    try:
        existing_items = redis_client.lrange(task_queue, 0, -1)
        existing_skus = set()
        
        for item in existing_items:
            try:
                # 尝试解析为JSON格式
                data = json.loads(item)
                if isinstance(data, dict) and 'sku' in data:
                    existing_skus.add(data['sku'])
                else:
                    # 如果不是JSON，直接作为SKU处理
                    existing_skus.add(item)
            except json.JSONDecodeError:
                # 不是JSON格式，直接作为SKU
                existing_skus.add(item)
        
        logger.info(f"队列中已存在{len(existing_skus)}个SKU")
        return existing_skus
    except Exception as e:
        logger.error(f"获取队列中已存在SKU失败: {e}")
        return set()


def add_sku_to_queue(
    redis_client: redis.Redis,
    task_queue: str,
    sku: str,
    priority: int = 0,
    metadata: Optional[dict] = None
) -> bool:
    """添加单个SKU到队列"""
    try:
        if metadata:
            # 如果有元数据，使用JSON格式
            task_data = {
                'sku': sku,
                'priority': priority,
                'created_at': time.time(),
                'metadata': metadata
            }
            task_json = json.dumps(task_data, ensure_ascii=False)
            redis_client.lpush(task_queue, task_json)
        else:
            # 简单模式，直接添加SKU
            redis_client.lpush(task_queue, sku)
        return True
    except Exception as e:
        logger.error(f"添加SKU {sku}到队列失败: {e}")
        return False


def batch_add_skus(
    redis_client: redis.Redis,
    task_queue: str,
    skus: List[str],
    max_workers: int = 5,
    priority: int = 0,
    skip_existing: bool = True,
    metadata: Optional[dict] = None
) -> dict:
    """批量添加SKU到队列"""
    results = {
        'total': len(skus),
        'added': 0,
        'skipped': 0,
        'failed': 0
    }
    
    # 如果需要去重，获取已存在的SKU
    existing_skus = set()
    if skip_existing:
        existing_skus = get_existing_skus(redis_client, task_queue)
    
    # 过滤掉已存在的SKU
    skus_to_add = [sku for sku in skus if sku not in existing_skus]
    results['skipped'] = len(skus) - len(skus_to_add)
    
    if not skus_to_add:
        logger.info("没有新的SKU需要添加")
        return results
    
    logger.info(f"准备添加{len(skus_to_add)}个新的SKU到队列")
    
    # 批量添加（可以使用事务提升性能）
    pipeline = redis_client.pipeline()
    try:
        for sku in skus_to_add:
            if metadata:
                task_data = {
                    'sku': sku,
                    'priority': priority,
                    'created_at': time.time(),
                    'metadata': metadata
                }
                pipeline.lpush(task_queue, json.dumps(task_data, ensure_ascii=False))
            else:
                pipeline.lpush(task_queue, sku)
        
        # 执行事务
        results_list = pipeline.execute()
        results['added'] = len([r for r in results_list if r])
        results['failed'] = len(skus_to_add) - results['added']
        
        logger.info(
            f"批量添加完成: 总数{results['total']}, "
            f"添加成功{results['added']}, "
            f"跳过{results['skipped']}, "
            f"失败{results['failed']}"
        )
    except Exception as e:
        logger.error(f"批量添加SKU失败: {e}")
        results['failed'] = len(skus_to_add)
    
    return results


def generate_sample_skus(count: int, start: int = 100000) -> List[str]:
    """生成示例SKU列表用于测试"""
    return [str(start + i) for i in range(count)]


def clear_queue(redis_client: redis.Redis, task_queue: str) -> bool:
    """清空指定队列"""
    try:
        count = redis_client.llen(task_queue)
        if count > 0:
            redis_client.delete(task_queue)
            logger.info(f"成功清空队列{task_queue}，共删除{count}个任务")
        else:
            logger.info(f"队列{task_queue}已经是空的")
        return True
    except Exception as e:
        logger.error(f"清空队列{task_queue}失败: {e}")
        return False


def show_queue_stats(redis_client: redis.Redis, task_queue: str) -> None:
    """显示队列状态信息"""
    try:
        length = redis_client.llen(task_queue)
        logger.info(f"队列{task_queue}当前长度: {length}")
        
        # 显示队列头部的几个任务作为示例
        if length > 0:
            sample_tasks = redis_client.lrange(task_queue, -5, -1)  # 显示队列尾部的5个任务
            logger.info(f"队列中的部分任务示例 ({min(5, length)} 个):")
            for task in sample_tasks:
                try:
                    # 尝试解析为JSON
                    data = json.loads(task)
                    if isinstance(data, dict) and 'sku' in data:
                        logger.info(f"  - SKU: {data['sku']}, Priority: {data.get('priority', 0)}")
                    else:
                        logger.info(f"  - {task}")
                except json.JSONDecodeError:
                    logger.info(f"  - {task}")
    except Exception as e:
        logger.error(f"获取队列状态失败: {e}")


def parse_arguments() -> argparse.Namespace:
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='京东爬虫队列初始化工具')
    
    # 输入方式参数
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument('-f', '--file', help='包含SKU列表的文件路径')
    input_group.add_argument('-s', '--sku', help='单个SKU')
    input_group.add_argument('-l', '--list', nargs='+', help='多个SKU列表')
    input_group.add_argument('--generate', type=int, help='生成指定数量的示例SKU')
    
    # 队列操作参数
    parser.add_argument('--clear', action='store_true', help='清空队列后再添加')
    parser.add_argument('--stats', action='store_true', help='显示队列状态信息')
    parser.add_argument('--no-skip', action='store_true', help='不跳过已存在的SKU（允许重复）')
    
    # 高级选项
    parser.add_argument('--priority', type=int, default=0, help='任务优先级（默认为0）')
    parser.add_argument('--metadata', help='JSON格式的元数据')
    
    return parser.parse_args()


def main():
    """主函数"""
    try:
        # 解析命令行参数
        args = parse_arguments()
        
        # 加载配置
        config = load_config()
        
        # 连接Redis
        redis_client = connect_redis(config)
        task_queue = config['queues']['task_queue']
        
        # 显示队列状态
        if args.stats:
            show_queue_stats(redis_client, task_queue)
            return
        
        # 清空队列（如果需要）
        if args.clear:
            clear_queue(redis_client, task_queue)
        
        # 加载SKU列表
        skus = []
        
        if args.file:
            skus = load_skus_from_file(args.file)
        elif args.sku:
            sku = args.sku.strip()
            if validate_sku(sku):
                skus = [sku]
            else:
                logger.error(f"SKU格式无效: {sku}")
                sys.exit(1)
        elif args.list:
            for sku in args.list:
                sku = sku.strip()
                if validate_sku(sku):
                    skus.append(sku)
                else:
                    logger.warning(f"SKU格式无效，已跳过: {sku}")
        elif args.generate:
            skus = generate_sample_skus(args.generate)
            logger.info(f"生成了{len(skus)}个示例SKU")
        
        # 解析元数据（如果有）
        metadata = None
        if args.metadata:
            try:
                metadata = json.loads(args.metadata)
                logger.info(f"使用自定义元数据")
            except json.JSONDecodeError as e:
                logger.error(f"元数据格式无效: {e}")
                sys.exit(1)
        
        # 添加到队列
        if skus:
            results = batch_add_skus(
                redis_client=redis_client,
                task_queue=task_queue,
                skus=skus,
                priority=args.priority,
                skip_existing=not args.no_skip,
                metadata=metadata
            )
            
            # 显示最终结果
            logger.info("="*50)
            logger.info(f"任务完成！")
            logger.info(f"总SKU数: {results['total']}")
            logger.info(f"成功添加: {results['added']}")
            logger.info(f"跳过重复: {results['skipped']}")
            logger.info(f"添加失败: {results['failed']}")
            logger.info("="*50)
            
            # 显示更新后的队列状态
            show_queue_stats(redis_client, task_queue)
        else:
            logger.error("没有有效的SKU可以添加")
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
        sys.exit(130)
    except Exception as e:
        logger.error(f"程序运行失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        sys.exit(1)


if __name__ == '__main__':
    main()