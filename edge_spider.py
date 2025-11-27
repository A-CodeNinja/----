#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东爬虫 - 连接到已有的 Edge 浏览器
这样可以利用你正常登录的浏览器会话，绕过反爬检测
"""

import os
import sys
import json
import time
import random
import csv
from datetime import datetime
from typing import Dict, List, Optional
from playwright.sync_api import sync_playwright

# 配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
OUTPUT_DIR = os.path.join(BASE_DIR, 'output')
KEYWORDS_FILE = os.path.join(DATA_DIR, 'keywords.txt')

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


class JDEdgeSpider:
    """
    连接到已打开的 Edge 浏览器进行爬取
    """
    
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None
        self.stats = {'total': 0, 'success': 0, 'failed': 0}
        self.crawled_skus = set()
    
    def connect_to_edge(self):
        """连接到已打开的 Edge 浏览器"""
        print("=" * 60)
        print("连接到 Edge 浏览器")
        print("=" * 60)
        print("\n请确保你已经：")
        print("1. 关闭所有 Edge 窗口")
        print("2. 运行以下命令启动 Edge（复制到 PowerShell）：")
        print()
        print('  & "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe" --remote-debugging-port=9222')
        print()
        print("3. 在打开的 Edge 中登录京东")
        print("4. 随便浏览几个页面")
        print()
        input("准备好后按 Enter 继续...")
        
        try:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.connect_over_cdp("http://localhost:9222")
            
            # 获取已有的页面
            contexts = self.browser.contexts
            if contexts:
                pages = contexts[0].pages
                if pages:
                    self.page = pages[0]
                    print(f"✅ 成功连接到 Edge！当前页面: {self.page.url}")
                    return True
            
            # 如果没有页面，创建新页面
            context = self.browser.contexts[0] if self.browser.contexts else self.browser.new_context()
            self.page = context.new_page()
            print("✅ 成功连接到 Edge！")
            return True
            
        except Exception as e:
            print(f"❌ 连接失败: {e}")
            print("\n请确保：")
            print("1. Edge 已使用 --remote-debugging-port=9222 参数启动")
            print("2. 没有其他程序占用 9222 端口")
            return False
    
    def warm_up(self):
        """预热 - 模拟正常用户行为"""
        print("\n正在预热浏览器...")
        
        # 访问首页
        self.page.goto('https://www.jd.com/')
        time.sleep(3)
        
        # 随机滚动
        for _ in range(3):
            self.page.evaluate('window.scrollBy(0, 500)')
            time.sleep(1)
        
        print("预热完成！")
    
    def search_keyword(self, keyword: str, max_pages: int = 5) -> List[Dict]:
        """搜索关键词并获取商品列表"""
        print(f"\n搜索: {keyword}")
        products = []
        
        for page_num in range(1, max_pages + 1):
            url = f'https://search.jd.com/Search?keyword={keyword}&page={page_num * 2 - 1}'
            
            try:
                self.page.goto(url)
                time.sleep(random.uniform(3, 5))
                
                # 检查是否正常加载
                if 'search.jd.com' not in self.page.url:
                    print(f"  ⚠️ 页面被重定向，等待...")
                    time.sleep(5)
                    self.page.goto(url)
                    time.sleep(3)
                
                # 滚动加载
                for _ in range(3):
                    self.page.evaluate('window.scrollBy(0, 1000)')
                    time.sleep(0.5)
                
                # 提取商品
                items = self._extract_products()
                
                if not items:
                    print(f"  第 {page_num} 页无商品")
                    break
                
                products.extend(items)
                print(f"  第 {page_num} 页: {len(items)} 个商品")
                
                # 延迟
                time.sleep(random.uniform(2, 4))
                
            except Exception as e:
                print(f"  第 {page_num} 页出错: {e}")
        
        return products
    
    def _extract_products(self) -> List[Dict]:
        """提取当前页面的商品"""
        try:
            return self.page.evaluate('''() => {
                const products = [];
                
                // 新版京东页面结构：div[data-sku]
                const items = document.querySelectorAll('[data-sku]');
                
                console.log('找到商品数:', items.length);
                
                items.forEach(item => {
                    const sku = item.getAttribute('data-sku');
                    if (!sku) return;
                    
                    // 新版选择器
                    let name = '';
                    let price = '';
                    let shop = '';
                    let image = '';
                    let comments = '';
                    
                    // 商品名称 - 尝试多种选择器
                    const nameEl = item.querySelector('a[title], .p-name em, .p-name a, [class*="title"], [class*="name"]');
                    if (nameEl) {
                        name = nameEl.getAttribute('title') || nameEl.textContent.trim();
                    }
                    
                    // 价格 - 尝试多种选择器
                    const priceEl = item.querySelector('[class*="price"] span, [class*="price"] i, .p-price i, .p-price strong i');
                    if (priceEl) {
                        price = priceEl.textContent.trim().replace('¥', '').replace('￥', '');
                    }
                    
                    // 店铺
                    const shopEl = item.querySelector('[class*="shop"] a, .p-shop a, [class*="store"]');
                    if (shopEl) {
                        shop = shopEl.textContent.trim();
                    }
                    
                    // 图片
                    const imgEl = item.querySelector('img');
                    if (imgEl) {
                        image = imgEl.getAttribute('data-lazy-img') || imgEl.getAttribute('src') || '';
                        if (image.startsWith('//')) image = 'https:' + image;
                    }
                    
                    // 评论数
                    const commentEl = item.querySelector('[class*="comment"], [class*="commit"], .p-commit a');
                    if (commentEl) {
                        comments = commentEl.textContent.trim();
                    }
                    
                    // 只添加有 SKU 的商品
                    if (sku) {
                        products.push({
                            sku: sku,
                            name: name || '未获取',
                            price: price,
                            shop: shop,
                            image: image,
                            comments: comments,
                            url: 'https://item.jd.com/' + sku + '.html'
                        });
                    }
                });
                
                return products;
            }''')
        except Exception as e:
            print(f"    提取出错: {e}")
            return []
    
    def batch_crawl(self, keywords: List[str], max_pages: int = 10, output_file: str = None):
        """批量爬取"""
        if not output_file:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = os.path.join(OUTPUT_DIR, f'jd_products_{timestamp}.csv')
        
        print(f"\n批量爬取: {len(keywords)} 个关键词")
        print(f"输出文件: {output_file}")
        
        # 创建CSV
        with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'sku', 'name', 'price', 'shop', 'comments', 'image', 'url', 'keyword', 'time'
            ])
            writer.writeheader()
        
        total = 0
        for i, kw in enumerate(keywords, 1):
            print(f"\n[{i}/{len(keywords)}] {kw}")
            
            products = self.search_keyword(kw, max_pages)
            
            if products:
                with open(output_file, 'a', newline='', encoding='utf-8-sig') as f:
                    writer = csv.DictWriter(f, fieldnames=[
                        'sku', 'name', 'price', 'shop', 'comments', 'image', 'url', 'keyword', 'time'
                    ])
                    for p in products:
                        p['keyword'] = kw
                        p['time'] = datetime.now().isoformat()
                        writer.writerow(p)
                
                total += len(products)
                print(f"  已保存 {len(products)} 个，累计 {total}")
            
            # 关键词间休息
            if i < len(keywords):
                delay = random.uniform(5, 10)
                print(f"  休息 {delay:.1f}s...")
                time.sleep(delay)
        
        print(f"\n完成！共 {total} 个商品，保存到: {output_file}")
    
    def close(self):
        """关闭连接"""
        if self.playwright:
            self.playwright.stop()


def main():
    print("=" * 60)
    print("京东爬虫 - Edge 浏览器版")
    print("=" * 60)
    
    spider = JDEdgeSpider()
    
    try:
        if not spider.connect_to_edge():
            return
        
        # 预热
        spider.warm_up()
        
        print("\n请选择：")
        print("1. 测试单个关键词")
        print("2. 批量爬取（从 data/keywords.txt）")
        print("3. 输入多个关键词爬取")
        
        choice = input("\n选项: ").strip()
        
        if choice == '1':
            kw = input("输入关键词: ").strip() or "手机"
            products = spider.search_keyword(kw, max_pages=3)
            print(f"\n获取 {len(products)} 个商品:")
            for p in products[:5]:
                print(f"  {p['name'][:40]} | ¥{p['price']}")
        
        elif choice == '2':
            if os.path.exists(KEYWORDS_FILE):
                with open(KEYWORDS_FILE, 'r', encoding='utf-8') as f:
                    keywords = [line.strip() for line in f if line.strip()]
                spider.batch_crawl(keywords)
            else:
                print(f"文件不存在: {KEYWORDS_FILE}")
                print("请创建该文件，每行一个关键词")
        
        elif choice == '3':
            print("输入关键词（每行一个，空行结束）：")
            keywords = []
            while True:
                line = input()
                if not line.strip():
                    break
                keywords.append(line.strip())
            if keywords:
                spider.batch_crawl(keywords)
        
    finally:
        spider.close()


if __name__ == '__main__':
    main()
