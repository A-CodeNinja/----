#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
HTTP 请求处理器
负责发送请求、管理 Headers、处理响应
"""

import os
import sys
import time
import random
import requests
from typing import Dict, Optional, Any, Tuple
from urllib.parse import urljoin

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import config
from jd_crawler.utils.logger import get_logger

logger = get_logger('request_handler')


class RequestHandler:
    """HTTP 请求处理器"""
    
    # 京东常用域名
    JD_DOMAINS = {
        'main': 'https://www.jd.com',
        'item': 'https://item.jd.com',
        'search': 'https://search.jd.com',
        'price': 'https://p.3.cn',
        'stock': 'https://c0.3.cn',
        'comment': 'https://club.jd.com',
        'api': 'https://api.m.jd.com',
    }
    
    # 默认请求头
    DEFAULT_HEADERS = {
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Cache-Control': 'max-age=0',
        'Upgrade-Insecure-Requests': '1',
        'sec-ch-ua': '"Google Chrome";v="119", "Chromium";v="119", "Not?A_Brand";v="24"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
    }
    
    def __init__(self, cookies: str = None, proxy: str = None, timeout: int = None):
        """
        初始化请求处理器
        
        Args:
            cookies: Cookie 字符串
            proxy: 代理地址 (例如: http://127.0.0.1:7890)
            timeout: 请求超时时间（秒）
        """
        self.session = requests.Session()
        self.timeout = timeout or config.TIMEOUT
        self.cookies = cookies
        self.proxy = proxy
        self.retry_times = config.RETRY_TIMES
        self.request_delay = config.REQUEST_DELAY
        
        # 设置默认 headers
        self.session.headers.update(self.DEFAULT_HEADERS)
        
        # 设置 User-Agent
        self._set_random_ua()
        
        # 设置 Cookie
        if cookies:
            self.set_cookies(cookies)
        
        # 设置代理
        if proxy:
            self.set_proxy(proxy)
        
        # 请求统计
        self.request_count = 0
        self.success_count = 0
        self.fail_count = 0
        
        logger.info("RequestHandler 初始化完成")
    
    def _set_random_ua(self):
        """设置随机 User-Agent"""
        ua = random.choice(config.USER_AGENTS)
        self.session.headers['User-Agent'] = ua
        logger.debug(f"设置 User-Agent: {ua[:50]}...")
    
    def set_cookies(self, cookies: str):
        """
        设置 Cookie
        
        Args:
            cookies: Cookie 字符串 (格式: "key1=value1; key2=value2")
        """
        self.cookies = cookies
        self.session.headers['Cookie'] = cookies
        logger.debug("Cookie 已设置")
    
    def set_proxy(self, proxy: str):
        """
        设置代理
        
        Args:
            proxy: 代理地址
        """
        self.proxy = proxy
        self.session.proxies = {
            'http': proxy,
            'https': proxy
        }
        logger.debug(f"代理已设置: {proxy}")
    
    def clear_proxy(self):
        """清除代理"""
        self.proxy = None
        self.session.proxies = {}
        logger.debug("代理已清除")
    
    def _add_referer(self, url: str, sku: str = None):
        """根据 URL 添加合适的 Referer"""
        if 'item.jd.com' in url:
            self.session.headers['Referer'] = 'https://www.jd.com/'
        elif 'p.3.cn' in url or 'c0.3.cn' in url:
            if sku:
                self.session.headers['Referer'] = f'https://item.jd.com/{sku}.html'
            else:
                self.session.headers['Referer'] = 'https://item.jd.com/'
        elif 'search.jd.com' in url:
            self.session.headers['Referer'] = 'https://www.jd.com/'
        else:
            self.session.headers['Referer'] = 'https://www.jd.com/'
    
    def _random_delay(self):
        """添加随机延迟，避免请求过于规律"""
        jitter = config.RETRY_BACKOFF.get('jitter', 0.3)
        delay = self.request_delay + random.uniform(-jitter, jitter)
        if delay > 0:
            time.sleep(delay)
    
    def get(self, url: str, params: Dict = None, sku: str = None, 
            retry: bool = True, delay: bool = True, **kwargs) -> Tuple[bool, Any]:
        """
        发送 GET 请求
        
        Args:
            url: 请求 URL
            params: 查询参数
            sku: 商品 SKU（用于设置 Referer）
            retry: 是否启用重试
            delay: 是否添加请求延迟
            **kwargs: 其他 requests 参数
        
        Returns:
            Tuple[bool, Any]: (是否成功, 响应对象或错误信息)
        """
        if delay:
            self._random_delay()
        
        self._add_referer(url, sku)
        self._set_random_ua()  # 每次请求更换 UA
        
        max_retries = self.retry_times if retry else 1
        last_error = None
        
        for attempt in range(max_retries):
            try:
                self.request_count += 1
                
                response = self.session.get(
                    url, 
                    params=params, 
                    timeout=self.timeout,
                    **kwargs
                )
                
                # 检查响应状态
                if response.status_code == 200:
                    self.success_count += 1
                    logger.debug(f"请求成功: {url[:80]}...")
                    return True, response
                
                elif response.status_code == 403:
                    logger.warning(f"请求被拒绝(403)，可能触发反爬: {url[:80]}")
                    last_error = "403 Forbidden - 可能需要更换 Cookie 或代理"
                    
                elif response.status_code == 404:
                    logger.warning(f"页面不存在(404): {url[:80]}")
                    self.fail_count += 1
                    return False, "404 Not Found"
                
                elif response.status_code == 302:
                    # 可能被重定向到登录页或验证码页
                    location = response.headers.get('Location', '')
                    if 'passport' in location or 'login' in location:
                        logger.warning("需要登录，Cookie 可能已失效")
                        last_error = "需要登录"
                    elif 'captcha' in location:
                        logger.warning("触发验证码")
                        last_error = "触发验证码"
                    else:
                        last_error = f"302 重定向到: {location}"
                
                else:
                    last_error = f"HTTP {response.status_code}"
                    logger.warning(f"请求失败: {last_error}")
                
            except requests.Timeout:
                last_error = "请求超时"
                logger.warning(f"请求超时: {url[:80]}")
                
            except requests.ConnectionError as e:
                last_error = f"连接错误: {str(e)}"
                logger.warning(f"连接错误: {url[:80]}")
                
            except Exception as e:
                last_error = f"未知错误: {str(e)}"
                logger.error(f"请求异常: {str(e)}", exc_info=True)
            
            # 重试前等待
            if attempt < max_retries - 1:
                wait_time = config.RETRY_BACKOFF['base_delay'] * (config.RETRY_BACKOFF['exponent'] ** attempt)
                wait_time = min(wait_time, config.RETRY_BACKOFF['max_delay'])
                logger.debug(f"等待 {wait_time:.1f}s 后重试 ({attempt + 1}/{max_retries})")
                time.sleep(wait_time)
        
        self.fail_count += 1
        return False, last_error
    
    def get_json(self, url: str, params: Dict = None, sku: str = None, 
                 callback: str = None, **kwargs) -> Tuple[bool, Any]:
        """
        发送 GET 请求并解析 JSON 响应
        
        Args:
            url: 请求 URL
            params: 查询参数
            sku: 商品 SKU
            callback: JSONP 回调函数名（用于处理 JSONP 响应）
            **kwargs: 其他参数
        
        Returns:
            Tuple[bool, Any]: (是否成功, JSON 数据或错误信息)
        """
        success, response = self.get(url, params=params, sku=sku, **kwargs)
        
        if not success:
            return False, response
        
        try:
            text = response.text
            
            # 处理 JSONP 格式
            if callback and text.startswith(callback):
                # 提取 JSONP 中的 JSON 部分: callback({...})
                start = text.find('(') + 1
                end = text.rfind(')')
                text = text[start:end]
            
            import json
            data = json.loads(text)
            return True, data
            
        except Exception as e:
            logger.error(f"JSON 解析失败: {str(e)}")
            return False, f"JSON 解析失败: {str(e)}"
    
    def get_item_page(self, sku: str) -> Tuple[bool, Any]:
        """
        获取商品详情页面
        
        Args:
            sku: 商品 SKU
        
        Returns:
            Tuple[bool, Any]: (是否成功, HTML 内容或错误信息)
        """
        url = f"https://item.jd.com/{sku}.html"
        success, response = self.get(url, sku=sku)
        
        if success:
            return True, response.text
        return False, response
    
    def get_price(self, sku: str, area: str = "1_72_4137_0") -> Tuple[bool, Any]:
        """
        获取商品价格
        
        Args:
            sku: 商品 SKU
            area: 区域代码（影响配送和价格）
        
        Returns:
            Tuple[bool, Any]: (是否成功, 价格数据或错误信息)
        """
        url = "https://p.3.cn/prices/mgets"
        params = {
            'skuIds': f'J_{sku}',
            'area': area,
            'type': '1'
        }
        
        success, data = self.get_json(url, params=params, sku=sku)
        
        if success and isinstance(data, list) and len(data) > 0:
            return True, data[0]
        return False, data if not success else "价格数据为空"
    
    def get_stock(self, sku: str, area: str = "1_72_4137_0") -> Tuple[bool, Any]:
        """
        获取商品库存状态
        
        Args:
            sku: 商品 SKU
            area: 区域代码
        
        Returns:
            Tuple[bool, Any]: (是否成功, 库存数据或错误信息)
        """
        url = "https://c0.3.cn/stock"
        params = {
            'skuId': sku,
            'area': area,
            'venderId': '',
            'cat': '',
            'buyNum': '1',
            'choseSuitSkuIds': '',
            'extraParam': '{"originid":"1"}',
            'ch': '1',
            'callback': 'jQuery' + str(random.randint(1000000, 9999999))
        }
        
        callback = params['callback']
        success, data = self.get_json(url, params=params, sku=sku, callback=callback)
        
        return success, data
    
    def get_stats(self) -> Dict:
        """获取请求统计信息"""
        return {
            'total_requests': self.request_count,
            'success': self.success_count,
            'failed': self.fail_count,
            'success_rate': f"{(self.success_count / self.request_count * 100):.1f}%" if self.request_count > 0 else "0%"
        }
    
    def close(self):
        """关闭会话"""
        self.session.close()
        logger.info(f"RequestHandler 已关闭，统计: {self.get_stats()}")


# 创建默认请求处理器实例
_default_handler = None

def get_request_handler(cookies: str = None, proxy: str = None) -> RequestHandler:
    """
    获取请求处理器实例
    
    Args:
        cookies: Cookie 字符串
        proxy: 代理地址
    
    Returns:
        RequestHandler: 请求处理器实例
    """
    global _default_handler
    
    if cookies or proxy:
        # 如果指定了特定的 cookies 或 proxy，创建新实例
        return RequestHandler(cookies=cookies, proxy=proxy)
    
    if _default_handler is None:
        _default_handler = RequestHandler()
    
    return _default_handler


if __name__ == '__main__':
    # 测试代码
    print("测试 RequestHandler...")
    
    handler = RequestHandler()
    
    # 测试获取商品页面（不需要 Cookie 也可以访问）
    test_sku = "100012043978"  # 示例 SKU
    print(f"\n测试获取商品页面: {test_sku}")
    
    success, result = handler.get_item_page(test_sku)
    if success:
        print(f"页面获取成功，内容长度: {len(result)} 字符")
    else:
        print(f"页面获取失败: {result}")
    
    # 测试获取价格
    print(f"\n测试获取价格: {test_sku}")
    success, result = handler.get_price(test_sku)
    if success:
        print(f"价格数据: {result}")
    else:
        print(f"价格获取失败: {result}")
    
    print(f"\n请求统计: {handler.get_stats()}")
    handler.close()
