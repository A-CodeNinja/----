"""系统管理控制器"""
import psutil
import platform
import time
import sys
import os
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from jd_crawler.utils.logger import get_logger

# 初始化日志记录器
logger = get_logger('system_controller')

# 模拟系统配置数据
system_config = {
    'crawler_threads': 5,
    'request_timeout': 10,
    'retry_count': 3,
    'db_connection_string': 'mongodb://localhost:27017/',
    'log_level': 'INFO',
    'proxy_enabled': False
}


def get_system_status():
    """
    获取系统状态信息
    
    Returns:
        dict: 包含系统状态信息的字典
    """
    try:
        # 获取CPU使用率
        cpu_percent = psutil.cpu_percent(interval=1)
        
        # 获取内存使用情况
        memory = psutil.virtual_memory()
        memory_percent = memory.percent
        memory_used = memory.used / (1024 * 1024 * 1024)  # 转换为GB
        memory_total = memory.total / (1024 * 1024 * 1024)  # 转换为GB
        
        # 获取磁盘使用情况
        disk = psutil.disk_usage('/')
        disk_percent = disk.percent
        disk_used = disk.used / (1024 * 1024 * 1024)  # 转换为GB
        disk_total = disk.total / (1024 * 1024 * 1024)  # 转换为GB
        
        # 获取系统信息
        system_info = {
            'system': platform.system(),
            'release': platform.release(),
            'version': platform.version(),
            'machine': platform.machine(),
            'processor': platform.processor()
        }
        
        # 获取运行中的进程数
        process_count = len(psutil.pids())
        
        # 模拟爬虫服务状态
        crawler_status = {
            'running': False,  # 这里应该从实际的爬虫控制器获取状态
            'active_threads': 0,
            'tasks_completed': 0,
            'tasks_failed': 0,
            'tasks_pending': 0
        }
        
        # 组装系统状态响应
        status = {
            'cpu': {
                'usage_percent': cpu_percent
            },
            'memory': {
                'usage_percent': memory_percent,
                'used_gb': round(memory_used, 2),
                'total_gb': round(memory_total, 2)
            },
            'disk': {
                'usage_percent': disk_percent,
                'used_gb': round(disk_used, 2),
                'total_gb': round(disk_total, 2)
            },
            'system': system_info,
            'processes': process_count,
            'crawler_service': crawler_status
        }
        
        logger.info('获取系统状态成功')
        return status
        
    except Exception as e:
        logger.error(f'获取系统状态失败: {str(e)}')
        # 返回基本状态信息，即使部分信息获取失败
        return {
            'error': str(e),
            'basic_info': {
                'system': platform.system(),
                'timestamp': time.time()
            }
        }


def get_system_config():
    """
    获取系统配置信息
    
    Returns:
        dict: 系统配置信息
    """
    try:
        logger.info('获取系统配置成功')
        return system_config
    except Exception as e:
        logger.error(f'获取系统配置失败: {str(e)}')
        return {'error': str(e)}


def update_system_config(config_updates):
    """
    更新系统配置
    
    Args:
        config_updates (dict): 要更新的配置项
    
    Returns:
        dict: 更新后的配置信息和状态
    """
    try:
        # 验证配置参数
        valid_config_keys = set(system_config.keys())
        update_keys = set(config_updates.keys())
        
        # 检查是否有无效的配置键
        invalid_keys = update_keys - valid_config_keys
        if invalid_keys:
            logger.warning(f'收到无效的配置键: {invalid_keys}')
            return {
                'status': 'error',
                'message': f'无效的配置键: {invalid_keys}',
                'valid_keys': list(valid_config_keys)
            }
        
        # 更新配置
        system_config.update(config_updates)
        logger.info(f'系统配置已更新: {config_updates}')
        
        # 这里应该添加将配置保存到持久存储的逻辑
        # save_config_to_file(system_config)
        
        return {
            'status': 'success',
            'message': '系统配置已成功更新',
            'updated_config': config_updates,
            'current_config': system_config
        }
        
    except Exception as e:
        logger.error(f'更新系统配置失败: {str(e)}')
        return {
            'status': 'error',
            'message': f'更新配置时发生错误: {str(e)}'
        }