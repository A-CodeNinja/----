#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东大规模爬虫 - 支持50万+商品爬取
使用 Playwright 浏览器自动化，支持登录状态持久化
"""

import os
import sys
import json
import time
import random
import csv
from datetime import datetime
from typing import Dict, List, Optional, Any
from playwright.sync_api import sync_playwright, Page, Browser, BrowserContext

# 添加项目根目录
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 配置
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
OUTPUT_DIR = os.path.join(BASE_DIR, 'output')
STORAGE_FILE = os.path.join(DATA_DIR, 'browser_state.json')  # 保存登录状态

# 确保目录存在
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


class JDMassSpider:
    """
    京东大规模爬虫
    支持：
    1. 登录状态持久化（只需登录一次）
    2. 关键词搜索批量爬取
    3. 分类页面批量爬取
    4. 断点续爬
    5. 数据导出 CSV/JSON
    """
    
    def __init__(self, headless: bool = False):
        """
        初始化爬虫
        
        Args:
            headless: 是否无头模式（首次登录必须 False）
        """
        self.headless = headless
        self.playwright = None
        self.browser: Browser = None
        self.context: BrowserContext = None
        self.page: Page = None
        
        # 统计
        self.stats = {
            'total_searched': 0,
            'total_crawled': 0,
            'success': 0,
            'failed': 0,
            'start_time': None
        }
        
        # 已爬取的 SKU（用于去重）
        self.crawled_skus = set()
        self._load_crawled_skus()
    
    def _load_crawled_skus(self):
        """加载已爬取的 SKU 列表"""
        sku_file = os.path.join(DATA_DIR, 'crawled_skus.txt')
        if os.path.exists(sku_file):
            with open(sku_file, 'r') as f:
                self.crawled_skus = set(line.strip() for line in f if line.strip())
            print(f"已加载 {len(self.crawled_skus)} 个已爬取的 SKU")
    
    def _save_crawled_sku(self, sku: str):
        """保存已爬取的 SKU"""
        self.crawled_skus.add(sku)
        sku_file = os.path.join(DATA_DIR, 'crawled_skus.txt')
        with open(sku_file, 'a') as f:
            f.write(f"{sku}\n")
    
    def start(self):
        """启动浏览器"""
        print("=" * 60)
        print("启动京东爬虫浏览器...")
        print("=" * 60)
        
        self.playwright = sync_playwright().start()
        
        # 启动浏览器
        self.browser = self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--no-sandbox',
            ]
        )
        
        # 检查是否有保存的登录状态
        if os.path.exists(STORAGE_FILE):
            print("检测到保存的登录状态，正在恢复...")
            self.context = self.browser.new_context(
                storage_state=STORAGE_FILE,
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36',
                locale='zh-CN',
            )
        else:
            print("未检测到登录状态，需要手动登录...")
            self.context = self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36',
                locale='zh-CN',
            )
        
        self.page = self.context.new_page()
        self.page.set_default_timeout(30000)
        
        self.stats['start_time'] = datetime.now()
        print("浏览器启动成功！")
    
    def login(self) -> bool:
        """
        登录京东（交互式）
        
        Returns:
            bool: 是否登录成功
        """
        print("\n" + "=" * 60)
        print("步骤 1: 登录京东")
        print("=" * 60)
        
        # 访问京东首页
        self.page.goto('https://www.jd.com/')
        time.sleep(2)
        
        # 检查是否已登录
        if self._check_login():
            print("✅ 检测到已登录状态！")
            self._save_login_state()
            return True
        
        print("\n" + "-" * 60)
        print("请在浏览器中手动登录京东（扫码或账号密码）")
        print("登录成功后，请回到这里按 Enter 键继续...")
        print("-" * 60)
        
        input("\n>>> 登录完成后按 Enter 继续: ")
        
        # 再次检查登录状态
        time.sleep(2)
        if self._check_login():
            print("✅ 登录成功！正在保存登录状态...")
            self._save_login_state()
            return True
        else:
            print("❌ 登录失败，请重试")
            return False
    
    def _check_login(self) -> bool:
        """检查是否已登录"""
        try:
            # 刷新页面
            self.page.goto('https://www.jd.com/')
            time.sleep(2)
            
            # 检查是否有用户名显示
            user_element = self.page.query_selector('.nickname, .user-name, #ttbar-login .label')
            if user_element:
                text = user_element.inner_text().strip()
                if text and '登录' not in text and '注册' not in text:
                    print(f"当前用户: {text}")
                    return True
            
            # 检查是否有"我的订单"等已登录才有的元素
            my_order = self.page.query_selector('a[href*="order.jd.com"]')
            if my_order:
                return True
            
            return False
        except:
            return False
    
    def _save_login_state(self):
        """保存登录状态"""
        try:
            self.context.storage_state(path=STORAGE_FILE)
            print(f"登录状态已保存到: {STORAGE_FILE}")
        except Exception as e:
            print(f"保存登录状态失败: {e}")
    
    def search_and_crawl(self, keyword: str, max_pages: int = 100) -> List[Dict]:
        """
        搜索关键词并爬取所有商品
        
        Args:
            keyword: 搜索关键词
            max_pages: 最大爬取页数（每页约30个商品）
        
        Returns:
            List[Dict]: 商品数据列表
        """
        print(f"\n{'=' * 60}")
        print(f"搜索关键词: {keyword}")
        print(f"最大页数: {max_pages}")
        print('=' * 60)
        
        all_products = []
        
        for page_num in range(1, max_pages + 1):
            print(f"\n--- 第 {page_num}/{max_pages} 页 ---")
            
            # 构建搜索 URL（京东搜索页码是 1,3,5,7...）
            url = f'https://search.jd.com/Search?keyword={keyword}&page={page_num * 2 - 1}'
            
            try:
                # 导航并等待
                self.page.goto(url, timeout=30000)
                time.sleep(3)  # 等待页面加载
                
                # 检查是否触发安全验证
                if 'aq.jd.com' in self.page.url or 'passport.jd.com' in self.page.url:
                    print("⚠️ 触发安全验证，请在浏览器中完成验证...")
                    input("完成验证后按 Enter 继续: ")
                    # 重新访问搜索页
                    self.page.goto(url, timeout=30000)
                    time.sleep(3)
                
                # 滚动页面加载更多商品
                self._scroll_page()
                time.sleep(1)
                
                # 提取商品列表
                products = self._extract_search_results()
                
                if not products:
                    print(f"第 {page_num} 页没有商品，结束搜索")
                    break
                
                print(f"本页获取 {len(products)} 个商品")
                all_products.extend(products)
                self.stats['total_searched'] += len(products)
                
                # 随机延迟
                time.sleep(random.uniform(2, 4))
                
            except Exception as e:
                print(f"第 {page_num} 页爬取失败: {e}")
                # 如果连续失败，暂停一下
                time.sleep(5)
                continue
        
        print(f"\n关键词 '{keyword}' 共获取 {len(all_products)} 个商品")
        return all_products
    
    def _scroll_page(self):
        """滚动页面加载懒加载内容"""
        for i in range(3):
            self.page.evaluate('window.scrollBy(0, window.innerHeight)')
            time.sleep(0.5)
        self.page.evaluate('window.scrollTo(0, 0)')
    
    def _extract_search_results(self) -> List[Dict]:
        """从搜索结果页提取商品信息"""
        products = []
        
        try:
            # 使用 JavaScript 提取商品数据
            items = self.page.evaluate('''() => {
                const products = [];
                
                // 多种选择器尝试
                let items = document.querySelectorAll('#J_goodsList .gl-item');
                if (items.length === 0) {
                    items = document.querySelectorAll('.gl-warp .gl-item');
                }
                if (items.length === 0) {
                    items = document.querySelectorAll('[data-sku]');
                }
                
                console.log('找到商品数:', items.length);
                
                items.forEach(item => {
                    try {
                        // 获取 SKU
                        let sku = item.getAttribute('data-sku');
                        if (!sku) {
                            const skuEl = item.querySelector('[data-sku]');
                            sku = skuEl ? skuEl.getAttribute('data-sku') : null;
                        }
                        if (!sku) return;
                        
                        // 获取商品名
                        let name = '';
                        const nameEl = item.querySelector('.p-name a em, .p-name em, .p-name a, .p-name');
                        if (nameEl) {
                            name = nameEl.textContent.trim();
                        }
                        
                        // 获取价格
                        let price = '';
                        const priceEl = item.querySelector('.p-price strong i, .p-price i, .p-price');
                        if (priceEl) {
                            price = priceEl.textContent.trim();
                        }
                        
                        // 获取店铺
                        let shop = '';
                        const shopEl = item.querySelector('.p-shop a, .p-shop span');
                        if (shopEl) {
                            shop = shopEl.textContent.trim();
                        }
                        
                        // 获取图片
                        let image = '';
                        const imgEl = item.querySelector('.p-img img');
                        if (imgEl) {
                            image = imgEl.getAttribute('data-lazy-img') || imgEl.getAttribute('src') || '';
                            if (image.startsWith('//')) image = 'https:' + image;
                        }
                        
                        // 获取评论数
                        let comments = '';
                        const commentEl = item.querySelector('.p-commit a, .p-commit strong');
                        if (commentEl) {
                            comments = commentEl.textContent.trim();
                        }
                        
                        products.push({
                            sku: sku,
                            name: name,
                            price: price,
                            shop: shop,
                            image: image,
                            comments: comments,
                            url: 'https://item.jd.com/' + sku + '.html'
                        });
                    } catch (e) {
                        console.error('解析商品失败:', e);
                    }
                });
                
                return products;
            }''')
            
            print(f"  JavaScript 返回 {len(items)} 个商品")
            
            # 过滤已爬取的和无效的
            for item in items:
                sku = item.get('sku')
                if sku and sku not in self.crawled_skus and item.get('name'):
                    products.append(item)
            
            return products
            
        except Exception as e:
            print(f"提取搜索结果失败: {e}")
            return []
    
    def crawl_product_detail(self, sku: str) -> Optional[Dict]:
        """
        爬取单个商品详情
        
        Args:
            sku: 商品 SKU
        
        Returns:
            Dict: 商品详细数据
        """
        if sku in self.crawled_skus:
            return None
        
        self.stats['total_crawled'] += 1
        
        try:
            url = f'https://item.jd.com/{sku}.html'
            self.page.goto(url, wait_until='domcontentloaded')
            time.sleep(1.5)
            
            # 使用 JavaScript 提取详细信息
            detail = self.page.evaluate('''() => {
                const data = {};
                
                // 商品名
                const name = document.querySelector('.sku-name, .itemInfo-wrap h1');
                data.name = name ? name.textContent.trim() : '';
                
                // 价格
                const price = document.querySelector('.p-price .price, .summary-price-wrap .price');
                data.price = price ? price.textContent.trim() : '';
                
                // 原价
                const origPrice = document.querySelector('.p-price .del, .summary-price-wrap .del');
                data.original_price = origPrice ? origPrice.textContent.trim() : '';
                
                // 店铺
                const shop = document.querySelector('.J-hove-wrap .name a, .shopName');
                data.shop_name = shop ? shop.textContent.trim() : '';
                
                // 品牌
                const brand = document.querySelector('#parameter-brand li');
                data.brand = brand ? brand.textContent.replace('品牌：', '').trim() : '';
                
                // 评价数
                const comments = document.querySelector('#comment-count a, .comment-count');
                data.comment_count = comments ? comments.textContent.trim() : '';
                
                // 好评率
                const goodRate = document.querySelector('.percent-con, .good-rate');
                data.good_rate = goodRate ? goodRate.textContent.trim() : '';
                
                // 主图
                const mainImg = document.querySelector('#spec-img');
                data.main_image = mainImg ? (mainImg.getAttribute('data-origin') || mainImg.src) : '';
                
                // 商品参数
                const params = {};
                document.querySelectorAll('.parameter2 li, .p-parameter li').forEach(li => {
                    const text = li.textContent;
                    if (text.includes('：')) {
                        const [key, value] = text.split('：');
                        params[key.trim()] = value.trim();
                    }
                });
                data.params = params;
                
                return data;
            }''')
            
            if detail.get('name'):
                detail['sku'] = sku
                detail['url'] = url
                detail['crawled_at'] = datetime.now().isoformat()
                
                self._save_crawled_sku(sku)
                self.stats['success'] += 1
                
                return detail
            else:
                self.stats['failed'] += 1
                return None
                
        except Exception as e:
            self.stats['failed'] += 1
            print(f"商品 {sku} 详情获取失败: {e}")
            return None
    
    def batch_crawl_keywords(self, keywords: List[str], max_pages_per_keyword: int = 100,
                             output_file: str = None):
        """
        批量爬取多个关键词
        
        Args:
            keywords: 关键词列表
            max_pages_per_keyword: 每个关键词最大页数
            output_file: 输出文件名
        """
        if not output_file:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = os.path.join(OUTPUT_DIR, f'products_{timestamp}.csv')
        
        print(f"\n{'=' * 60}")
        print(f"批量爬取任务")
        print(f"关键词数量: {len(keywords)}")
        print(f"每关键词最大页数: {max_pages_per_keyword}")
        print(f"预计商品数: {len(keywords) * max_pages_per_keyword * 30}")
        print(f"输出文件: {output_file}")
        print('=' * 60)
        
        # 创建 CSV 文件
        with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'sku', 'name', 'price', 'original_price', 'shop', 'brand',
                'comments', 'good_rate', 'image', 'url', 'keyword', 'crawled_at'
            ])
            writer.writeheader()
        
        total_products = 0
        
        for i, keyword in enumerate(keywords, 1):
            print(f"\n[{i}/{len(keywords)}] 处理关键词: {keyword}")
            
            # 搜索获取商品列表
            products = self.search_and_crawl(keyword, max_pages_per_keyword)
            
            # 保存到 CSV
            if products:
                with open(output_file, 'a', newline='', encoding='utf-8-sig') as f:
                    writer = csv.DictWriter(f, fieldnames=[
                        'sku', 'name', 'price', 'original_price', 'shop', 'brand',
                        'comments', 'good_rate', 'image', 'url', 'keyword', 'crawled_at'
                    ])
                    for p in products:
                        p['keyword'] = keyword
                        p['crawled_at'] = datetime.now().isoformat()
                        # 重命名字段
                        row = {
                            'sku': p.get('sku', ''),
                            'name': p.get('name', ''),
                            'price': p.get('price', ''),
                            'original_price': '',
                            'shop': p.get('shop', ''),
                            'brand': '',
                            'comments': p.get('comments', ''),
                            'good_rate': '',
                            'image': p.get('image', ''),
                            'url': p.get('url', ''),
                            'keyword': keyword,
                            'crawled_at': p['crawled_at']
                        }
                        writer.writerow(row)
                
                total_products += len(products)
                print(f"已保存 {len(products)} 个商品，累计: {total_products}")
            
            # 关键词之间休息
            if i < len(keywords):
                delay = random.uniform(3, 6)
                print(f"休息 {delay:.1f} 秒...")
                time.sleep(delay)
        
        print(f"\n{'=' * 60}")
        print(f"批量爬取完成！")
        print(f"总商品数: {total_products}")
        print(f"输出文件: {output_file}")
        print('=' * 60)
    
    def stop(self):
        """关闭浏览器"""
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()
        
        # 打印统计
        if self.stats['start_time']:
            duration = datetime.now() - self.stats['start_time']
            print(f"\n运行时长: {duration}")
            print(f"搜索商品: {self.stats['total_searched']}")
            print(f"详情爬取: {self.stats['total_crawled']}")
            print(f"成功: {self.stats['success']}")
            print(f"失败: {self.stats['failed']}")
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return self.stats.copy()


def main():
    """交互式主程序"""
    print("=" * 60)
    print("京东大规模商品爬虫")
    print("支持 50万+ 商品批量爬取")
    print("=" * 60)
    
    spider = JDMassSpider(headless=False)
    
    try:
        # 启动浏览器
        spider.start()
        
        # 登录
        if not spider.login():
            print("登录失败，退出程序")
            return
        
        print("\n" + "=" * 60)
        print("登录成功！准备开始爬取")
        print("=" * 60)
        
        # 示例：爬取几个关键词
        print("\n请选择操作：")
        print("1. 测试爬取（单个关键词，3页）")
        print("2. 批量爬取（多个关键词）")
        print("3. 退出")
        
        choice = input("\n请输入选项 (1/2/3): ").strip()
        
        if choice == '1':
            keyword = input("请输入搜索关键词: ").strip() or "手机"
            products = spider.search_and_crawl(keyword, max_pages=3)
            print(f"\n共获取 {len(products)} 个商品")
            
            # 显示前5个
            for p in products[:5]:
                print(f"  - {p.get('name', '无名称')[:40]} | ¥{p.get('price', '?')}")
        
        elif choice == '2':
            print("\n请输入关键词（每行一个，输入空行结束）：")
            keywords = []
            while True:
                kw = input()
                if not kw.strip():
                    break
                keywords.append(kw.strip())
            
            if keywords:
                max_pages = int(input("每个关键词爬取多少页（默认10）: ") or "10")
                spider.batch_crawl_keywords(keywords, max_pages)
            else:
                print("未输入关键词")
        
        print("\n按 Enter 退出...")
        input()
        
    finally:
        spider.stop()


if __name__ == '__main__':
    main()
