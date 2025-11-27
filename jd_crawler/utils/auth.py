"""认证工具模块"""
import os
import time
import jwt
from datetime import datetime, timedelta
from functools import wraps

# 尝试导入配置
try:
    from jd_crawler.config import config
    # 获取密钥，如果配置中没有则使用默认密钥
    SECRET_KEY = getattr(config, 'SECRET_KEY', 'default_secret_key_change_in_production')
    ALGORITHM = getattr(config, 'JWT_ALGORITHM', 'HS256')
    ACCESS_TOKEN_EXPIRE_MINUTES = getattr(config, 'ACCESS_TOKEN_EXPIRE_MINUTES', 30)
except ImportError:
    # 如果导入失败，使用默认值
    SECRET_KEY = 'default_secret_key_change_in_production'
    ALGORITHM = 'HS256'
    ACCESS_TOKEN_EXPIRE_MINUTES = 30


class AuthError(Exception):
    """认证错误异常类"""
    pass


def create_access_token(data: dict, expires_delta: timedelta = None):
    """
    创建访问令牌
    
    Args:
        data (dict): 要编码到令牌中的数据
        expires_delta (timedelta, optional): 过期时间增量
    
    Returns:
        str: JWT令牌
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str):
    """
    验证令牌
    
    Args:
        token (str): JWT令牌
    
    Returns:
        dict: 解码后的数据
    
    Raises:
        AuthError: 如果令牌无效或已过期
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise AuthError("令牌已过期")
    except jwt.InvalidTokenError:
        raise AuthError("无效的令牌")


def decode_token(token: str):
    """
    解码令牌但不验证签名（仅用于调试）
    
    Args:
        token (str): JWT令牌
    
    Returns:
        dict: 解码后的数据
    """
    try:
        # 警告：这个函数不会验证签名，仅用于调试
        payload = jwt.decode(token, options={"verify_signature": False})
        return payload
    except Exception as e:
        raise AuthError(f"解码令牌失败: {str(e)}")


def hash_password(password: str):
    """
    对密码进行哈希处理
    
    Args:
        password (str): 原始密码
    
    Returns:
        str: 哈希后的密码
    """
    # 注意：在生产环境中应该使用更安全的哈希算法，如bcrypt
    # 这里使用简单的哈希方式作为示例
    import hashlib
    return hashlib.sha256(password.encode() + SECRET_KEY.encode()).hexdigest()


def verify_password(plain_password: str, hashed_password: str):
    """
    验证密码
    
    Args:
        plain_password (str): 明文密码
        hashed_password (str): 哈希后的密码
    
    Returns:
        bool: 如果密码匹配返回True，否则返回False
    """
    return hash_password(plain_password) == hashed_password


def get_user_from_token(token: str):
    """
    从令牌中获取用户信息
    
    Args:
        token (str): JWT令牌
    
    Returns:
        dict: 用户信息
    
    Raises:
        AuthError: 如果令牌无效或用户信息不存在
    """
    payload = verify_token(token)
    username: str = payload.get("sub")
    if username is None:
        raise AuthError("令牌中缺少用户信息")
    return {
        "username": username,
        "user_id": payload.get("user_id"),
        "permissions": payload.get("permissions", [])
    }


def has_permission(user_info: dict, required_permission: str):
    """
    检查用户是否有权限
    
    Args:
        user_info (dict): 用户信息
        required_permission (str): 所需权限
    
    Returns:
        bool: 如果用户有权限返回True，否则返回False
    """
    permissions = user_info.get("permissions", [])
    # 超级管理员拥有所有权限
    if "admin" in permissions:
        return True
    return required_permission in permissions


def generate_default_users():
    """
    生成默认用户（仅用于测试）
    
    Returns:
        dict: 用户字典，key为用户名，value为{password_hash, permissions}
    """
    # 注意：在生产环境中，用户信息应该存储在数据库中
    default_users = {
        "admin": {
            "password_hash": hash_password("admin123"),
            "permissions": ["admin", "crawler_control", "data_view", "api_access"]
        },
        "operator": {
            "password_hash": hash_password("operator123"),
            "permissions": ["crawler_control", "data_view", "api_access"]
        },
        "viewer": {
            "password_hash": hash_password("viewer123"),
            "permissions": ["data_view", "api_access"]
        }
    }
    return default_users


# 全局默认用户存储（仅用于测试）
default_users = generate_default_users()


def authenticate_user(username: str, password: str):
    """
    验证用户
    
    Args:
        username (str): 用户名
        password (str): 密码
    
    Returns:
        dict or None: 如果验证成功返回用户信息，否则返回None
    """
    user = default_users.get(username)
    if not user or not verify_password(password, user["password_hash"]):
        return None
    return {
        "username": username,
        "permissions": user["permissions"]
    }