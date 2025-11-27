#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据清理和修复工具脚本
功能：清理和修复MongoDB中的爬虫数据，支持去重、格式修正、字段标准化等操作
"""

import os
import sys
import json
import re
import argparse
import logging
import datetime
from typing import Any, Dict, List, Optional, Set, Tuple
import pymongo
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.errors import BulkWriteError

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('clean_data.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('clean_data')


def load_config() -> dict:
    """加载配置信息"""
    try:
        # 从环境变量加载配置
        mongo_host = os.getenv('MONGO_HOST', 'localhost')
        mongo_port = int(os.getenv('MONGO_PORT', 27017))
        mongo_db = os.getenv('MONGO_DB', 'jd_product')
        mongo_collection = os.getenv('MONGO_COLLECTION', 'products')
        mongo_user = os.getenv('MONGO_USER', '')
        mongo_password = os.getenv('MONGO_PASSWORD', '')
        mongo_auth_source = os.getenv('MONGO_AUTH_SOURCE', 'admin')
        
        return {
            'mongo': {
                'host': mongo_host,
                'port': mongo_port,
                'db': mongo_db,
                'collection': mongo_collection,
                'user': mongo_user,
                'password': mongo_password,
                'auth_source': mongo_auth_source
            }
        }
    except Exception as e:
        logger.error(f"加载配置失败: {e}")
        # 返回默认配置
        return {
            'mongo': {
                'host': 'localhost',
                'port': 27017,
                'db': 'jd_product',
                'collection': 'products',
                'user': '',
                'password': '',
                'auth_source': 'admin'
            }
        }


def connect_mongodb(config: dict) -> Database:
    """连接MongoDB数据库"""
    try:
        mongo_config = config['mongo']
        
        # 构建连接URI
        if mongo_config['user'] and mongo_config['password']:
            uri = f"mongodb://{mongo_config['user']}:{mongo_config['password']}@{mongo_config['host']}:{mongo_config['port']}/?authSource={mongo_config['auth_source']}"
        else:
            uri = f"mongodb://{mongo_config['host']}:{mongo_config['port']}/"
        
        # 创建MongoDB客户端
        client = pymongo.MongoClient(
            uri,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000
        )
        
        # 测试连接
        client.server_info()
        
        # 获取数据库
        db = client[mongo_config['db']]
        logger.info(f"成功连接到MongoDB: {mongo_config['host']}:{mongo_config['port']}/{mongo_config['db']}")
        return db
    except Exception as e:
        logger.error(f"连接MongoDB失败: {e}")
        raise


def get_collection(db: Database, collection_name: Optional[str] = None, config: Optional[dict] = None) -> Collection:
    """获取集合"""
    if collection_name:
        return db[collection_name]
    elif config and 'mongo' in config and 'collection' in config['mongo']:
        return db[config['mongo']['collection']]
    else:
        raise ValueError("无法确定要使用的集合名称")


def clean_price_field(doc: Dict[str, Any]) -> Dict[str, Any]:
    """清理价格字段，统一格式并转换为数值类型"""
    price_fields = ['price', 'original_price', 'min_price', 'max_price']
    
    for field in price_fields:
        if field in doc:
            price = doc[field]
            if isinstance(price, str):
                # 移除货币符号和空格
                cleaned_price = re.sub(r'[￥$,\s]', '', price)
                # 尝试转换为浮点数
                try:
                    doc[field] = float(cleaned_price)
                except ValueError:
                    # 如果转换失败，记录并设置为0
                    logger.warning(f"价格字段转换失败: {field} = {price}")
                    doc[field] = 0.0
    
    return doc


def clean_text_fields(doc: Dict[str, Any]) -> Dict[str, Any]:
    """清理文本字段，去除多余空格和特殊字符"""
    text_fields = ['title', 'brand', 'category', 'shop_name', 'description']
    
    for field in text_fields:
        if field in doc and isinstance(doc[field], str):
            # 去除首尾空格和制表符
            doc[field] = doc[field].strip()
            # 去除多余的空白字符
            doc[field] = re.sub(r'\s+', ' ', doc[field])
    
    return doc


def clean_number_fields(doc: Dict[str, Any]) -> Dict[str, Any]:
    """清理数字字段，确保格式正确"""
    number_fields = ['sold_count', 'review_count', 'comment_count', 'stock', 'score']
    
    for field in number_fields:
        if field in doc:
            value = doc[field]
            if isinstance(value, str):
                # 移除非数字字符（保留小数点）
                cleaned_value = re.sub(r'[^\d.]', '', value)
                # 尝试转换为浮点数或整数
                try:
                    if '.' in cleaned_value:
                        doc[field] = float(cleaned_value)
                    else:
                        doc[field] = int(cleaned_value)
                except ValueError:
                    # 如果转换失败，记录并设置为0
                    logger.warning(f"数字字段转换失败: {field} = {value}")
                    doc[field] = 0
    
    return doc


def standardize_date_fields(doc: Dict[str, Any]) -> Dict[str, Any]:
    """标准化日期字段"""
    date_fields = ['created_at', 'updated_at', 'crawl_time']
    
    for field in date_fields:
        if field in doc:
            value = doc[field]
            # 如果是字符串，尝试解析
            if isinstance(value, str):
                try:
                    # 尝试不同的日期格式
                    formats = [
                        '%Y-%m-%d %H:%M:%S',
                        '%Y-%m-%dT%H:%M:%S',
                        '%Y-%m-%dT%H:%M:%S.%fZ',
                        '%Y-%m-%d',
                    ]
                    parsed = None
                    for fmt in formats:
                        try:
                            parsed = datetime.datetime.strptime(value, fmt)
                            break
                        except ValueError:
                            continue
                    
                    if parsed:
                        doc[field] = parsed
                    else:
                        # 如果无法解析，使用当前时间
                        logger.warning(f"日期字段解析失败: {field} = {value}")
                        doc[field] = datetime.datetime.now()
                except Exception as e:
                    logger.warning(f"日期字段处理失败: {field} = {value}, 错误: {e}")
    
    return doc


def remove_duplicate_fields(doc: Dict[str, Any]) -> Dict[str, Any]:
    """移除重复或冗余的字段"""
    # 定义一些可能重复的字段映射
    duplicate_mappings = {
        'goods_id': 'sku',
        'product_id': 'sku',
        'item_id': 'sku',
        'product_title': 'title',
        'goods_title': 'title',
        'shop_title': 'shop_name',
        'store_name': 'shop_name',
        'evaluate_count': 'review_count',
        'comment_num': 'review_count'
    }
    
    # 检查并处理重复字段
    for duplicate_field, standard_field in duplicate_mappings.items():
        if duplicate_field in doc and standard_field in doc:
            # 如果标准字段为空，使用重复字段的值
            if not doc[standard_field] and doc[duplicate_field]:
                doc[standard_field] = doc[duplicate_field]
            # 删除重复字段
            del doc[duplicate_field]
        elif duplicate_field in doc:
            # 如果只有重复字段，重命名为标准字段
            doc[standard_field] = doc[duplicate_field]
            del doc[duplicate_field]
    
    return doc


def validate_sku(doc: Dict[str, Any]) -> bool:
    """验证SKU字段的有效性"""
    sku = doc.get('sku')
    if not sku:
        return False
    
    # 确保SKU是字符串并且只包含数字
    sku_str = str(sku).strip()
    return sku_str.isdigit() and 6 <= len(sku_str) <= 10


def remove_invalid_documents(collection: Collection, batch_size: int = 1000) -> int:
    """移除无效的文档（如缺少SKU或标题）"""
    # 查找缺少SKU或标题的文档
    invalid_filter = {
        '$or': [
            {'sku': {'$exists': False}},
            {'sku': None},
            {'sku': ''},
            {'title': {'$exists': False}},
            {'title': None},
            {'title': ''}
        ]
    }
    
    # 获取符合条件的文档数量
    invalid_count = collection.count_documents(invalid_filter)
    logger.info(f"发现 {invalid_count} 个无效文档（缺少SKU或标题）")
    
    if invalid_count == 0:
        return 0
    
    # 批量删除
    deleted_count = 0
    try:
        # 使用批量删除
        result = collection.delete_many(invalid_filter)
        deleted_count = result.deleted_count
        logger.info(f"成功删除 {deleted_count} 个无效文档")
    except Exception as e:
        logger.error(f"删除无效文档失败: {e}")
    
    return deleted_count


def remove_duplicates_by_sku(collection: Collection, keep_latest: bool = True, batch_size: int = 1000) -> int:
    """根据SKU去重，保留最新或最旧的文档"""
    logger.info("开始按SKU去重处理...")
    
    # 获取所有唯一的SKU
    pipeline = [
        {'$group': {'_id': '$sku', 'count': {'$sum': 1}, 'ids': {'$push': '$_id'}}}
    ]
    
    # 使用聚合获取重复的SKU
    duplicates = list(collection.aggregate(pipeline))
    
    duplicate_skus = [d for d in duplicates if d['count'] > 1]
    logger.info(f"发现 {len(duplicate_skus)} 个重复的SKU")
    
    total_deleted = 0
    
    for duplicate in duplicate_skus:
        sku = duplicate['_id']
        count = duplicate['count']
        ids = duplicate['ids']
        
        # 只保留一个文档，删除其余的
        if count > 1:
            # 确定要删除的ID列表
            if keep_latest:
                # 查找最新的文档
                latest_doc = collection.find_one({'sku': sku}, sort=[('updated_at', -1)])
                if latest_doc and '_id' in latest_doc:
                    # 从删除列表中移除最新文档的ID
                    ids.remove(latest_doc['_id'])
            else:
                # 保留第一个文档
                ids = ids[1:]
            
            # 删除多余的文档
            if ids:
                try:
                    result = collection.delete_many({'_id': {'$in': ids}})
                    deleted = result.deleted_count
                    total_deleted += deleted
                    logger.info(f"SKU {sku}: 保留1个文档，删除{deleted}个重复文档")
                except Exception as e:
                    logger.error(f"删除SKU {sku}的重复文档失败: {e}")
    
    logger.info(f"去重完成，总共删除 {total_deleted} 个重复文档")
    return total_deleted


def clean_documents(collection: Collection, operations: List[str], batch_size: int = 1000, dry_run: bool = False) -> Dict[str, int]:
    """批量清理文档"""
    results = {
        'processed': 0,
        'updated': 0,
        'errors': 0
    }
    
    logger.info(f"开始批量清理，每次处理 {batch_size} 个文档")
    logger.info(f"执行操作: {', '.join(operations)}")
    
    if dry_run:
        logger.warning("执行测试模式，不会实际修改数据")
    
    # 获取所有文档的ID，分批处理
    cursor = collection.find({}, {'_id': 1}, batch_size=batch_size)
    
    batch_ids = []
    for doc in cursor:
        batch_ids.append(doc['_id'])
        
        if len(batch_ids) >= batch_size:
            # 处理当前批次
            batch_results = process_document_batch(collection, batch_ids, operations, dry_run)
            results['processed'] += batch_results['processed']
            results['updated'] += batch_results['updated']
            results['errors'] += batch_results['errors']
            
            # 清空批次
            batch_ids = []
            logger.info(f"进度: 已处理 {results['processed']} 个文档，更新 {results['updated']} 个，错误 {results['errors']} 个")
    
    # 处理剩余的文档
    if batch_ids:
        batch_results = process_document_batch(collection, batch_ids, operations, dry_run)
        results['processed'] += batch_results['processed']
        results['updated'] += batch_results['updated']
        results['errors'] += batch_results['errors']
    
    logger.info(f"批量清理完成: 总共处理 {results['processed']} 个文档，更新 {results['updated']} 个，错误 {results['errors']} 个")
    return results


def process_document_batch(collection: Collection, ids: List[Any], operations: List[str], dry_run: bool) -> Dict[str, int]:
    """处理单个批次的文档"""
    results = {
        'processed': 0,
        'updated': 0,
        'errors': 0
    }
    
    # 获取文档
    documents = list(collection.find({'_id': {'$in': ids}}))
    
    # 准备批量更新操作
    bulk_operations = []
    
    for doc in documents:
        results['processed'] += 1
        original_doc = doc.copy()
        
        try:
            # 执行清理操作
            if 'price' in operations:
                doc = clean_price_field(doc)
            if 'text' in operations:
                doc = clean_text_fields(doc)
            if 'number' in operations:
                doc = clean_number_fields(doc)
            if 'date' in operations:
                doc = standardize_date_fields(doc)
            if 'duplicate_fields' in operations:
                doc = remove_duplicate_fields(doc)
            
            # 检查文档是否被修改
            if doc != original_doc:
                # 添加更新时间
                doc['updated_at'] = datetime.datetime.now()
                
                if not dry_run:
                    # 添加到批量更新操作
                    bulk_operations.append(pymongo.UpdateOne(
                        {'_id': doc['_id']},
                        {'$set': doc}
                    ))
                
                results['updated'] += 1
        
        except Exception as e:
            logger.error(f"处理文档 {doc.get('_id')} 失败: {e}")
            results['errors'] += 1
    
    # 执行批量更新
    if bulk_operations and not dry_run:
        try:
            collection.bulk_write(bulk_operations)
        except BulkWriteError as e:
            logger.error(f"批量更新失败: {e.details}")
            results['errors'] += len(bulk_operations)
            results['updated'] -= len(bulk_operations)
    
    return results


def add_missing_indexes(collection: Collection) -> int:
    """添加缺失的索引"""
    # 推荐的索引列表
    recommended_indexes = [
        ('sku', pymongo.ASCENDING),
        ('updated_at', pymongo.DESCENDING),
        ('price', pymongo.ASCENDING),
        ('shop_name', pymongo.ASCENDING),
        ('brand', pymongo.ASCENDING),
        ('crawl_time', pymongo.DESCENDING)
    ]
    
    # 获取现有的索引
    existing_indexes = collection.index_information()
    added_indexes = 0
    
    # 检查并添加缺失的索引
    for field, direction in recommended_indexes:
        # 检查是否已存在
        index_name = f"{field}_{direction}"
        if index_name not in existing_indexes:
            try:
                collection.create_index([(field, direction)], name=index_name)
                logger.info(f"添加索引: {field}")
                added_indexes += 1
            except Exception as e:
                logger.error(f"添加索引 {field} 失败: {e}")
    
    return added_indexes


def show_collection_stats(collection: Collection) -> None:
    """显示集合统计信息"""
    try:
        # 获取文档总数
        total_docs = collection.count_documents({})
        logger.info(f"文档总数: {total_docs}")
        
        # 获取无效文档数量
        invalid_docs = collection.count_documents({
            '$or': [
                {'sku': {'$exists': False}},
                {'sku': None},
                {'sku': ''},
                {'title': {'$exists': False}},
                {'title': None},
                {'title': ''}
            ]
        })
        logger.info(f"无效文档数（缺少SKU或标题）: {invalid_docs}")
        
        # 检查重复的SKU数量
        pipeline = [
            {'$group': {'_id': '$sku', 'count': {'$sum': 1}}},
            {'$match': {'count': {'$gt': 1}}}
        ]
        duplicate_skus = list(collection.aggregate(pipeline))
        logger.info(f"重复的SKU数量: {len(duplicate_skus)}")
        
        # 显示索引信息
        indexes = collection.index_information()
        logger.info(f"索引数量: {len(indexes)}")
        for name, info in indexes.items():
            logger.info(f"  - {name}: {info}")
            
        # 显示字段缺失情况统计
        if total_docs > 0:
            # 检查一些关键字段的缺失情况
            key_fields = ['sku', 'title', 'price', 'brand', 'shop_name', 'crawl_time']
            logger.info("关键字段缺失情况:")
            for field in key_fields:
                missing_count = collection.count_documents({field: {'$exists': False}})
                if missing_count > 0:
                    percent = (missing_count / total_docs) * 100
                    logger.info(f"  - {field}: 缺失 {missing_count} 个 ({percent:.2f}%)")
                else:
                    logger.info(f"  - {field}: 全部存在")
    
    except Exception as e:
        logger.error(f"获取统计信息失败: {e}")


def parse_arguments() -> argparse.Namespace:
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='京东爬虫数据清理工具')
    
    # 操作类型参数
    operation_group = parser.add_mutually_exclusive_group(required=True)
    operation_group.add_argument('--clean', action='store_true', help='执行数据清理操作')
    operation_group.add_argument('--remove-duplicates', action='store_true', help='移除重复文档')
    operation_group.add_argument('--remove-invalid', action='store_true', help='移除无效文档')
    operation_group.add_argument('--add-indexes', action='store_true', help='添加缺失的索引')
    operation_group.add_argument('--stats', action='store_true', help='显示集合统计信息')
    
    # 清理操作参数
    parser.add_argument('--operations', nargs='+', default=['all'], 
                        choices=['all', 'price', 'text', 'number', 'date', 'duplicate_fields'],
                        help='指定要执行的清理操作')
    
    # 通用参数
    parser.add_argument('--collection', help='集合名称（默认使用配置中的集合）')
    parser.add_argument('--batch-size', type=int, default=1000, help='批量处理大小')
    parser.add_argument('--dry-run', action='store_true', help='测试模式，不实际修改数据')
    parser.add_argument('--keep-latest', action='store_true', default=True, help='去重时保留最新文档（默认）')
    parser.add_argument('--keep-oldest', action='store_true', help='去重时保留最旧文档')
    
    return parser.parse_args()


def main():
    """主函数"""
    try:
        # 解析命令行参数
        args = parse_arguments()
        
        # 加载配置
        config = load_config()
        
        # 连接MongoDB
        db = connect_mongodb(config)
        
        # 获取集合
        collection = get_collection(db, args.collection, config)
        
        # 显示统计信息
        if args.stats:
            show_collection_stats(collection)
            return
        
        # 添加缺失的索引
        if args.add_indexes:
            added_count = add_missing_indexes(collection)
            logger.info(f"索引操作完成，添加了 {added_count} 个新索引")
            return
        
        # 移除无效文档
        if args.remove_invalid:
            deleted_count = remove_invalid_documents(collection, args.batch_size)
            logger.info(f"无效文档清理完成，删除了 {deleted_count} 个文档")
            return
        
        # 移除重复文档
        if args.remove_duplicates:
            keep_latest = args.keep_latest
            if args.keep_oldest:
                keep_latest = False
            deleted_count = remove_duplicates_by_sku(collection, keep_latest, args.batch_size)
            logger.info(f"去重操作完成，删除了 {deleted_count} 个重复文档")
            return
        
        # 执行清理操作
        if args.clean:
            operations = args.operations
            if 'all' in operations:
                operations = ['price', 'text', 'number', 'date', 'duplicate_fields']
            
            results = clean_documents(collection, operations, args.batch_size, args.dry_run)
            
            # 显示总结
            logger.info("=" * 60)
            logger.info("清理操作总结")
            logger.info(f"处理的文档总数: {results['processed']}")
            logger.info(f"成功更新的文档: {results['updated']}")
            logger.info(f"处理失败的文档: {results['errors']}")
            if args.dry_run:
                logger.warning("注意：这是测试模式的结果，数据未被实际修改")
            logger.info("=" * 60)
            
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