"""任务管理控制器"""
import time
import uuid
import sys
import os
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from jd_crawler.utils.logger import get_logger
from jd_crawler.utils.database import get_redis_client, get_mongo_client

logger = get_logger('api')

# 模拟任务队列（实际应使用Redis）
task_queue = {
    'pending_tasks': 100,
    'processing_tasks': 5,
    'failed_tasks': 10,
    'completed_tasks': 90,
    'queue_depth': {
        'high_priority': 30,
        'medium_priority': 50,
        'low_priority': 20
    }
}

# 模拟失败任务列表
failed_tasks = [
    {
        'task_id': 'task_1',
        'sku': '1000123456',
        'error_type': 'captcha',
        'error_message': '验证码处理失败',
        'retry_count': 2,
        'last_attempt': '2024-11-21T09:50:00Z',
        'priority': 50
    }
]

def add_task(skus=None, file_url=None, keyword=None, page_count=1, priority=10):
    """添加爬取任务"""
    try:
        if not any([skus, file_url, keyword]):
            return {
                'code': 400,
                'message': '参数错误',
                'error': '至少需要提供skus、file_url或keyword中的一项'
            }
        
        task_id = f"task_{time.strftime('%Y%m%d_%H%M%S', time.gmtime())}"
        added_count = len(skus) if skus else 1
        duplicate_count = 0
        
        # 这里应该调用实际的任务添加逻辑
        # redis_client = get_redis_client()
        # mongo_client = get_mongo_client()
        
        # 模拟添加任务
        task_queue['pending_tasks'] += added_count
        task_queue['queue_depth']['medium_priority'] += added_count
        
        logger.info(f"添加任务成功，任务ID: {task_id}, 添加数量: {added_count}")
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'task_id': task_id,
                'added_count': added_count,
                'duplicate_count': duplicate_count,
                'task_queue_size': task_queue['pending_tasks']
            }
        }
    except Exception as e:
        logger.error(f"添加任务失败: {str(e)}")
        return {
            'code': 500,
            'message': '添加任务失败',
            'error': str(e)
        }

def batch_add_skus(skus=None, batch_size=1000, priority=30):
    """批量添加SKU任务"""
    try:
        if not skus or not isinstance(skus, list):
            return {
                'code': 400,
                'message': '参数错误',
                'error': 'skus必须是非空列表'
            }
        
        batch_id = f"batch_{time.strftime('%Y%m%d_%H%M%S', time.gmtime())}"
        total_skus = len(skus)
        
        # 这里应该调用实际的批量添加逻辑
        # redis_client = get_redis_client()
        
        # 模拟批量添加
        task_queue['pending_tasks'] += total_skus
        task_queue['queue_depth']['medium_priority'] += total_skus
        
        logger.info(f"批量添加SKU成功，批次ID: {batch_id}, 数量: {total_skus}")
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'batch_id': batch_id,
                'total_skus': total_skus,
                'added_skus': total_skus,
                'queued_batches': 1
            }
        }
    except Exception as e:
        logger.error(f"批量添加SKU失败: {str(e)}")
        return {
            'code': 500,
            'message': '批量添加SKU失败',
            'error': str(e)
        }

def get_task_queue():
    """获取任务队列状态"""
    try:
        return {
            'code': 0,
            'message': 'success',
            'data': task_queue
        }
    except Exception as e:
        logger.error(f"获取任务队列状态失败: {str(e)}")
        return {
            'code': 500,
            'message': '获取任务队列状态失败',
            'error': str(e)
        }

def get_failed_tasks(page=1, page_size=20, error_type=None, retry_count_max=None):
    """查询失败任务"""
    try:
        # 过滤任务
        filtered_tasks = failed_tasks
        if error_type:
            filtered_tasks = [t for t in filtered_tasks if t['error_type'] == error_type]
        if retry_count_max is not None:
            filtered_tasks = [t for t in filtered_tasks if t['retry_count'] <= retry_count_max]
        
        # 分页
        total = len(filtered_tasks)
        start = (page - 1) * page_size
        end = start + page_size
        paginated_tasks = filtered_tasks[start:end]
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'total': total,
                'page': page,
                'page_size': page_size,
                'tasks': paginated_tasks
            }
        }
    except Exception as e:
        logger.error(f"查询失败任务失败: {str(e)}")
        return {
            'code': 500,
            'message': '查询失败任务失败',
            'error': str(e)
        }

def retry_tasks(task_ids=None, all=False, error_type=None, max_retry_count=3):
    """重试失败任务"""
    try:
        # 这里应该调用实际的重试逻辑
        # redis_client = get_redis_client()
        
        # 模拟重试
        retried_count = len(failed_tasks) if all else len(task_ids) if task_ids else 0
        remaining_failed_count = len(failed_tasks) - retried_count
        
        logger.info(f"重试失败任务成功，重试数量: {retried_count}")
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'retried_count': retried_count,
                'remaining_failed_count': remaining_failed_count
            }
        }
    except Exception as e:
        logger.error(f"重试失败任务失败: {str(e)}")
        return {
            'code': 500,
            'message': '重试失败任务失败',
            'error': str(e)
        }

def delete_task(task_id):
    """删除任务"""
    try:
        # 这里应该调用实际的删除逻辑
        # redis_client = get_redis_client()
        # mongo_client = get_mongo_client()
        
        logger.info(f"删除任务成功，任务ID: {task_id}")
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'deleted': True
            }
        }
    except Exception as e:
        logger.error(f"删除任务失败: {str(e)}")
        return {
            'code': 500,
            'message': '删除任务失败',
            'error': str(e)
        }