"""认证控制器"""
import sys
import os
from datetime import timedelta
from jd_crawler.utils.logger import get_logger
from jd_crawler.utils.auth import (
    create_access_token,
    authenticate_user,
    AuthError,
    ACCESS_TOKEN_EXPIRE_MINUTES
)

# 初始化日志记录器
logger = get_logger('auth_controller')


def login(username, password):
    """
    用户登录
    
    Args:
        username (str): 用户名
        password (str): 密码
    
    Returns:
        dict: 登录结果，包含访问令牌和用户信息
    """
    try:
        logger.info(f"用户登录尝试: {username}")
        
        # 验证用户
        user = authenticate_user(username, password)
        if not user:
            logger.warning(f"登录失败: 用户名或密码错误 - {username}")
            return {
                'status': 'error',
                'message': '用户名或密码错误',
                'code': 401
            }
        
        # 创建访问令牌
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": username, "permissions": user["permissions"]},
            expires_delta=access_token_expires
        )
        
        logger.info(f"登录成功: {username}")
        
        return {
            'status': 'success',
            'message': '登录成功',
            'data': {
                'access_token': access_token,
                'token_type': 'bearer',
                'expires_in': ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                'user': {
                    'username': username,
                    'permissions': user["permissions"]
                }
            },
            'code': 200
        }
        
    except Exception as e:
        logger.error(f"登录过程中发生错误: {str(e)}", exc_info=True)
        return {
            'status': 'error',
            'message': f'登录失败: {str(e)}',
            'code': 500
        }


def refresh_token(token):
    """
    刷新访问令牌
    
    Args:
        token (str): 旧的访问令牌
    
    Returns:
        dict: 刷新结果，包含新的访问令牌
    """
    try:
        logger.info("刷新令牌请求")
        
        # 在实际应用中，这里应该验证旧令牌并刷新
        # 由于我们的简单实现没有刷新令牌机制，这里返回错误
        return {
            'status': 'error',
            'message': '刷新令牌功能暂未实现',
            'code': 501
        }
        
    except Exception as e:
        logger.error(f"刷新令牌过程中发生错误: {str(e)}", exc_info=True)
        return {
            'status': 'error',
            'message': f'刷新令牌失败: {str(e)}',
            'code': 500
        }


def logout(token):
    """
    用户登出
    
    Args:
        token (str): 访问令牌
    
    Returns:
        dict: 登出结果
    """
    try:
        logger.info("用户登出请求")
        
        # 在实际应用中，这里应该将令牌加入黑名单
        # 由于我们的简单实现没有令牌黑名单机制，这里直接返回成功
        
        return {
            'status': 'success',
            'message': '登出成功',
            'code': 200
        }
        
    except Exception as e:
        logger.error(f"登出过程中发生错误: {str(e)}", exc_info=True)
        return {
            'status': 'error',
            'message': f'登出失败: {str(e)}',
            'code': 500
        }


def get_user_info(user_info):
    """
    获取用户信息
    
    Args:
        user_info (dict): 用户信息
    
    Returns:
        dict: 用户信息响应
    """
    try:
        logger.info(f"获取用户信息: {user_info.get('username')}")
        
        return {
            'status': 'success',
            'message': '获取用户信息成功',
            'data': {
                'username': user_info.get('username'),
                'permissions': user_info.get('permissions', [])
            },
            'code': 200
        }
        
    except Exception as e:
        logger.error(f"获取用户信息过程中发生错误: {str(e)}", exc_info=True)
        return {
            'status': 'error',
            'message': f'获取用户信息失败: {str(e)}',
            'code': 500
        }