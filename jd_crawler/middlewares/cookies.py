#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Cookie 管理中间件
负责 Cookie 的存储、加载、验证和轮换
"""

import os
import sys
import json
import time
import random
import threading
from typing import Dict, Optional, List, Any
from datetime import datetime, timedelta

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import config
from jd_crawler.utils.logger import get_logger

logger = get_logger('cookies')


class CookieManager:
    """Cookie 管理器"""
    
    # Cookie 文件默认路径
    DEFAULT_COOKIE_FILE = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        'data', 'cookies.json'
    )
    
    # 必要的 Cookie 字段（用于验证）
    REQUIRED_COOKIES = ['__jdu', 'pin', 'unick', '_pst']
    
    def __init__(self, cookie_file: str = None, redis_client=None):
        """
        初始化 Cookie 管理器
        
        Args:
            cookie_file: Cookie 配置文件路径
            redis_client: Redis 客户端（用于分布式 Cookie 池）
        """
        self.cookie_file = cookie_file or self.DEFAULT_COOKIE_FILE
        self.redis_client = redis_client
        self._lock = threading.Lock()
        
        # Cookie 池: {account_id: CookieInfo}
        self._cookie_pool: Dict[str, Dict] = {}
        
        # 当前使用的 Cookie
        self._current_cookie: Optional[str] = None
        self._current_account: Optional[str] = None
        
        # 使用统计
        self.stats = {
            'total_accounts': 0,
            'active_accounts': 0,
            'expired_accounts': 0,
            'rotations': 0
        }
        
        # 尝试加载 Cookie
        self._load_cookies()
        
        logger.info(f"CookieManager 初始化完成, 已加载 {len(self._cookie_pool)} 个账号")
    
    def _load_cookies(self):
        """从文件加载 Cookie"""
        if not os.path.exists(self.cookie_file):
            logger.warning(f"Cookie 文件不存在: {self.cookie_file}")
            return
        
        try:
            with open(self.cookie_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if isinstance(data, dict):
                if 'cookies' in data:
                    # 格式: {"cookies": [...]}
                    cookies_list = data['cookies']
                else:
                    # 格式: {"account1": {...}, "account2": {...}}
                    cookies_list = [{'id': k, **v} for k, v in data.items()]
            elif isinstance(data, list):
                # 格式: [{...}, {...}]
                cookies_list = data
            else:
                logger.error("Cookie 文件格式不正确")
                return
            
            for item in cookies_list:
                self._add_cookie_from_config(item)
            
            self.stats['total_accounts'] = len(self._cookie_pool)
            self._update_active_count()
            
        except json.JSONDecodeError as e:
            logger.error(f"Cookie 文件 JSON 解析失败: {str(e)}")
        except Exception as e:
            logger.error(f"加载 Cookie 失败: {str(e)}")
    
    def _add_cookie_from_config(self, config: Dict):
        """从配置添加单个 Cookie"""
        account_id = config.get('id') or config.get('account') or config.get('username')
        cookie_string = config.get('cookie') or config.get('cookies')
        
        if not account_id:
            account_id = f"account_{len(self._cookie_pool) + 1}"
        
        if cookie_string:
            self._cookie_pool[account_id] = {
                'cookie': cookie_string,
                'added_at': datetime.now().isoformat(),
                'last_used': None,
                'use_count': 0,
                'fail_count': 0,
                'is_valid': True,
                'username': config.get('username'),
                'note': config.get('note')
            }
    
    def _save_cookies(self):
        """保存 Cookie 到文件"""
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(self.cookie_file), exist_ok=True)
            
            data = {
                'updated_at': datetime.now().isoformat(),
                'cookies': []
            }
            
            for account_id, info in self._cookie_pool.items():
                data['cookies'].append({
                    'id': account_id,
                    'cookie': info['cookie'],
                    'username': info.get('username'),
                    'note': info.get('note'),
                    'is_valid': info.get('is_valid', True),
                    'added_at': info.get('added_at'),
                    'last_used': info.get('last_used'),
                    'use_count': info.get('use_count', 0)
                })
            
            with open(self.cookie_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            logger.debug("Cookie 已保存到文件")
            
        except Exception as e:
            logger.error(f"保存 Cookie 失败: {str(e)}")
    
    def _update_active_count(self):
        """更新活跃账号统计"""
        active = sum(1 for info in self._cookie_pool.values() if info.get('is_valid', True))
        expired = len(self._cookie_pool) - active
        self.stats['active_accounts'] = active
        self.stats['expired_accounts'] = expired
    
    def add_cookie(self, cookie: str, account_id: str = None, 
                   username: str = None, note: str = None) -> bool:
        """
        添加 Cookie
        
        Args:
            cookie: Cookie 字符串
            account_id: 账号标识
            username: 用户名
            note: 备注
        
        Returns:
            bool: 是否添加成功
        """
        with self._lock:
            if not account_id:
                account_id = f"account_{len(self._cookie_pool) + 1}"
            
            self._cookie_pool[account_id] = {
                'cookie': cookie,
                'added_at': datetime.now().isoformat(),
                'last_used': None,
                'use_count': 0,
                'fail_count': 0,
                'is_valid': True,
                'username': username,
                'note': note
            }
            
            self.stats['total_accounts'] = len(self._cookie_pool)
            self._update_active_count()
            
            # 保存到文件
            self._save_cookies()
            
            logger.info(f"添加 Cookie: {account_id}")
            return True
    
    def get_cookie(self, rotate: bool = True) -> Optional[str]:
        """
        获取一个可用的 Cookie
        
        Args:
            rotate: 是否轮换（使用不同账号）
        
        Returns:
            str: Cookie 字符串
        """
        with self._lock:
            if not self._cookie_pool:
                logger.warning("Cookie 池为空")
                return None
            
            # 获取所有有效的 Cookie
            valid_cookies = [
                (aid, info) for aid, info in self._cookie_pool.items()
                if info.get('is_valid', True)
            ]
            
            if not valid_cookies:
                logger.warning("没有可用的 Cookie")
                return None
            
            if rotate or not self._current_cookie:
                # 轮换策略：选择使用次数最少的
                valid_cookies.sort(key=lambda x: x[1].get('use_count', 0))
                account_id, info = valid_cookies[0]
                
                self._current_account = account_id
                self._current_cookie = info['cookie']
                
                # 更新使用信息
                info['last_used'] = datetime.now().isoformat()
                info['use_count'] = info.get('use_count', 0) + 1
                
                self.stats['rotations'] += 1
                
                logger.debug(f"切换到 Cookie: {account_id}")
            
            return self._current_cookie
    
    def mark_invalid(self, account_id: str = None):
        """
        标记 Cookie 为无效
        
        Args:
            account_id: 账号标识，默认为当前账号
        """
        with self._lock:
            aid = account_id or self._current_account
            if aid and aid in self._cookie_pool:
                self._cookie_pool[aid]['is_valid'] = False
                self._cookie_pool[aid]['fail_count'] = self._cookie_pool[aid].get('fail_count', 0) + 1
                self._update_active_count()
                logger.warning(f"Cookie 已标记为无效: {aid}")
                
                # 如果当前使用的 Cookie 被标记，清除当前状态
                if aid == self._current_account:
                    self._current_cookie = None
                    self._current_account = None
    
    def mark_valid(self, account_id: str):
        """标记 Cookie 为有效"""
        with self._lock:
            if account_id in self._cookie_pool:
                self._cookie_pool[account_id]['is_valid'] = True
                self._update_active_count()
    
    def remove_cookie(self, account_id: str) -> bool:
        """删除 Cookie"""
        with self._lock:
            if account_id in self._cookie_pool:
                del self._cookie_pool[account_id]
                self.stats['total_accounts'] = len(self._cookie_pool)
                self._update_active_count()
                self._save_cookies()
                logger.info(f"删除 Cookie: {account_id}")
                return True
            return False
    
    def get_current_account(self) -> Optional[str]:
        """获取当前使用的账号"""
        return self._current_account
    
    def get_all_accounts(self) -> List[Dict]:
        """获取所有账号信息"""
        accounts = []
        for aid, info in self._cookie_pool.items():
            accounts.append({
                'id': aid,
                'username': info.get('username'),
                'is_valid': info.get('is_valid', True),
                'use_count': info.get('use_count', 0),
                'fail_count': info.get('fail_count', 0),
                'last_used': info.get('last_used'),
                'note': info.get('note')
            })
        return accounts
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return self.stats.copy()
    
    def validate_cookie(self, cookie: str) -> bool:
        """
        验证 Cookie 是否包含必要字段
        
        Args:
            cookie: Cookie 字符串
        
        Returns:
            bool: 是否有效
        """
        cookie_dict = self.parse_cookie_string(cookie)
        
        # 检查必要字段
        for field in self.REQUIRED_COOKIES:
            if field not in cookie_dict:
                logger.debug(f"Cookie 缺少必要字段: {field}")
                return False
        
        return True
    
    @staticmethod
    def parse_cookie_string(cookie: str) -> Dict[str, str]:
        """
        解析 Cookie 字符串为字典
        
        Args:
            cookie: Cookie 字符串
        
        Returns:
            Dict: Cookie 字典
        """
        result = {}
        for item in cookie.split(';'):
            item = item.strip()
            if '=' in item:
                key, value = item.split('=', 1)
                result[key.strip()] = value.strip()
        return result
    
    @staticmethod
    def dict_to_cookie_string(cookie_dict: Dict[str, str]) -> str:
        """将字典转换为 Cookie 字符串"""
        return '; '.join(f"{k}={v}" for k, v in cookie_dict.items())
    
    def clear(self):
        """清空所有 Cookie"""
        with self._lock:
            self._cookie_pool.clear()
            self._current_cookie = None
            self._current_account = None
            self.stats = {
                'total_accounts': 0,
                'active_accounts': 0,
                'expired_accounts': 0,
                'rotations': 0
            }
        logger.info("Cookie 池已清空")


# 创建全局 Cookie 管理器实例
_cookie_manager = None

def get_cookie_manager() -> CookieManager:
    """获取 Cookie 管理器实例"""
    global _cookie_manager
    if _cookie_manager is None:
        _cookie_manager = CookieManager()
    return _cookie_manager


def init_cookie_manager(cookie_file: str = None) -> CookieManager:
    """
    初始化 Cookie 管理器
    
    Args:
        cookie_file: Cookie 文件路径
    
    Returns:
        CookieManager: Cookie 管理器实例
    """
    global _cookie_manager
    _cookie_manager = CookieManager(cookie_file=cookie_file)
    return _cookie_manager


if __name__ == '__main__':
    # 测试代码
    print("测试 CookieManager...")
    
    # 创建管理器
    manager = CookieManager()
    
    # 添加测试 Cookie
    test_cookie = "__jdu=123456789; pin=testuser; unick=测试用户; _pst=testuser; thor=ABCDEF"
    manager.add_cookie(test_cookie, account_id="test_account", username="testuser", note="测试账号")
    
    print(f"\n已添加账号: {manager.get_all_accounts()}")
    
    # 获取 Cookie
    cookie = manager.get_cookie()
    print(f"\n获取到 Cookie: {cookie[:50]}..." if cookie else "没有可用 Cookie")
    
    # 验证 Cookie
    if cookie:
        is_valid = manager.validate_cookie(cookie)
        print(f"Cookie 验证: {is_valid}")
    
    print(f"\n统计信息: {manager.get_stats()}")
