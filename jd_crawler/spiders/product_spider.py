#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东商品爬虫
核心爬取逻辑，负责获取和解析商品数据
"""

import os
import sys
import time
import json
from typing import Dict, Optional, Any, List
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import config
from jd_crawler.utils.logger import get_logger
from jd_crawler.utils.request_handler import RequestHandler, get_request_handler
from jd_crawler.utils.parser import JDParser, get_parser

logger = get_logger('product_spider')


class ProductSpider:
    """京东商品爬虫"""
    
    def __init__(self, cookies: str = None, proxy: str = None):
        """
        初始化商品爬虫
        
        Args:
            cookies: Cookie 字符串
            proxy: 代理地址
        """
        self.request_handler = RequestHandler(cookies=cookies, proxy=proxy)
        self.parser = get_parser()
        
        # 爬取统计
        self.stats = {
            'total': 0,
            'success': 0,
            'failed': 0,
            'start_time': None,
            'end_time': None
        }
        
        logger.info("ProductSpider 初始化完成")
    
    def set_cookies(self, cookies: str):
        """设置 Cookie"""
        self.request_handler.set_cookies(cookies)
    
    def set_proxy(self, proxy: str):
        """设置代理"""
        self.request_handler.set_proxy(proxy)
    
    def crawl_product(self, sku: str, fetch_price: bool = True, 
                      fetch_stock: bool = True) -> Dict[str, Any]:
        """
        爬取单个商品的完整信息
        
        Args:
            sku: 商品 SKU
            fetch_price: 是否获取价格
            fetch_stock: 是否获取库存
        
        Returns:
            Dict: 商品数据
        """
        self.stats['total'] += 1
        
        result = {
            'sku': sku,
            'url': f'https://item.jd.com/{sku}.html',
            'crawled_at': datetime.now().isoformat(),
            'success': False,
            'error': None
        }
        
        try:
            logger.info(f"开始爬取商品: {sku}")
            
            # 1. 获取商品详情页
            page_success, page_content = self.request_handler.get_item_page(sku)
            
            if not page_success:
                result['error'] = f"获取页面失败: {page_content}"
                logger.warning(f"商品 {sku} 获取页面失败: {page_content}")
                self.stats['failed'] += 1
                return result
            
            # 检查页面内容
            if '该商品已下柜' in page_content or '抱歉，您查看的商品不存在' in page_content:
                result['error'] = "商品已下架或不存在"
                result['status'] = 'removed'
                logger.warning(f"商品 {sku} 已下架或不存在")
                self.stats['failed'] += 1
                return result
            
            # 2. 解析页面数据
            page_data = self.parser.parse_product_page(page_content, sku)
            result.update(page_data)
            
            if not page_data.get('parse_success'):
                result['error'] = page_data.get('parse_error', '页面解析失败')
                logger.warning(f"商品 {sku} 解析失败")
                self.stats['failed'] += 1
                return result
            
            # 3. 获取价格
            if fetch_price:
                price_data = self._fetch_price(sku)
                if price_data:
                    result.update(price_data)
            
            # 4. 获取库存
            if fetch_stock:
                stock_data = self._fetch_stock(sku)
                if stock_data:
                    result.update(stock_data)
            
            # 5. 标记成功
            result['success'] = True
            result['status'] = 'active'
            self.stats['success'] += 1
            
            logger.info(f"商品 {sku} 爬取成功: {result.get('name', '未知')[:30]}")
            
        except Exception as e:
            result['error'] = str(e)
            logger.error(f"爬取商品 {sku} 异常: {str(e)}", exc_info=True)
            self.stats['failed'] += 1
        
        return result
    
    def _fetch_price(self, sku: str) -> Optional[Dict]:
        """获取商品价格"""
        try:
            success, data = self.request_handler.get_price(sku)
            
            if success:
                price_info = self.parser.parse_price_data(data)
                logger.debug(f"商品 {sku} 价格: {price_info.get('price')}")
                return price_info
            else:
                logger.warning(f"商品 {sku} 获取价格失败: {data}")
                
        except KeyboardInterrupt:
            raise
        except Exception as e:
            logger.error(f"获取价格异常: {str(e)}")
        
        return None
    
    def _fetch_stock(self, sku: str, area: str = "1_72_4137_0") -> Optional[Dict]:
        """获取商品库存"""
        try:
            success, data = self.request_handler.get_stock(sku, area)
            
            if success:
                stock_info = self.parser.parse_stock_data(data)
                logger.debug(f"商品 {sku} 库存状态: {stock_info.get('stock_state_name')}")
                return stock_info
            else:
                logger.warning(f"商品 {sku} 获取库存失败: {data}")
                
        except Exception as e:
            logger.error(f"获取库存异常: {str(e)}")
        
        return None
    
    def crawl_batch(self, sku_list: List[str], callback=None) -> List[Dict]:
        """
        批量爬取商品
        
        Args:
            sku_list: SKU 列表
            callback: 每个商品爬取完成后的回调函数 (product_data) -> None
        
        Returns:
            List[Dict]: 商品数据列表
        """
        self.stats['start_time'] = datetime.now().isoformat()
        results = []
        
        logger.info(f"开始批量爬取，共 {len(sku_list)} 个商品")
        
        for i, sku in enumerate(sku_list, 1):
            try:
                # 爬取商品
                product_data = self.crawl_product(sku)
                results.append(product_data)
                
                # 回调
                if callback:
                    try:
                        callback(product_data)
                    except Exception as e:
                        logger.error(f"回调执行失败: {str(e)}")
                
                # 显示进度
                if i % 10 == 0 or i == len(sku_list):
                    logger.info(f"进度: {i}/{len(sku_list)} ({i/len(sku_list)*100:.1f}%)")
                
            except Exception as e:
                logger.error(f"批量爬取中 SKU {sku} 失败: {str(e)}")
                results.append({
                    'sku': sku,
                    'success': False,
                    'error': str(e)
                })
        
        self.stats['end_time'] = datetime.now().isoformat()
        
        # 输出统计
        logger.info(f"批量爬取完成: 总数={self.stats['total']}, "
                   f"成功={self.stats['success']}, 失败={self.stats['failed']}")
        
        return results
    
    def get_stats(self) -> Dict:
        """获取爬取统计"""
        stats = self.stats.copy()
        stats['request_stats'] = self.request_handler.get_stats()
        return stats
    
    def close(self):
        """关闭爬虫"""
        self.request_handler.close()
        logger.info("ProductSpider 已关闭")


def crawl_single_product(sku: str, cookies: str = None, proxy: str = None) -> Dict:
    """
    便捷函数：爬取单个商品
    
    Args:
        sku: 商品 SKU
        cookies: Cookie 字符串（可选）
        proxy: 代理地址（可选）
    
    Returns:
        Dict: 商品数据
    """
    spider = ProductSpider(cookies=cookies, proxy=proxy)
    try:
        return spider.crawl_product(sku)
    finally:
        spider.close()


def crawl_products(sku_list: List[str], cookies: str = None, 
                   proxy: str = None, callback=None) -> List[Dict]:
    """
    便捷函数：批量爬取商品
    
    Args:
        sku_list: SKU 列表
        cookies: Cookie 字符串（可选）
        proxy: 代理地址（可选）
        callback: 回调函数
    
    Returns:
        List[Dict]: 商品数据列表
    """
    spider = ProductSpider(cookies=cookies, proxy=proxy)
    try:
        return spider.crawl_batch(sku_list, callback=callback)
    finally:
        spider.close()


if __name__ == '__main__':
    # 测试代码
    print("=" * 60)
    print("京东商品爬虫测试")
    print("=" * 60)
    
    # 测试 SKU 列表（这些是真实的京东商品）
    test_skus = [
        "100012043978",  # iPhone
        "100026751842",  # 电脑
    ]
    
    spider = ProductSpider()
    
    print("\n测试单个商品爬取:")
    print("-" * 40)
    
    for sku in test_skus[:1]:  # 只测试第一个
        result = spider.crawl_product(sku)
        print(f"\nSKU: {sku}")
        print(f"成功: {result.get('success')}")
        print(f"名称: {result.get('name', '未知')[:50]}")
        print(f"价格: {result.get('price')}")
        print(f"库存: {result.get('stock_state_name')}")
        if result.get('error'):
            print(f"错误: {result.get('error')}")
    
    print("\n" + "-" * 40)
    print(f"统计: {spider.get_stats()}")
    
    spider.close()
