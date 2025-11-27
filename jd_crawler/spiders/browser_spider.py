#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东商品爬虫 - 使用 Playwright 浏览器自动化
可以绕过京东的反爬机制，获取真实商品数据
"""

import os
import sys
import json
import time
import re
from datetime import datetime
from typing import Dict, List, Optional, Any
from playwright.sync_api import sync_playwright, Page, Browser

# 添加项目根目录
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jd_crawler.utils.logger import get_logger

logger = get_logger('browser_spider')


class BrowserSpider:
    """
    基于浏览器的京东爬虫
    使用 Playwright 控制真实浏览器，绕过反爬检测
    """
    
    def __init__(self, headless: bool = True, cookies_file: str = None):
        """
        初始化浏览器爬虫
        
        Args:
            headless: 是否无头模式（不显示浏览器窗口）
            cookies_file: Cookie 文件路径（可选，用于预加载登录状态）
        """
        self.headless = headless
        self.cookies_file = cookies_file
        self.playwright = None
        self.browser: Browser = None
        self.page: Page = None
        
        # 统计
        self.stats = {
            'total': 0,
            'success': 0,
            'failed': 0
        }
    
    def start(self):
        """启动浏览器"""
        logger.info("启动浏览器...")
        self.playwright = sync_playwright().start()
        
        # 启动 Chromium 浏览器
        self.browser = self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                '--disable-blink-features=AutomationControlled',  # 隐藏自动化标记
                '--no-sandbox',
                '--disable-dev-shm-usage',
            ]
        )
        
        # 创建浏览器上下文
        context = self.browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0',
            locale='zh-CN',
        )
        
        # 加载 Cookie（如果有）
        if self.cookies_file and os.path.exists(self.cookies_file):
            self._load_cookies(context)
        
        self.page = context.new_page()
        
        # 设置默认超时
        self.page.set_default_timeout(30000)
        
        logger.info("浏览器启动成功")
    
    def _load_cookies(self, context):
        """加载 Cookie"""
        try:
            with open(self.cookies_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if 'cookies' in data and data['cookies']:
                cookie_str = data['cookies'][0].get('cookie', '')
                if cookie_str:
                    # 解析 Cookie 字符串
                    cookies = []
                    for item in cookie_str.split('; '):
                        if '=' in item:
                            name, value = item.split('=', 1)
                            cookies.append({
                                'name': name,
                                'value': value,
                                'domain': '.jd.com',
                                'path': '/'
                            })
                    
                    context.add_cookies(cookies)
                    logger.info(f"已加载 {len(cookies)} 个 Cookie")
        except Exception as e:
            logger.error(f"加载 Cookie 失败: {e}")
    
    def stop(self):
        """关闭浏览器"""
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()
        logger.info("浏览器已关闭")
    
    def crawl_product(self, sku: str) -> Dict[str, Any]:
        """
        爬取单个商品
        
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
            'source': 'browser'
        }
        
        try:
            url = f'https://item.jd.com/{sku}.html'
            logger.info(f"访问商品页: {url}")
            
            # 访问商品页面
            self.page.goto(url, wait_until='domcontentloaded')
            
            # 等待关键元素加载
            try:
                self.page.wait_for_selector('.sku-name, .itemInfo-wrap, .product-intro', timeout=10000)
            except:
                logger.warning(f"商品 {sku}: 等待主元素超时，尝试继续解析")
            
            # 给 JS 一点时间加载数据
            time.sleep(2)
            
            # 获取页面数据
            product_data = self._extract_product_data()
            
            if product_data:
                result.update(product_data)
                result['success'] = True
                self.stats['success'] += 1
                logger.info(f"✅ 商品 {sku} 爬取成功: {result.get('name', '无名称')[:40]}")
            else:
                result['error'] = '无法提取商品数据'
                self.stats['failed'] += 1
                logger.warning(f"❌ 商品 {sku} 爬取失败")
            
        except Exception as e:
            result['error'] = str(e)
            self.stats['failed'] += 1
            logger.error(f"商品 {sku} 爬取异常: {e}")
        
        return result
    
    def _extract_product_data(self) -> Optional[Dict]:
        """从页面提取商品数据"""
        try:
            data = {}
            
            # 方法1: 尝试从 JavaScript 变量提取
            try:
                page_config = self.page.evaluate('''() => {
                    if (typeof pageConfig !== 'undefined') return pageConfig;
                    return null;
                }''')
                if page_config:
                    data['name'] = page_config.get('name', '')
                    data['sku'] = page_config.get('skuId', '')
            except:
                pass
            
            # 方法2: 从 DOM 元素提取
            # 商品名称
            if 'name' not in data or not data['name']:
                name_selectors = ['.sku-name', '.itemInfo-wrap .sku-name', '.product-intro .sku-name', '.item-name']
                for sel in name_selectors:
                    try:
                        el = self.page.query_selector(sel)
                        if el:
                            data['name'] = el.inner_text().strip()
                            break
                    except:
                        continue
            
            # 价格
            price_selectors = ['.price .p-price span', '.summary-price-wrap .price', '.p-price', '.J-p-']
            for sel in price_selectors:
                try:
                    el = self.page.query_selector(sel)
                    if el:
                        price_text = el.inner_text().strip()
                        # 提取数字
                        price_match = re.search(r'[\d.]+', price_text)
                        if price_match:
                            data['price'] = price_match.group()
                            break
                except:
                    continue
            
            # 店铺名
            shop_selectors = ['.J-hove-wrap .name a', '.shopName', '.seller-name', '.shop-name']
            for sel in shop_selectors:
                try:
                    el = self.page.query_selector(sel)
                    if el:
                        data['shop_name'] = el.inner_text().strip()
                        break
                except:
                    continue
            
            # 品牌
            try:
                brand_el = self.page.query_selector('#parameter-brand li')
                if brand_el:
                    data['brand'] = brand_el.get_attribute('title') or brand_el.inner_text().strip()
            except:
                pass
            
            # 商品图片
            try:
                img_el = self.page.query_selector('#spec-img')
                if img_el:
                    data['main_image'] = img_el.get_attribute('data-origin') or img_el.get_attribute('src')
            except:
                pass
            
            # 库存状态
            try:
                stock_el = self.page.query_selector('#store-prompt, .stock-wrap')
                if stock_el:
                    data['stock_info'] = stock_el.inner_text().strip()
                    data['in_stock'] = '有货' in data['stock_info'] or '现货' in data['stock_info']
            except:
                pass
            
            # 检查是否获取到有效数据
            if data.get('name') or data.get('price'):
                return data
            
            # 方法3: 尝试截图用于调试
            screenshot_path = os.path.join(os.path.dirname(__file__), '..', 'logs', 'debug_screenshot.png')
            self.page.screenshot(path=screenshot_path)
            logger.debug(f"已保存调试截图: {screenshot_path}")
            
            return None
            
        except Exception as e:
            logger.error(f"提取数据失败: {e}")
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
        if max_count:
            sku_list = sku_list[:max_count]
        
        results = []
        total = len(sku_list)
        
        logger.info(f"开始批量爬取 {total} 个商品")
        
        for i, sku in enumerate(sku_list, 1):
            logger.info(f"进度: {i}/{total}")
            result = self.crawl_product(sku)
            results.append(result)
            
            # 随机延迟，避免被封
            if i < total:
                delay = 2 + (i % 3)  # 2-4 秒随机延迟
                time.sleep(delay)
        
        logger.info(f"批量爬取完成: 成功 {self.stats['success']}/{total}")
        return results
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return self.stats.copy()


def main():
    """测试浏览器爬虫"""
    print("=" * 60)
    print("京东浏览器爬虫测试")
    print("=" * 60)
    
    # Cookie 文件路径
    cookies_file = os.path.join(os.path.dirname(__file__), '..', 'data', 'cookies.json')
    
    # 创建爬虫（headless=False 可以看到浏览器操作）
    spider = BrowserSpider(headless=False, cookies_file=cookies_file)
    
    try:
        # 启动浏览器
        spider.start()
        
        # 测试商品
        test_skus = ['100012043978']
        
        for sku in test_skus:
            print(f"\n测试商品: {sku}")
            print("-" * 40)
            
            result = spider.crawl_product(sku)
            
            print(f"成功: {result['success']}")
            print(f"名称: {result.get('name', '未获取')}")
            print(f"价格: {result.get('price', '未获取')}")
            print(f"店铺: {result.get('shop_name', '未获取')}")
            print(f"品牌: {result.get('brand', '未获取')}")
            print(f"库存: {result.get('stock_info', '未获取')}")
            
            if result.get('error'):
                print(f"错误: {result['error']}")
        
        print(f"\n统计: {spider.get_stats()}")
        
        # 暂停让用户看到结果
        input("\n按 Enter 关闭浏览器...")
        
    finally:
        spider.stop()


if __name__ == '__main__':
    main()
