#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据导出工具脚本
功能：从MongoDB导出爬虫数据，支持CSV、JSON等多种格式和自定义过滤条件
"""

import os
import sys
import json
import csv
import argparse
import logging
import datetime
from typing import Any, Dict, List, Optional, Union
from concurrent.futures import ThreadPoolExecutor
import pymongo
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.cursor import Cursor

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('export_data.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('export_data')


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


def parse_filter(filter_str: Optional[str]) -> Dict[str, Any]:
    """解析过滤条件字符串"""
    if not filter_str:
        return {}
    
    try:
        # 尝试直接解析JSON
        filter_dict = json.loads(filter_str)
        logger.info(f"使用过滤条件: {filter_dict}")
        return filter_dict
    except json.JSONDecodeError as e:
        logger.error(f"解析过滤条件失败: {e}")
        # 简单的键值对格式解析
        filter_dict = {}
        try:
            for part in filter_str.split(','):
                if ':' in part:
                    key, value = part.split(':', 1)
                    key = key.strip()
                    value = value.strip()
                    
                    # 尝试类型转换
                    if value.isdigit():
                        value = int(value)
                    elif value.lower() == 'true':
                        value = True
                    elif value.lower() == 'false':
                        value = False
                    elif value.lower() == 'null':
                        value = None
                    # 其他情况保持字符串
                    
                    filter_dict[key] = value
            logger.info(f"使用简单过滤条件: {filter_dict}")
            return filter_dict
        except Exception:
            logger.error("使用简单格式解析过滤条件也失败")
            raise


def get_export_cursor(
    collection: Collection,
    filter_dict: Dict[str, Any],
    projection: Optional[List[str]] = None,
    sort_by: Optional[str] = None,
    limit: Optional[int] = None
) -> Cursor:
    """获取要导出的数据游标"""
    # 构建投影字典
    projection_dict = None
    if projection:
        projection_dict = {field: 1 for field in projection}
        projection_dict['_id'] = 0  # 排除_id字段
    
    # 构建排序参数
    sort_params = None
    if sort_by:
        sort_fields = []
        for sort_part in sort_by.split(','):
            if ':' in sort_part:
                field, direction = sort_part.split(':', 1)
                field = field.strip()
                direction = int(direction.strip())
                sort_fields.append((field, direction))
            else:
                sort_fields.append((sort_part.strip(), 1))  # 默认升序
        sort_params = sort_fields
    
    # 获取游标
    query = collection.find(filter_dict, projection_dict)
    
    # 应用排序
    if sort_params:
        query = query.sort(sort_params)
    
    # 应用限制
    if limit:
        query = query.limit(limit)
    
    # 估计文档数量
    count = collection.count_documents(filter_dict)
    if limit:
        count = min(count, limit)
    logger.info(f"将导出大约 {count} 条记录")
    
    return query


def export_to_json(
    cursor: Cursor,
    output_file: str,
    batch_size: int = 1000,
    pretty: bool = False
) -> int:
    """导出数据为JSON格式"""
    count = 0
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            if not pretty:
                # 紧凑格式，每行一个JSON对象
                for doc in cursor:
                    # 转换ObjectId等特殊类型
                    doc = convert_special_types(doc)
                    json.dump(doc, f, ensure_ascii=False)
                    f.write('\n')
                    count += 1
                    if count % batch_size == 0:
                        logger.info(f"已导出 {count} 条记录")
                        f.flush()
            else:
                # 格式化的JSON数组
                f.write('[\n')
                first = True
                for doc in cursor:
                    doc = convert_special_types(doc)
                    if not first:
                        f.write(',\n')
                    first = False
                    json.dump(doc, f, ensure_ascii=False, indent=2)
                    count += 1
                    if count % batch_size == 0:
                        logger.info(f"已导出 {count} 条记录")
                        f.flush()
                f.write('\n]')
        
        logger.info(f"成功导出 {count} 条记录到 {output_file}")
        return count
    except Exception as e:
        logger.error(f"导出JSON失败: {e}")
        raise


def export_to_csv(
    cursor: Cursor,
    output_file: str,
    fields: Optional[List[str]] = None,
    batch_size: int = 1000
) -> int:
    """导出数据为CSV格式"""
    count = 0
    try:
        with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:  # 使用utf-8-sig以支持Excel打开
            writer = None
            headers_written = False
            
            for doc in cursor:
                # 转换ObjectId等特殊类型
                doc = convert_special_types(doc)
                
                # 扁平化嵌套字段
                flat_doc = flatten_dict(doc)
                
                # 确定字段列表
                if fields:
                    # 使用指定的字段列表
                    csv_fields = fields
                    # 确保所有指定字段都存在
                    for field in csv_fields:
                        if field not in flat_doc:
                            flat_doc[field] = ''
                else:
                    # 自动检测字段（只在第一次时）
                    if not headers_written:
                        csv_fields = sorted(flat_doc.keys())
                        headers_written = True
                    else:
                        csv_fields = None  # 使用已有的字段列表
                
                # 初始化CSV写入器
                if writer is None and csv_fields:
                    writer = csv.DictWriter(f, fieldnames=csv_fields)
                    writer.writeheader()
                    headers_written = True
                
                # 写入数据
                if writer:
                    # 只保留需要的字段
                    if csv_fields:
                        row_data = {k: flat_doc.get(k, '') for k in csv_fields}
                    else:
                        row_data = flat_doc
                    writer.writerow(row_data)
                    count += 1
                    
                    if count % batch_size == 0:
                        logger.info(f"已导出 {count} 条记录")
                        f.flush()
        
        logger.info(f"成功导出 {count} 条记录到 {output_file}")
        return count
    except Exception as e:
        logger.error(f"导出CSV失败: {e}")
        raise


def convert_special_types(obj: Any) -> Any:
    """转换特殊类型为可序列化的格式"""
    if isinstance(obj, dict):
        return {k: convert_special_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_special_types(item) for item in obj]
    elif isinstance(obj, (datetime.datetime, datetime.date)):
        return obj.isoformat()
    elif hasattr(obj, 'strftime'):  # 处理其他时间类型
        return obj.isoformat()
    elif hasattr(obj, '__str__'):  # 处理ObjectId等
        return str(obj)
    else:
        return obj


def flatten_dict(d: Dict[str, Any], parent_key: str = '', sep: str = '.') -> Dict[str, Any]:
    """扁平化嵌套字典"""
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        elif isinstance(v, list):
            # 列表转换为字符串
            items.append((new_key, json.dumps(v, ensure_ascii=False)))  # 使用JSON格式保留列表结构
        else:
            items.append((new_key, v))
    return dict(items)


def get_file_extension(filename: str) -> str:
    """获取文件扩展名（小写）"""
    _, ext = os.path.splitext(filename)
    return ext.lower().lstrip('.')


def generate_output_filename(format_type: str, prefix: Optional[str] = None) -> str:
    """生成输出文件名"""
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    if prefix:
        base_name = f"{prefix}_{timestamp}"
    else:
        base_name = f"jd_export_{timestamp}"
    
    extension = format_type.lower()
    if extension == 'csv':
        return f"{base_name}.csv"
    elif extension in ('json', 'jsonl'):
        return f"{base_name}.json"
    else:
        return f"{base_name}.json"  # 默认JSON格式


def show_collection_info(collection: Collection) -> None:
    """显示集合信息"""
    try:
        # 获取文档总数
        count = collection.count_documents({})
        logger.info(f"集合 {collection.name} 中的文档总数: {count}")
        
        # 获取集合的索引信息
        indexes = collection.index_information()
        logger.info(f"集合索引数量: {len(indexes)}")
        for name, index_info in indexes.items():
            logger.info(f"  - {name}: {index_info}")
        
        # 显示一些字段示例（如果文档数量合理）
        if count > 0:
            sample_doc = collection.find_one(projection={'_id': 0})
            if sample_doc:
                logger.info("文档字段示例:")
                for key, value in list(sample_doc.items())[:10]:  # 只显示前10个字段
                    value_str = str(value)
                    if len(value_str) > 50:
                        value_str = value_str[:50] + '...'
                    logger.info(f"  - {key}: {value_str}")
                if len(sample_doc) > 10:
                    logger.info(f"  ... 还有 {len(sample_doc) - 10} 个字段")
    except Exception as e:
        logger.error(f"获取集合信息失败: {e}")


def parse_arguments() -> argparse.Namespace:
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='京东爬虫数据导出工具')
    
    # 输出文件参数
    parser.add_argument('-o', '--output', help='输出文件路径')
    parser.add_argument('-f', '--format', choices=['csv', 'json', 'jsonl'], default='json', help='输出格式')
    parser.add_argument('--pretty', action='store_true', help='JSON格式美化输出')
    parser.add_argument('--prefix', help='输出文件名前缀')
    
    # 数据过滤参数
    parser.add_argument('-c', '--collection', help='集合名称（默认使用配置中的集合）')
    parser.add_argument('--filter', help='过滤条件（JSON格式或key:value,key2:value2格式）')
    parser.add_argument('--fields', nargs='+', help='要导出的字段列表')
    parser.add_argument('--sort', help='排序字段（格式：field:1或field:-1，多个字段用逗号分隔）')
    parser.add_argument('--limit', type=int, help='限制导出记录数')
    
    # 信息显示参数
    parser.add_argument('--info', action='store_true', help='显示集合信息')
    parser.add_argument('--batch-size', type=int, default=1000, help='批量处理大小')
    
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
        
        # 显示集合信息（如果需要）
        if args.info:
            show_collection_info(collection)
            return
        
        # 解析过滤条件
        filter_dict = parse_filter(args.filter)
        
        # 获取数据游标
        cursor = get_export_cursor(
            collection=collection,
            filter_dict=filter_dict,
            projection=args.fields,
            sort_by=args.sort,
            limit=args.limit
        )
        
        # 确定输出文件名
        if args.output:
            output_file = args.output
            # 如果没有扩展名，添加默认扩展名
            if not get_file_extension(output_file):
                output_file += f".{args.format}"
        else:
            output_file = generate_output_filename(args.format, args.prefix)
        
        logger.info(f"开始导出数据到 {output_file}")
        
        # 根据格式导出
        if args.format == 'csv':
            export_to_csv(cursor, output_file, args.fields, args.batch_size)
        else:  # json或jsonl
            export_to_json(cursor, output_file, args.batch_size, args.pretty)
        
        logger.info("导出完成！")
            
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