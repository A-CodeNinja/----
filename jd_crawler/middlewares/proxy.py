#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
代理 IP 管理中间件
负责代理的获取、验证、轮换和失效处理
"""

import os
import sys
import time
import random
import threading
import requests
from typing import Dict, Optional, List, Any
from collections import deque

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import config
from jd_crawler.utils.logger import get_logger

logger = get_logger('proxy')


class ProxyManager:
    """代理 IP 管理器"""
    
    def __init__(self, proxy_api: str = None, redis_client=None):
        """
        初始化代理管理器
        
        Args:
            proxy_api: 代理 API 地址
            redis_client: Redis 客户端（用于分布式代理池）
        """
        self.proxy_api = proxy_api or config.PROXY_API
        self.redis_client = redis_client
        self.use_proxy = config.USE_PROXY
        
        # 本地代理池
        self._proxy_pool = deque(maxlen=100)  # 最多保存100个代理
        self._failed_proxies = set()  # 失败的代理
        self._lock = threading.Lock()
        
        # 代理统计
        self.stats = {
            'total_fetched': 0,
            'total_used': 0,
            'total_failed': 0
        }
        
        logger.info(f"ProxyManager 初始化完成, 使用代理: {self.use_proxy}")
    
    def is_enabled(self) -> bool:
        """检查代理是否启用"""
        return self.use_proxy and bool(self.proxy_api)
    
    def fetch_proxies(self, count: int = 10) -> List[str]:
        """
        从代理 API 获取代理列表
        
        Args:
            count: 获取数量
        
        Returns:
            List[str]: 代理列表
        """
        if not self.proxy_api:
            logger.warning("未配置代理 API")
            return []
        
        try:
            # 请求代理 API
            # 不同的代理服务商 API 格式不同，这里提供通用模板
            response = requests.get(
                self.proxy_api,
                params={'count': count},
                timeout=10
            )
            
            if response.status_code == 200:
                # 解析代理列表（根据实际 API 返回格式调整）
                proxies = self._parse_proxy_response(response.text)
                
                with self._lock:
                    for proxy in proxies:
                        if proxy not in self._failed_proxies:
                            self._proxy_pool.append(proxy)
                    self.stats['total_fetched'] += len(proxies)
                
                logger.info(f"获取到 {len(proxies)} 个代理")
                return proxies
            else:
                logger.error(f"获取代理失败, HTTP {response.status_code}")
                
        except Exception as e:
            logger.error(f"获取代理异常: {str(e)}")
        
        return []
    
    def _parse_proxy_response(self, response_text: str) -> List[str]:
        """
        解析代理 API 响应
        
        支持的格式：
        1. 每行一个代理: ip:port
        2. JSON 数组: ["ip:port", ...]
        3. JSON 对象: {"data": [{"ip": "x.x.x.x", "port": 8080}, ...]}
        """
        proxies = []
        text = response_text.strip()
        
        try:
            # 尝试 JSON 解析
            import json
            data = json.loads(text)
            
            if isinstance(data, list):
                # JSON 数组格式
                for item in data:
                    if isinstance(item, str):
                        proxies.append(self._format_proxy(item))
                    elif isinstance(item, dict):
                        ip = item.get('ip') or item.get('host')
                        port = item.get('port')
                        if ip and port:
                            proxies.append(f"http://{ip}:{port}")
            
            elif isinstance(data, dict):
                # JSON 对象格式
                items = data.get('data') or data.get('proxies') or data.get('list') or []
                for item in items:
                    if isinstance(item, str):
                        proxies.append(self._format_proxy(item))
                    elif isinstance(item, dict):
                        ip = item.get('ip') or item.get('host')
                        port = item.get('port')
                        if ip and port:
                            proxies.append(f"http://{ip}:{port}")
                            
        except json.JSONDecodeError:
            # 非 JSON 格式，按行解析
            for line in text.split('\n'):
                line = line.strip()
                if line and ':' in line:
                    proxies.append(self._format_proxy(line))
        
        return proxies
    
    def _format_proxy(self, proxy: str) -> str:
        """格式化代理地址"""
        proxy = proxy.strip()
        if not proxy.startswith('http'):
            proxy = f"http://{proxy}"
        return proxy
    
    def get_proxy(self) -> Optional[str]:
        """
        获取一个可用的代理
        
        Returns:
            str: 代理地址，如果没有可用代理返回 None
        """
        if not self.use_proxy:
            return None
        
        with self._lock:
            # 如果池中代理不足，尝试获取新的
            if len(self._proxy_pool) < 5:
                self.fetch_proxies(10)
            
            # 从池中获取代理
            if self._proxy_pool:
                proxy = self._proxy_pool.popleft()
                self.stats['total_used'] += 1
                return proxy
        
        logger.warning("代理池为空")
        return None
    
    def return_proxy(self, proxy: str, success: bool = True):
        """
        归还代理到池中
        
        Args:
            proxy: 代理地址
            success: 是否请求成功
        """
        with self._lock:
            if success:
                # 成功的代理放回池尾
                if proxy not in self._proxy_pool:
                    self._proxy_pool.append(proxy)
            else:
                # 失败的代理加入黑名单
                self._failed_proxies.add(proxy)
                self.stats['total_failed'] += 1
                logger.debug(f"代理失效已移除: {proxy}")
    
    def mark_failed(self, proxy: str):
        """标记代理为失败"""
        self.return_proxy(proxy, success=False)
    
    def add_proxies(self, proxies: List[str]):
        """
        手动添加代理到池中
        
        Args:
            proxies: 代理列表
        """
        with self._lock:
            for proxy in proxies:
                formatted = self._format_proxy(proxy)
                if formatted not in self._failed_proxies:
                    self._proxy_pool.append(formatted)
            logger.info(f"手动添加 {len(proxies)} 个代理")
    
    def validate_proxy(self, proxy: str, test_url: str = None, timeout: int = 5) -> bool:
        """
        验证代理是否可用
        
        Args:
            proxy: 代理地址
            test_url: 测试 URL
            timeout: 超时时间
        
        Returns:
            bool: 是否可用
        """
        test_url = test_url or "https://www.jd.com"
        
        try:
            response = requests.get(
                test_url,
                proxies={'http': proxy, 'https': proxy},
                timeout=timeout,
                headers={'User-Agent': random.choice(config.USER_AGENTS)}
            )
            return response.status_code == 200
        except:
            return False
    
    def validate_all(self) -> Dict[str, int]:
        """
        验证池中所有代理
        
        Returns:
            Dict: 验证结果统计
        """
        result = {'valid': 0, 'invalid': 0}
        
        with self._lock:
            valid_proxies = []
            for proxy in list(self._proxy_pool):
                if self.validate_proxy(proxy):
                    valid_proxies.append(proxy)
                    result['valid'] += 1
                else:
                    self._failed_proxies.add(proxy)
                    result['invalid'] += 1
            
            self._proxy_pool.clear()
            self._proxy_pool.extend(valid_proxies)
        
        logger.info(f"代理验证完成: 有效={result['valid']}, 无效={result['invalid']}")
        return result
    
    def get_pool_size(self) -> int:
        """获取代理池大小"""
        return len(self._proxy_pool)
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            'pool_size': len(self._proxy_pool),
            'failed_count': len(self._failed_proxies),
            **self.stats
        }
    
    def clear(self):
        """清空代理池"""
        with self._lock:
            self._proxy_pool.clear()
            self._failed_proxies.clear()
        logger.info("代理池已清空")


# 静态代理列表支持（用于手动配置的代理）
class StaticProxyManager(ProxyManager):
    """静态代理管理器（使用配置的代理列表）"""
    
    def __init__(self, proxies: List[str] = None):
        """
        初始化静态代理管理器
        
        Args:
            proxies: 代理列表
        """
        super().__init__()
        if proxies:
            self.add_proxies(proxies)
    
    def fetch_proxies(self, count: int = 10) -> List[str]:
        """静态管理器不需要获取代理"""
        return []


# 创建全局代理管理器实例
_proxy_manager = None

def get_proxy_manager() -> ProxyManager:
    """获取代理管理器实例"""
    global _proxy_manager
    if _proxy_manager is None:
        _proxy_manager = ProxyManager()
    return _proxy_manager


def init_proxy_manager(proxy_api: str = None, proxies: List[str] = None) -> ProxyManager:
    """
    初始化代理管理器
    
    Args:
        proxy_api: 代理 API 地址
        proxies: 静态代理列表
    
    Returns:
        ProxyManager: 代理管理器实例
    """
    global _proxy_manager
    
    if proxies:
        _proxy_manager = StaticProxyManager(proxies)
    else:
        _proxy_manager = ProxyManager(proxy_api=proxy_api)
    
    return _proxy_manager


if __name__ == '__main__':
    # 测试代码
    print("测试 ProxyManager...")
    
    # 创建管理器
    manager = ProxyManager()
    
    # 手动添加测试代理
    test_proxies = [
        "127.0.0.1:7890",  # 本地代理示例
        "127.0.0.1:1080"
    ]
    manager.add_proxies(test_proxies)
    
    print(f"代理池大小: {manager.get_pool_size()}")
    
    # 获取代理
    proxy = manager.get_proxy()
    print(f"获取到代理: {proxy}")
    
    if proxy:
        # 验证代理
        is_valid = manager.validate_proxy(proxy)
        print(f"代理验证结果: {is_valid}")
        
        # 归还代理
        manager.return_proxy(proxy, success=is_valid)
    
    print(f"统计信息: {manager.get_stats()}")
