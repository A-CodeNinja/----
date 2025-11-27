"""爬虫控制控制器"""
import time
import uuid
import sys
import os
import threading
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from jd_crawler.utils.logger import get_logger
from jd_crawler.main import initialize_crawler, start_crawler_service, stop_crawler_service, pause_crawler_service, resume_crawler_service

logger = get_logger('api')

# 爬虫状态管理
crawler_state = {
    'status': 'stopped',  # running, stopped, paused, error
    'start_time': None,
    'config': {
        'threads': 10,
        'delay': 2.0,
        'running_mode': 'normal'
    },
    'stats': {
        'total_tasks': 0,
        'completed_tasks': 0,
        'failed_tasks': 0,
        'pending_tasks': 0,
        'current_speed': 0,
        'average_time': 0
    },
    'crawler_id': None
}

# 爬虫线程和数据库连接
crawler_thread = None
db_connections = None

def start_crawler(threads=None, delay=None, start_mode=None):
    """启动爬虫"""
    global crawler_thread, db_connections
    
    try:
        # 检查爬虫是否已经在运行
        if crawler_state['status'] == 'running':
            logger.warning("爬虫已经在运行中")
            return {
                'code': 400,
                'message': '爬虫已经在运行中',
                'error': 'Crawler is already running'
            }
        
        # 更新配置
        if threads:
            crawler_state['config']['threads'] = threads
        if delay:
            crawler_state['config']['delay'] = delay
        if start_mode:
            crawler_state['config']['running_mode'] = start_mode
        
        logger.info("准备启动爬虫")
        
        # 初始化数据库连接
        db_connections = initialize_crawler()
        
        # 更新状态
        crawler_state['status'] = 'running'
        crawler_state['start_time'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        crawler_state['crawler_id'] = f"crawler_{time.strftime('%Y%m%d_%H%M%S', time.gmtime())}"
        
        # 创建并启动爬虫线程
        crawler_thread = threading.Thread(
            target=start_crawler_service,
            name='CrawlerThread',
            args=(db_connections,),
            kwargs=crawler_state['config']
        )
        crawler_thread.daemon = True  # 设置为守护线程
        crawler_thread.start()
        
        logger.info(f"爬虫已启动，ID: {crawler_state['crawler_id']}, 配置: {crawler_state['config']}")
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'crawler_id': crawler_state['crawler_id'],
                'status': crawler_state['status'],
                'threads': crawler_state['config']['threads'],
                'delay': crawler_state['config']['delay'],
                'start_time': crawler_state['start_time']
            }
        }
    except Exception as e:
        logger.error(f"启动爬虫失败: {str(e)}", exc_info=True)
        crawler_state['status'] = 'error'
        return {
            'code': 500,
            'message': '启动爬虫失败',
            'error': str(e)
        }

def stop_crawler(force=False):
    """停止爬虫"""
    global crawler_thread, db_connections
    
    try:
        if crawler_state['status'] == 'stopped':
            return {
                'code': 400,
                'message': '爬虫未运行',
                'error': 'Crawler is not running'
            }
        
        crawler_state['status'] = 'stopping'
        stopped_at = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        
        logger.info(f"准备停止爬虫，强制停止: {force}")
        
        # 调用实际的爬虫停止逻辑
        if db_connections:
            stop_crawler_service(db_connections, force=force)
            db_connections = None
        
        # 等待爬虫线程结束
        if crawler_thread and crawler_thread.is_alive():
            crawler_thread.join(timeout=5)  # 等待最多5秒
            if crawler_thread.is_alive():
                logger.warning('爬虫线程未能在超时时间内结束')
        
        crawler_thread = None
        crawler_state['status'] = 'stopped'
        
        logger.info(f"爬虫已停止，强制停止: {force}")
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'status': crawler_state['status'],
                'stopped_at': stopped_at
            }
        }
    except Exception as e:
        logger.error(f"停止爬虫失败: {str(e)}", exc_info=True)
        return {
            'code': 500,
            'message': '停止爬虫失败',
            'error': str(e)
        }

def get_crawler_status():
    """获取爬虫状态"""
    try:
        # 计算运行时间
        uptime = '00:00:00'
        if crawler_state['start_time'] and crawler_state['status'] in ['running', 'paused']:
            start_timestamp = time.mktime(time.strptime(crawler_state['start_time'], '%Y-%m-%dT%H:%M:%SZ'))
            current_timestamp = time.time()
            seconds = int(current_timestamp - start_timestamp)
            hours, remainder = divmod(seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            uptime = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'status': crawler_state['status'],
                'start_time': crawler_state['start_time'],
                'uptime': uptime,
                'stats': crawler_state['stats'],
                'config': crawler_state['config']
            }
        }
    except Exception as e:
        logger.error(f"获取爬虫状态失败: {str(e)}")
        return {
            'code': 500,
            'message': '获取爬虫状态失败',
            'error': str(e)
        }

def pause_crawler():
    """暂停爬虫"""
    try:
        if crawler_state['status'] != 'running':
            return {
                'code': 400,
                'message': '爬虫未在运行状态',
                'error': 'Crawler is not running'
            }
        
        # 调用实际的爬虫暂停逻辑
        pause_crawler_service(db_connections)
        
        crawler_state['status'] = 'paused'
        crawler_state['paused_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        
        logger.info("爬虫已暂停")
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'status': crawler_state['status'],
                'paused_at': crawler_state['paused_at']
            }
        }
    except Exception as e:
        logger.error(f"暂停爬虫失败: {str(e)}", exc_info=True)
        return {
            'code': 500,
            'message': '暂停爬虫失败',
            'error': str(e)
        }

def resume_crawler():
    """恢复爬虫"""
    try:
        if crawler_state['status'] != 'paused':
            return {
                'code': 400,
                'message': '爬虫未在暂停状态',
                'error': 'Crawler is not paused'
            }
        
        # 调用实际的爬虫恢复逻辑
        resume_crawler_service(db_connections)
        
        crawler_state['status'] = 'running'
        crawler_state['resumed_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        
        logger.info("爬虫已恢复运行")
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'status': crawler_state['status'],
                'resumed_at': crawler_state['resumed_at']
            }
        }
    except Exception as e:
        logger.error(f"恢复爬虫失败: {str(e)}", exc_info=True)
        return {
            'code': 500,
            'message': '恢复爬虫失败',
            'error': str(e)
        }