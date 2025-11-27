#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据库连接管理工具
"""

import redis
from pymongo import MongoClient
import logging
import os
import sys
import importlib.util

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# 尝试导入配置模块
try:
    # 尝试导入jd_crawler包中的config模块
    from jd_crawler.config import config
except ImportError:
    # 如果导入失败，直接导入根目录的config.py
    spec = importlib.util.spec_from_file_location("config", os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "config.py"))
    config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config)

logger = logging.getLogger('jd_crawler.database')


def init_redis():
    """
    初始化Redis连接
    
    Returns:
        redis.Redis: Redis客户端实例，如果连接失败返回None
    """
    try:
        logger.info(f"正在连接Redis: {config.REDIS_HOST}:{config.REDIS_PORT}/{config.REDIS_DB}")
        
        # 创建Redis连接池
        pool = redis.ConnectionPool(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            db=config.REDIS_DB,
            password=config.REDIS_PASSWORD,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=10,
            retry_on_timeout=True
        )
        
        # 创建Redis客户端
        client = redis.Redis(connection_pool=pool)
        
        # 测试连接
        client.ping()
        logger.info("Redis连接成功")
        
        return client
        
    except redis.ConnectionError as e:
        logger.error(f"Redis连接错误: {str(e)}")
        logger.warning("Redis连接失败，请确保Redis服务正在运行")
    except redis.TimeoutError as e:
        logger.error(f"Redis连接超时: {str(e)}")
    except Exception as e:
        logger.error(f"Redis初始化失败: {str(e)}")
    
    return None


def init_mongodb():
    """
    初始化MongoDB连接
    
    Returns:
        pymongo.MongoClient: MongoDB客户端实例，如果连接失败返回None
    """
    try:
        logger.info(f"正在连接MongoDB: {config.MONGO_URI}")
        
        # 创建MongoDB客户端
        client = MongoClient(
            config.MONGO_URI,
            serverSelectionTimeoutMS=5000,
            socketTimeoutMS=30000,
            connectTimeoutMS=5000,
            maxIdleTimeMS=300000,  # 5分钟空闲超时
            waitQueueTimeoutMS=10000
        )
        
        # 测试连接
        client.server_info()
        logger.info("MongoDB连接成功")
        
        # 获取数据库实例
        db = client[config.MONGO_DB]
        
        # 确保集合存在（自动创建）
        if config.MONGO_COLLECTION not in db.list_collection_names():
            logger.info(f"创建集合: {config.MONGO_COLLECTION}")
        
        return client
        
    except Exception as e:
        logger.error(f"MongoDB连接失败: {str(e)}")
        logger.warning("MongoDB连接失败，请确保MongoDB服务正在运行")
    
    return None


def get_mongo_collection(client):
    """
    获取MongoDB集合
    
    Args:
        client: MongoDB客户端实例
        
    Returns:
        pymongo.collection.Collection: 集合实例
    """
    if not client:
        return None
    
    try:
        db = client[config.MONGO_DB]
        collection = db[config.MONGO_COLLECTION]
        return collection
    except Exception as e:
        logger.error(f"获取MongoDB集合失败: {str(e)}")
        return None


def close_connections(connections):
    """
    关闭数据库连接
    
    Args:
        connections: 连接字典，包含'redis'和'mongodb'键
    """
    try:
        # 关闭Redis连接
        if 'redis' in connections and connections['redis']:
            connections['redis'].close()
            logger.info("Redis连接已关闭")
        
        # 关闭MongoDB连接
        if 'mongodb' in connections and connections['mongodb']:
            connections['mongodb'].close()
            logger.info("MongoDB连接已关闭")
            
    except Exception as e:
        logger.error(f"关闭数据库连接时出错: {str(e)}")


def check_database_health(redis_client=None, mongo_client=None):
    """
    检查数据库健康状态
    
    Args:
        redis_client: Redis客户端实例
        mongo_client: MongoDB客户端实例
        
    Returns:
        dict: 包含健康状态的字典
    """
    health_status = {
        'redis': {'connected': False, 'error': None},
        'mongodb': {'connected': False, 'error': None}
    }
    
    # 检查Redis
    if redis_client:
        try:
            redis_client.ping()
            health_status['redis']['connected'] = True
        except Exception as e:
            health_status['redis']['error'] = str(e)
    
    # 检查MongoDB
    if mongo_client:
        try:
            mongo_client.server_info()
            health_status['mongodb']['connected'] = True
        except Exception as e:
            health_status['mongodb']['error'] = str(e)
    
    return health_status


def create_redis_task(task_data, redis_client):
    """
    创建Redis任务
    
    Args:
        task_data: 任务数据
        redis_client: Redis客户端实例
        
    Returns:
        bool: 是否创建成功
    """
    try:
        # 向任务队列添加任务
        redis_client.rpush(config.REDIS_TASK_QUEUE, str(task_data))
        logger.debug(f"任务已添加到队列: {task_data}")
        return True
    except Exception as e:
        logger.error(f"创建Redis任务失败: {str(e)}")
        return False


def get_redis_task(redis_client):
    """
    获取Redis任务
    
    Args:
        redis_client: Redis客户端实例
        
    Returns:
        str or None: 任务数据，如果队列为空返回None
    """
    try:
        # 从任务队列获取任务（阻塞式）
        task = redis_client.blpop(config.REDIS_TASK_QUEUE, timeout=1)
        if task:
            _, task_data = task
            logger.debug(f"从队列获取任务: {task_data}")
            return task_data
    except Exception as e:
        logger.error(f"获取Redis任务失败: {str(e)}")
    
    return None


def save_to_mongodb(data, collection):
    """
    保存数据到MongoDB
    
    Args:
        data: 要保存的数据（字典或列表）
        collection: MongoDB集合实例
        
    Returns:
        bool: 是否保存成功
    """
    try:
        if isinstance(data, list):
            # 批量插入
            result = collection.insert_many(data)
            logger.debug(f"批量保存到MongoDB成功，插入{len(result.inserted_ids)}条数据")
        else:
            # 单条插入
            result = collection.insert_one(data)
            logger.debug(f"保存到MongoDB成功，ID: {result.inserted_id}")
        
        return True
        
    except Exception as e:
        logger.error(f"保存到MongoDB失败: {str(e)}")
        return False


def update_in_mongodb(query, update, collection):
    """
    更新MongoDB中的数据
    
    Args:
        query: 查询条件
        update: 更新内容
        collection: MongoDB集合实例
        
    Returns:
        bool: 是否更新成功
    """
    try:
        result = collection.update_many(query, {'$set': update})
        logger.debug(f"更新MongoDB成功，修改{result.modified_count}条数据")
        return True
    except Exception as e:
        logger.error(f"更新MongoDB失败: {str(e)}")
        return False


def get_redis_client():
    """
    获取Redis客户端实例
    
    Returns:
        redis.Redis: Redis客户端实例
    """
    return init_redis()


def get_mongo_client():
    """
    获取MongoDB客户端实例
    
    Returns:
        pymongo.MongoClient: MongoDB客户端实例
    """
    return init_mongodb()