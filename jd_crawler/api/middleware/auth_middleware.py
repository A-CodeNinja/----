"""认证中间件"""
import sys
import os
from flask import request, jsonify
from functools import wraps
from jd_crawler.utils.logger import get_logger
from jd_crawler.utils.auth import verify_token, get_user_from_token, has_permission, AuthError

# 初始化日志记录器
logger = get_logger('auth_middleware')


def token_required(f):
    """
    需要令牌的装饰器
    
    Args:
        f (function): 被装饰的函数
    
    Returns:
        function: 装饰后的函数
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        
        # 从请求头获取令牌
        auth_header = request.headers.get('Authorization')
        if auth_header:
            try:
                # Bearer <token>
                token_type, token = auth_header.split(' ', 1)
                if token_type.lower() != 'bearer':
                    return jsonify({
                        'status': 'error',
                        'message': '无效的认证类型',
                        'code': 401
                    }), 401
            except ValueError:
                return jsonify({
                    'status': 'error',
                    'message': '认证头格式错误',
                    'code': 401
                }), 401
        
        # 检查令牌是否存在
        if not token:
            logger.warning('请求缺少认证令牌')
            return jsonify({
                'status': 'error',
                'message': '请提供认证令牌',
                'code': 401
            }), 401
        
        try:
            # 验证令牌
            user_info = get_user_from_token(token)
            logger.info(f"用户认证成功: {user_info.get('username')}")
            
            # 将用户信息添加到请求上下文中
            request.current_user = user_info
            
        except AuthError as e:
            logger.warning(f"令牌验证失败: {str(e)}")
            return jsonify({
                'status': 'error',
                'message': str(e),
                'code': 401
            }), 401
        except Exception as e:
            logger.error(f"认证过程中发生错误: {str(e)}", exc_info=True)
            return jsonify({
                'status': 'error',
                'message': '认证失败',
                'code': 401
            }), 401
        
        return f(*args, **kwargs)
    
    return decorated


def permission_required(required_permission):
    """
    需要特定权限的装饰器
    
    Args:
        required_permission (str): 所需权限
    
    Returns:
        function: 装饰器
    """
    def decorator(f):
        @wraps(f)
        @token_required  # 先验证令牌
        def decorated(*args, **kwargs):
            # 获取用户信息
            user_info = request.current_user
            
            # 检查权限
            if not has_permission(user_info, required_permission):
                logger.warning(
                    f"权限不足: 用户 {user_info.get('username')} 缺少权限 {required_permission}"
                )
                return jsonify({
                    'status': 'error',
                    'message': '权限不足，无法执行此操作',
                    'code': 403
                }), 403
            
            logger.info(
                f"权限验证成功: 用户 {user_info.get('username')} 拥有权限 {required_permission}"
            )
            return f(*args, **kwargs)
        
        return decorated
    
    return decorator


def admin_required(f):
    """
    需要管理员权限的装饰器
    
    Args:
        f (function): 被装饰的函数
    
    Returns:
        function: 装饰后的函数
    """
    return permission_required('admin')(f)


def crawler_control_required(f):
    """
    需要爬虫控制权限的装饰器
    
    Args:
        f (function): 被装饰的函数
    
    Returns:
        function: 装饰后的函数
    """
    return permission_required('crawler_control')(f)


def data_view_required(f):
    """
    需要数据查看权限的装饰器
    
    Args:
        f (function): 被装饰的函数
    
    Returns:
        function: 装饰后的函数
    """
    return permission_required('data_view')(f)


def api_access_required(f):
    """
    需要API访问权限的装饰器
    
    Args:
        f (function): 被装饰的函数
    
    Returns:
        function: 装饰后的函数
    """
    return permission_required('api_access')(f)