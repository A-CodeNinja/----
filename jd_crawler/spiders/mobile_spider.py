#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东移动端 API 爬虫
专门使用 api.m.jd.com 接口，解决 p.3.cn 等域名无法访问的问题
"""

import os
import sys
import time
import random
import json
import re
import requests
from typing import Dict, Optional, Any, List, Tuple
from datetime import datetime
from urllib.parse import urlencode

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import config
from jd_crawler.utils.logger import get_logger

logger = get_logger('mobile_spider')


class MobileSpider:
    """
    京东移动端爬虫
    使用 api.m.jd.com 和 item.m.jd.com，适用于无法访问 p.3.cn 的网络环境
    """
    
    # PC 端请求头
    PC_HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'sec-ch-ua': '"Chromium";v="142", "Microsoft Edge";v="142", "Not_A Brand";v="99"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
    }
    
    # 移动端请求头
    MOBILE_HEADERS = {
        'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1',
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
    }
    
    def __init__(self, cookies: str = None, proxy: str = None):
        """
        初始化移动端爬虫
        
        Args:
            cookies: Cookie 字符串
            proxy: 代理地址
        """
        self.session = requests.Session()
        self.cookies = cookies
        
        if proxy:
            self.session.proxies = {'http': proxy, 'https': proxy}
        
        self.timeout = config.TIMEOUT
        self.delay = config.REQUEST_DELAY
        
        # 统计
        self.stats = {
            'total': 0,
            'success': 0,
            'failed': 0
        }
        
        logger.info("MobileSpider 初始化完成")
    
    def _request(self, url: str, headers: Dict = None, params: Dict = None, 
                 use_mobile: bool = True) -> Tuple[bool, Any]:
        """发送请求"""
        try:
            time.sleep(random.uniform(0.3, self.delay))
            
            # 选择请求头
            req_headers = self.MOBILE_HEADERS.copy() if use_mobile else self.PC_HEADERS.copy()
            if headers:
                req_headers.update(headers)
            
            # 添加 Cookie
            if self.cookies:
                req_headers['Cookie'] = self.cookies
            
            response = self.session.get(url, headers=req_headers, params=params, timeout=self.timeout)
            
            if response.status_code == 200:
                return True, response
            else:
                return False, f"HTTP {response.status_code}"
                
        except requests.Timeout:
            return False, "请求超时"
        except requests.ConnectionError as e:
            return False, f"连接错误: {str(e)[:100]}"
        except Exception as e:
            return False, str(e)
    
    def crawl_product(self, sku: str) -> Dict[str, Any]:
        """
        爬取商品信息
        
        Args:
            sku: 商品 SKU
        
        Returns:
            Dict: 商品数据
        """
        self.stats['total'] += 1
        
        result = {
            'sku': sku,
            'url': f'https://item.jd.com/{sku}.html',
            'crawled_at': datetime.now().isoformat(),
            'success': False,
            'source': 'mobile_api'
        }
        
        try:
            # 方法1: 尝试移动端商品 JSON 接口
            mobile_data = self._fetch_mobile_product(sku)
            if mobile_data:
                result.update(mobile_data)
                result['success'] = True
                self.stats['success'] += 1
                return result
            
            # 方法2: 解析 PC 商品页面
            pc_data = self._fetch_pc_product(sku)
            if pc_data:
                result.update(pc_data)
                result['success'] = True
                self.stats['success'] += 1
                return result
            
            # 方法3: 尝试移动端 HTML 页面
            m_html_data = self._fetch_mobile_html(sku)
            if m_html_data:
                result.update(m_html_data)
                result['success'] = True
                self.stats['success'] += 1
                return result
            
            result['error'] = '所有获取方式均失败'
            self.stats['failed'] += 1
            
        except Exception as e:
            result['error'] = str(e)
            self.stats['failed'] += 1
            logger.error(f"爬取商品 {sku} 失败: {str(e)}")
        
        return result
    
    def _fetch_mobile_product(self, sku: str) -> Optional[Dict]:
        """
        通过移动端 JSON 接口获取商品信息
        """
        try:
            url = f'https://item.m.jd.com/product/{sku}.json'
            
            success, response = self._request(url, use_mobile=True)
            
            if not success:
                logger.debug(f"移动端 JSON 接口失败: {response}")
                return None
            
            data = response.json()
            
            # 检查是否有数据
            if 'wareInfo' not in data:
                logger.debug(f"移动端 JSON 无 wareInfo")
                return None
            
            ware = data['wareInfo']
            
            result = {
                'name': ware.get('wname', ware.get('basicInfo', {}).get('name', '')),
                'brand': ware.get('brand', ''),
                'shop_name': ware.get('shopName', ''),
                'vendor_id': ware.get('venderID', ''),
                'main_image': ware.get('imageurl', ''),
            }
            
            # 价格信息
            if 'jdPrice' in data:
                jp = data['jdPrice']
                result['price'] = jp.get('p', '')
                result['original_price'] = jp.get('op', jp.get('m', ''))
            
            # 库存状态
            if 'stock' in data:
                stock = data['stock']
                result['stock_state'] = stock.get('stockState', 0)
                result['stock_desc'] = stock.get('stockStateDesc', '')
                result['in_stock'] = stock.get('stockState', 0) in [33, 40]  # 有货
            
            # 分类
            if 'category' in data:
                cats = data.get('category', [])
                result['category'] = [c.get('name', '') for c in cats if isinstance(c, dict)]
            
            # 详情图
            if 'images' in ware:
                result['images'] = ware.get('images', [])
            
            logger.info(f"商品 {sku} 移动端 JSON 获取成功: {result.get('name', '')[:30]}")
            return result
            
        except json.JSONDecodeError:
            logger.debug(f"移动端 JSON 解析失败")
        except Exception as e:
            logger.debug(f"移动端 JSON 获取异常: {str(e)}")
        
        return None
    
    def _fetch_pc_product(self, sku: str) -> Optional[Dict]:
        """
        通过 PC 商品页面解析
        """
        try:
            url = f'https://item.jd.com/{sku}.html'
            
            success, response = self._request(url, use_mobile=False)
            
            if not success:
                logger.debug(f"PC 页面获取失败: {response}")
                return None
            
            html = response.text
            result = {}
            
            # 解析标题
            # 页面中的 pageConfig 变量
            page_config_match = re.search(r'pageConfig\s*=\s*({.+?});', html, re.DOTALL)
            if page_config_match:
                try:
                    # 简单提取商品名
                    name_match = re.search(r'"name"\s*:\s*"([^"]+)"', page_config_match.group(1))
                    if name_match:
                        result['name'] = name_match.group(1)
                except:
                    pass
            
            # 从 title 标签获取商品名
            if 'name' not in result:
                title_match = re.search(r'<title>([^<]+)</title>', html)
                if title_match:
                    title = title_match.group(1)
                    # 清理标题
                    if '-' in title:
                        result['name'] = title.split('-')[0].strip()
                    elif '【' in title:
                        result['name'] = title.split('【')[0].strip()
                    else:
                        result['name'] = title.strip()
            
            # 从 SKU 配置获取商品信息
            sku_config_match = re.search(r'var\s+warestatus\s*=\s*(\d+)', html)
            if sku_config_match:
                result['ware_status'] = sku_config_match.group(1)
            
            # 提取品牌
            brand_match = re.search(r'"brand"\s*:\s*"([^"]+)"', html)
            if brand_match:
                result['brand'] = brand_match.group(1)
            
            # 提取店铺
            shop_match = re.search(r'"shopName"\s*:\s*"([^"]+)"', html)
            if shop_match:
                result['shop_name'] = shop_match.group(1)
            
            # 提取图片
            img_match = re.search(r'"imageList"\s*:\s*\[([^\]]+)\]', html)
            if img_match:
                imgs = re.findall(r'"([^"]+\.jpg)"', img_match.group(1))
                result['images'] = [f'https://img14.360buyimg.com/n1/{img}' for img in imgs[:5]]
            
            # 主图
            main_img_match = re.search(r'id="spec-img"[^>]*data-origin="([^"]+)"', html)
            if main_img_match:
                result['main_image'] = main_img_match.group(1)
            
            if result.get('name'):
                logger.info(f"商品 {sku} PC 页面解析成功: {result['name'][:30]}")
                return result
            
        except Exception as e:
            logger.debug(f"PC 页面解析异常: {str(e)}")
        
        return None
    
    def _fetch_mobile_html(self, sku: str) -> Optional[Dict]:
        """
        通过移动端 HTML 页面解析
        """
        try:
            url = f'https://item.m.jd.com/product/{sku}.html'
            
            success, response = self._request(url, use_mobile=True)
            
            if not success:
                logger.debug(f"移动端 HTML 获取失败: {response}")
                return None
            
            html = response.text
            result = {}
            
            # 尝试从 window.__INITIAL_STATE__ 提取数据
            state_match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.+?});', html, re.DOTALL)
            if state_match:
                try:
                    state = json.loads(state_match.group(1))
                    if 'productDetail' in state:
                        detail = state['productDetail']
                        result['name'] = detail.get('name', '')
                        result['price'] = detail.get('price', '')
                except:
                    pass
            
            # 从 title 提取
            if 'name' not in result:
                title_match = re.search(r'<title>([^<]+)</title>', html)
                if title_match:
                    result['name'] = title_match.group(1).replace(' - 京东', '').strip()
            
            if result.get('name'):
                logger.info(f"商品 {sku} 移动端 HTML 解析成功")
                return result
            
        except Exception as e:
            logger.debug(f"移动端 HTML 解析异常: {str(e)}")
        
        return None
    
    def crawl_batch(self, sku_list: List[str], max_count: int = None) -> List[Dict]:
        """
        批量爬取商品
        
        Args:
            sku_list: SKU 列表
            max_count: 最大爬取数量
        
        Returns:
            List[Dict]: 商品数据列表
        """
        results = []
        
        if max_count:
            sku_list = sku_list[:max_count]
        
        total = len(sku_list)
        logger.info(f"开始批量爬取 {total} 个商品")
        
        for i, sku in enumerate(sku_list, 1):
            logger.info(f"进度: {i}/{total} - SKU: {sku}")
            
            result = self.crawl_product(sku)
            results.append(result)
            
            if result['success']:
                logger.info(f"✅ {sku}: {result.get('name', '无名称')[:40]}")
            else:
                logger.warning(f"❌ {sku}: {result.get('error', '未知错误')}")
        
        logger.info(f"批量爬取完成: 成功 {self.stats['success']}/{total}")
        return results
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return self.stats.copy()


def test_mobile_spider():
    """测试移动端爬虫"""
    print("\n" + "=" * 60)
    print("移动端爬虫测试")
    print("=" * 60)
    
    # 加载 Cookie
    cookie = None
    cookie_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'data', 'cookies.json')
    
    try:
        with open(cookie_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if data.get('cookies') and len(data['cookies']) > 0:
                cookie = data['cookies'][0].get('cookie', '')
                print(f"已加载 Cookie: {cookie[:50]}...")
    except Exception as e:
        print(f"Cookie 加载失败: {e}")
    
    # 创建爬虫
    spider = MobileSpider(cookies=cookie)
    
    # 测试商品列表
    test_skus = [
        '100012043978',  # 一个普通商品
        '10094065636894',  # 另一个商品
    ]
    
    for sku in test_skus:
        print(f"\n测试商品 SKU: {sku}")
        print("-" * 40)
        
        result = spider.crawl_product(sku)
        
        print(f"成功: {result['success']}")
        print(f"名称: {result.get('name', '未获取')[:50]}")
        print(f"价格: {result.get('price', '未获取')}")
        print(f"品牌: {result.get('brand', '未获取')}")
        print(f"店铺: {result.get('shop_name', '未获取')}")
        
        if result.get('error'):
            print(f"错误: {result['error']}")
    
    print(f"\n统计: {spider.get_stats()}")


if __name__ == '__main__':
    test_mobile_spider()
