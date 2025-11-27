#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东商品 API 爬虫
通过京东移动端 API 获取商品数据，比网页爬取更稳定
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

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import config
from jd_crawler.utils.logger import get_logger

logger = get_logger('api_spider')


class JDApiSpider:
    """
    京东 API 爬虫
    通过京东公开 API 获取商品信息，更稳定可靠
    """
    
    # API 端点
    API_ENDPOINTS = {
        # 商品基本信息 (无需登录)
        'product_base': 'https://item.m.jd.com/product/recommend/{sku}.json',
        # 商品价格
        'price': 'https://p.3.cn/prices/mgets',
        # 商品促销价格
        'promo_price': 'https://cd.jd.com/prices/mgets',
        # 商品库存
        'stock': 'https://c0.3.cn/stocks',
        # 商品评价数量
        'comment_count': 'https://club.jd.com/comment/productCommentSummaries.action',
    }
    
    DEFAULT_HEADERS = {
        'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 Mobile/15E148 Safari/604.1',
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Accept-Encoding': 'gzip, deflate',
        'Connection': 'keep-alive',
    }
    
    def __init__(self, cookies: str = None, proxy: str = None):
        """
        初始化 API 爬虫
        
        Args:
            cookies: Cookie 字符串（部分 API 需要）
            proxy: 代理地址
        """
        self.session = requests.Session()
        self.session.headers.update(self.DEFAULT_HEADERS)
        
        if cookies:
            self.session.headers['Cookie'] = cookies
        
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
        
        logger.info("JDApiSpider 初始化完成")
    
    def _request(self, url: str, params: Dict = None, 
                 method: str = 'GET') -> Tuple[bool, Any]:
        """发送请求"""
        try:
            time.sleep(random.uniform(0.5, self.delay))
            
            if method == 'GET':
                response = self.session.get(url, params=params, timeout=self.timeout)
            else:
                response = self.session.post(url, data=params, timeout=self.timeout)
            
            if response.status_code == 200:
                return True, response
            else:
                return False, f"HTTP {response.status_code}"
                
        except requests.Timeout:
            return False, "请求超时"
        except requests.ConnectionError:
            return False, "连接错误"
        except Exception as e:
            return False, str(e)
    
    def _parse_jsonp(self, text: str, callback: str = None) -> Dict:
        """解析 JSONP 响应"""
        if callback and text.startswith(callback):
            start = text.find('(') + 1
            end = text.rfind(')')
            text = text[start:end]
        return json.loads(text)
    
    def get_product_info(self, sku: str) -> Dict[str, Any]:
        """
        获取商品完整信息
        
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
            'source': 'api'
        }
        
        try:
            # 1. 获取商品基本信息
            base_info = self._get_base_info(sku)
            if base_info:
                result.update(base_info)
            
            # 2. 获取价格信息
            price_info = self._get_price(sku)
            if price_info:
                result.update(price_info)
            
            # 3. 获取库存信息
            stock_info = self._get_stock(sku)
            if stock_info:
                result.update(stock_info)
            
            # 4. 获取评价数量
            comment_info = self._get_comment_count(sku)
            if comment_info:
                result.update(comment_info)
            
            # 检查是否获取到关键信息
            if result.get('name') or result.get('price'):
                result['success'] = True
                self.stats['success'] += 1
            else:
                result['error'] = '未能获取商品信息'
                self.stats['failed'] += 1
            
        except Exception as e:
            result['error'] = str(e)
            self.stats['failed'] += 1
            logger.error(f"获取商品 {sku} 信息失败: {str(e)}")
        
        return result
    
    def _get_base_info(self, sku: str) -> Optional[Dict]:
        """获取商品基本信息"""
        try:
            # 使用移动端商品接口
            url = f'https://item.m.jd.com/product/{sku}.json'
            
            success, response = self._request(url)
            
            if not success:
                logger.debug(f"商品基本信息获取失败: {response}")
                return None
            
            data = response.json()
            
            if 'wareInfo' in data:
                ware = data['wareInfo']
                return {
                    'name': ware.get('wname', ''),
                    'brand': ware.get('brand', ''),
                    'category': [ware.get('rootCatName', ''), 
                                ware.get('catName', '')],
                    'main_image': ware.get('imageurl', ''),
                    'images': ware.get('images', []),
                    'vendor_id': ware.get('venderID', ''),
                    'shop_name': ware.get('shopName', ''),
                }
            
        except Exception as e:
            logger.debug(f"解析商品基本信息失败: {str(e)}")
        
        return None
    
    def _get_price(self, sku: str, area: str = "1_72_4137_0") -> Optional[Dict]:
        """获取商品价格"""
        try:
            url = self.API_ENDPOINTS['price']
            params = {
                'skuIds': f'J_{sku}',
                'area': area,
                'type': '1'
            }
            
            success, response = self._request(url, params)
            
            if not success:
                return None
            
            data = response.json()
            
            if isinstance(data, list) and len(data) > 0:
                price_data = data[0]
                return {
                    'price': float(price_data.get('p', 0)) if price_data.get('p') else None,
                    'original_price': float(price_data.get('m', 0)) if price_data.get('m') else None,
                }
                
        except Exception as e:
            logger.debug(f"获取价格失败: {str(e)}")
        
        return None
    
    def _get_stock(self, sku: str, area: str = "1_72_4137_0") -> Optional[Dict]:
        """获取库存状态"""
        try:
            url = self.API_ENDPOINTS['stock']
            callback = f'jQuery{random.randint(1000000, 9999999)}'
            params = {
                'type': 'getstocks',
                'skuIds': sku,
                'area': area,
                'callback': callback
            }
            
            success, response = self._request(url, params)
            
            if not success:
                return None
            
            data = self._parse_jsonp(response.text, callback)
            
            if sku in data:
                stock_data = data[sku]
                stock_state = stock_data.get('StockState')
                return {
                    'stock_state': stock_state,
                    'stock_state_name': stock_data.get('StockStateName', ''),
                    'in_stock': stock_state in [33, 40, 36]  # 有货/可配货/预订
                }
                
        except Exception as e:
            logger.debug(f"获取库存失败: {str(e)}")
        
        return None
    
    def _get_comment_count(self, sku: str) -> Optional[Dict]:
        """获取评价数量"""
        try:
            url = self.API_ENDPOINTS['comment_count']
            params = {
                'referenceIds': sku
            }
            
            success, response = self._request(url, params)
            
            if not success:
                return None
            
            data = response.json()
            
            if 'CommentsCount' in data and len(data['CommentsCount']) > 0:
                comment_data = data['CommentsCount'][0]
                return {
                    'comment_count': comment_data.get('CommentCount', 0),
                    'good_count': comment_data.get('GoodCount', 0),
                    'good_rate': comment_data.get('GoodRate', 0),
                }
                
        except Exception as e:
            logger.debug(f"获取评价数量失败: {str(e)}")
        
        return None
    
    def crawl_batch(self, sku_list: List[str], callback=None) -> List[Dict]:
        """批量爬取"""
        results = []
        
        logger.info(f"开始批量爬取，共 {len(sku_list)} 个商品")
        
        for i, sku in enumerate(sku_list, 1):
            result = self.get_product_info(sku)
            results.append(result)
            
            if callback:
                try:
                    callback(result)
                except Exception as e:
                    logger.error(f"回调执行失败: {str(e)}")
            
            if i % 10 == 0:
                logger.info(f"进度: {i}/{len(sku_list)}")
        
        success_count = sum(1 for r in results if r.get('success'))
        logger.info(f"批量爬取完成: 成功={success_count}, 失败={len(results)-success_count}")
        
        return results
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return self.stats.copy()
    
    def close(self):
        """关闭会话"""
        self.session.close()


def crawl_product_api(sku: str, cookies: str = None) -> Dict:
    """便捷函数：通过 API 爬取单个商品"""
    spider = JDApiSpider(cookies=cookies)
    try:
        return spider.get_product_info(sku)
    finally:
        spider.close()


if __name__ == '__main__':
    # 测试代码
    print("=" * 60)
    print("测试 JDApiSpider")
    print("=" * 60)
    
    spider = JDApiSpider()
    
    test_skus = ['100012043978', '100026751842']
    
    for sku in test_skus:
        print(f"\n正在获取商品: {sku}")
        result = spider.get_product_info(sku)
        
        print(f"  成功: {result.get('success')}")
        print(f"  名称: {result.get('name', '未获取')[:40] if result.get('name') else '未获取'}")
        print(f"  价格: {result.get('price')}")
        print(f"  原价: {result.get('original_price')}")
        print(f"  库存: {result.get('stock_state_name')}")
        print(f"  评价数: {result.get('comment_count')}")
        print(f"  好评率: {result.get('good_rate')}")
        
        if result.get('error'):
            print(f"  错误: {result.get('error')}")
    
    print(f"\n统计: {spider.get_stats()}")
    spider.close()
