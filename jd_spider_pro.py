#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东智能爬虫系统 Pro - 专业电商数据采集工具

功能模块：
1. 关键词搜索 - 批量搜索商品列表
2. 商品详情 - 爬取完整商品信息（60+字段）
3. 评论分析 - 爬取评论并进行情感分析
4. 店铺分析 - 获取店铺评分、规模、商品列表
5. 竞品监控 - 监控指定SKU的价格和销量变化

使用前提：
- 安装 playwright: pip install playwright && playwright install chromium
- 启动 Edge 浏览器并登录京东

作者: AI Assistant
版本: 2.0.0
"""

import os
import sys
import json
import csv
import time
import random
from datetime import datetime
from typing import Dict, List, Optional, Any

from playwright.sync_api import sync_playwright

# 添加项目根目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from jd_crawler.models.product import ProductData, get_simple_csv_headers
from jd_crawler.spiders.detail_spider_v2 import ProductDetailSpiderV2 as ProductDetailSpider
from jd_crawler.spiders.comment_spider import CommentSpider
from jd_crawler.spiders.shop_spider import ShopSpider, ShopData


# ============================================================
# 配置
# ============================================================

DATA_DIR = os.path.join(BASE_DIR, 'data')
OUTPUT_DIR = os.path.join(BASE_DIR, 'output')
KEYWORDS_FILE = os.path.join(DATA_DIR, 'keywords.txt')

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ============================================================
# 智能爬虫主类
# ============================================================

class JDSpiderPro:
    """
    京东智能爬虫系统
    集成搜索、详情、评论、店铺等多种爬取功能
    """
    
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None
        self.is_connected = False
        
        # 子爬虫
        self.detail_spider = None
        self.comment_spider = None
        self.shop_spider = None
        
        # 统计
        self.stats = {
            'search_count': 0,
            'detail_count': 0,
            'comment_count': 0,
            'shop_count': 0,
            'start_time': None
        }
    
    def connect_to_edge(self) -> bool:
        """连接到已打开的 Edge 浏览器"""
        print("=" * 70)
        print("  京东智能爬虫系统 Pro v2.0")
        print("=" * 70)
        print("\n📋 启动前准备：")
        print("  1. 关闭所有 Edge 窗口")
        print("  2. 运行以下命令启动 Edge：")
        print()
        print('     & "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe" --remote-debugging-port=9222')
        print()
        print("  3. 在 Edge 中登录京东账号")
        print("  4. 浏览几个页面后返回")
        print()
        input("  准备好后按 Enter 继续...")
        
        try:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.connect_over_cdp("http://localhost:9222")
            
            contexts = self.browser.contexts
            if contexts and contexts[0].pages:
                self.page = contexts[0].pages[0]
            else:
                context = contexts[0] if contexts else self.browser.new_context()
                self.page = context.new_page()
            
            # 初始化子爬虫
            self.detail_spider = ProductDetailSpider(self.page)
            self.comment_spider = CommentSpider(self.page)
            self.shop_spider = ShopSpider(self.page)
            
            self.is_connected = True
            self.stats['start_time'] = datetime.now()
            
            print(f"\n✅ 连接成功！当前页面: {self.page.url}")
            return True
            
        except Exception as e:
            print(f"\n❌ 连接失败: {e}")
            print("\n请确保 Edge 已使用 --remote-debugging-port=9222 参数启动")
            return False
    
    def close(self):
        """关闭连接"""
        if self.playwright:
            self.playwright.stop()
        self.is_connected = False
    
    # ========================================
    # 搜索爬虫
    # ========================================
    
    def search_keyword(
        self, 
        keyword: str, 
        max_pages: int = 10,
        get_detail: bool = False
    ) -> List[Dict]:
        """
        搜索关键词获取商品列表
        
        Args:
            keyword: 搜索关键词
            max_pages: 最大页数
            get_detail: 是否获取详情（会大幅增加时间）
            
        Returns:
            商品列表
        """
        print(f"\n🔍 搜索: {keyword}")
        products = []
        
        for page_num in range(1, max_pages + 1):
            url = f'https://search.jd.com/Search?keyword={keyword}&page={page_num * 2 - 1}'
            
            try:
                self.page.goto(url, timeout=30000)
                time.sleep(random.uniform(2, 4))
                
                # 滚动加载
                for _ in range(4):
                    self.page.evaluate('window.scrollBy(0, 1000)')
                    time.sleep(0.4)
                
                # 提取商品
                items = self._extract_search_results(keyword, page_num)
                
                if not items:
                    print(f"  第 {page_num} 页: 无商品，停止")
                    break
                
                # 如果需要详情，进入每个商品页
                if get_detail:
                    for i, item in enumerate(items):
                        sku = item.get('sku')
                        if sku:
                            print(f"    获取详情 [{i+1}/{len(items)}]: {sku}")
                            detail = self.detail_spider.crawl_product(sku)
                            if detail:
                                # 合并数据
                                item.update(detail.to_flat_dict())
                            time.sleep(random.uniform(1, 2))
                
                products.extend(items)
                print(f"  第 {page_num} 页: {len(items)} 个商品")
                
                self.stats['search_count'] += len(items)
                
                time.sleep(random.uniform(2, 4))
                
            except Exception as e:
                print(f"  第 {page_num} 页出错: {e}")
        
        return products
    
    def _extract_search_results(self, keyword: str, page_num: int) -> List[Dict]:
        """提取搜索结果"""
        try:
            return self.page.evaluate(f'''() => {{
                const products = [];
                const items = document.querySelectorAll('[data-sku]');
                let rank = ({page_num} - 1) * 60;
                
                items.forEach(item => {{
                    const sku = item.getAttribute('data-sku');
                    if (!sku) return;
                    
                    rank++;
                    
                    let name = '';
                    let price = '';
                    let shop = '';
                    let image = '';
                    let comments = '';
                    
                    // 商品名称
                    const nameEl = item.querySelector('a[title], [class*="title"], [class*="name"] a');
                    if (nameEl) {{
                        name = nameEl.getAttribute('title') || nameEl.textContent.trim();
                    }}
                    
                    // 价格
                    const priceEl = item.querySelector('[class*="price"] span, [class*="price"] i');
                    if (priceEl) {{
                        price = priceEl.textContent.trim().replace(/[¥￥]/g, '');
                    }}
                    
                    // 店铺
                    const shopEl = item.querySelector('[class*="shop"] a, [class*="store"] a');
                    if (shopEl) {{
                        shop = shopEl.textContent.trim();
                    }}
                    
                    // 图片
                    const imgEl = item.querySelector('img');
                    if (imgEl) {{
                        image = imgEl.getAttribute('data-lazy-img') || imgEl.src || '';
                        if (image.startsWith('//')) image = 'https:' + image;
                    }}
                    
                    // 评论数
                    const commentEl = item.querySelector('[class*="comment"], [class*="commit"]');
                    if (commentEl) {{
                        comments = commentEl.textContent.trim();
                    }}
                    
                    products.push({{
                        sku: sku,
                        name: name,
                        price: price,
                        shop: shop,
                        shop_type: shop.includes('自营') ? '京东自营' : (shop.includes('旗舰') ? '旗舰店' : 'POP'),
                        comments: comments,
                        image: image,
                        url: 'https://item.jd.com/' + sku + '.html',
                        search_keyword: "{keyword}",
                        search_rank: rank,
                        page_num: {page_num},
                        crawl_time: new Date().toISOString()
                    }});
                }});
                
                return products;
            }}''')
        except Exception as e:
            print(f"    提取失败: {e}")
            return []
    
    def batch_search(
        self, 
        keywords: List[str], 
        max_pages: int = 10,
        output_file: str = None
    ) -> str:
        """
        批量搜索多个关键词
        
        Args:
            keywords: 关键词列表
            max_pages: 每个关键词的最大页数
            output_file: 输出文件路径（可选）
            
        Returns:
            输出文件路径
        """
        if not output_file:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = os.path.join(OUTPUT_DIR, f'jd_search_{timestamp}.csv')
        
        all_products = []
        total = len(keywords)
        
        print(f"\n📦 批量搜索: {total} 个关键词")
        print(f"📁 输出文件: {output_file}\n")
        
        for i, keyword in enumerate(keywords):
            print(f"\n[{i+1}/{total}] {keyword}")
            products = self.search_keyword(keyword, max_pages=max_pages)
            all_products.extend(products)
            
            # 定期保存
            if len(all_products) > 0 and (i + 1) % 5 == 0:
                self._save_to_csv(all_products, output_file)
                print(f"\n  💾 已保存 {len(all_products)} 条数据")
            
            if i < total - 1:
                delay = random.uniform(5, 10)
                print(f"  ⏳ 休息 {delay:.1f}s...")
                time.sleep(delay)
        
        # 最终保存
        self._save_to_csv(all_products, output_file)
        print(f"\n✅ 完成！共 {len(all_products)} 个商品，保存到: {output_file}")
        
        return output_file
    
    # ========================================
    # 详情爬虫
    # ========================================
    
    def get_product_detail(self, sku: str) -> Optional[ProductData]:
        """
        获取单个商品的完整详情
        
        Args:
            sku: 商品SKU
            
        Returns:
            ProductData 对象
        """
        print(f"\n📦 获取详情: {sku}")
        product = self.detail_spider.crawl_product(sku)
        
        if product:
            self.stats['detail_count'] += 1
            print(f"  ✅ {product.name[:40]}...")
            print(f"     价格: ¥{product.price.current_price}")
            print(f"     评论: {product.sales.comment_count} | 好评率: {product.sales.good_rate}%")
            print(f"     店铺: {product.shop.shop_name} ({product.shop.shop_type})")
        
        return product
    
    def batch_get_details(
        self, 
        skus: List[str],
        output_file: str = None
    ) -> str:
        """
        批量获取商品详情
        
        Args:
            skus: SKU列表
            output_file: 输出文件路径
            
        Returns:
            输出文件路径
        """
        if not output_file:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = os.path.join(OUTPUT_DIR, f'jd_details_{timestamp}.json')
        
        products = []
        total = len(skus)
        
        print(f"\n📦 批量获取详情: {total} 个商品")
        
        for i, sku in enumerate(skus):
            print(f"\n[{i+1}/{total}] SKU: {sku}")
            product = self.detail_spider.crawl_product(sku)
            
            if product:
                products.append(product.to_dict())
                self.stats['detail_count'] += 1
            
            if i < total - 1:
                time.sleep(random.uniform(3, 6))
        
        # 保存为JSON
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(products, f, ensure_ascii=False, indent=2)
        
        print(f"\n✅ 完成！共 {len(products)} 个商品，保存到: {output_file}")
        return output_file
    
    # ========================================
    # 评论爬虫
    # ========================================
    
    def get_comments(
        self, 
        sku: str, 
        max_pages: int = 10,
        comment_type: str = 'all'
    ) -> Dict:
        """
        获取商品评论及分析
        
        Args:
            sku: 商品SKU
            max_pages: 最大页数
            comment_type: 评论类型 all/good/bad/image
            
        Returns:
            评论数据和分析结果
        """
        result = self.comment_spider.crawl_and_analyze(sku, max_pages=max_pages)
        self.stats['comment_count'] += len(result.get('comments', []))
        
        return result
    
    def batch_get_comments(
        self, 
        skus: List[str],
        max_pages: int = 5,
        output_file: str = None
    ) -> str:
        """
        批量获取商品评论
        """
        if not output_file:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = os.path.join(OUTPUT_DIR, f'jd_comments_{timestamp}.json')
        
        all_data = []
        
        for i, sku in enumerate(skus):
            print(f"\n[{i+1}/{len(skus)}] SKU: {sku}")
            data = self.get_comments(sku, max_pages=max_pages)
            all_data.append(data)
            
            if i < len(skus) - 1:
                time.sleep(random.uniform(3, 5))
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(all_data, f, ensure_ascii=False, indent=2)
        
        print(f"\n✅ 评论数据已保存: {output_file}")
        return output_file
    
    # ========================================
    # 店铺爬虫
    # ========================================
    
    def get_shop_info(self, shop_id: str) -> Optional[ShopData]:
        """获取店铺信息"""
        print(f"\n🏪 分析店铺: {shop_id}")
        shop = self.shop_spider.crawl_shop(shop_id)
        
        if shop:
            self.stats['shop_count'] += 1
            print(f"  店铺名: {shop.shop_name}")
            print(f"  类型: {shop.shop_type}")
            print(f"  评分: 服务{shop.score_service} 物流{shop.score_delivery} 商品{shop.score_product}")
            print(f"  粉丝: {shop.follower_count}")
        
        return shop
    
    def get_shop_from_product(self, sku: str) -> Optional[ShopData]:
        """从商品页获取店铺信息"""
        return self.shop_spider.crawl_shop_from_product(sku)
    
    def get_shop_products(
        self, 
        shop_id: str, 
        max_pages: int = 5
    ) -> List[Dict]:
        """获取店铺商品列表"""
        return self.shop_spider.get_shop_products(shop_id, max_pages=max_pages)
    
    # ========================================
    # 综合功能
    # ========================================
    
    def full_crawl(
        self, 
        keyword: str, 
        search_pages: int = 5,
        detail_count: int = 20,
        comment_pages: int = 3
    ) -> Dict:
        """
        完整爬取流程：搜索 -> 详情 -> 评论
        
        Args:
            keyword: 搜索关键词
            search_pages: 搜索页数
            detail_count: 获取详情的商品数量
            comment_pages: 每个商品的评论页数
            
        Returns:
            完整数据
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        print(f"\n{'='*60}")
        print(f"  完整爬取: {keyword}")
        print(f"{'='*60}")
        
        # 1. 搜索
        print("\n📌 步骤 1/3: 搜索商品列表")
        products = self.search_keyword(keyword, max_pages=search_pages)
        print(f"  找到 {len(products)} 个商品")
        
        # 2. 获取详情
        print(f"\n📌 步骤 2/3: 获取商品详情 (前 {detail_count} 个)")
        details = []
        for i, p in enumerate(products[:detail_count]):
            sku = p.get('sku')
            if not sku:
                continue
            
            print(f"  [{i+1}/{min(detail_count, len(products))}] {sku}")
            detail = self.detail_spider.crawl_product(sku)
            if detail:
                details.append(detail.to_dict())
            
            time.sleep(random.uniform(2, 4))
        
        # 3. 获取评论
        print(f"\n📌 步骤 3/3: 获取评论分析 (前 5 个)")
        comments = []
        for i, p in enumerate(products[:5]):
            sku = p.get('sku')
            if not sku:
                continue
            
            print(f"  [{i+1}/5] 评论: {sku}")
            result = self.comment_spider.crawl_and_analyze(sku, max_pages=comment_pages)
            comments.append(result)
            
            time.sleep(random.uniform(2, 3))
        
        # 保存结果
        output = {
            'keyword': keyword,
            'crawl_time': timestamp,
            'search_results': products,
            'product_details': details,
            'comments_analysis': comments
        }
        
        output_file = os.path.join(OUTPUT_DIR, f'jd_full_{keyword}_{timestamp}.json')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        
        print(f"\n{'='*60}")
        print(f"  ✅ 完整爬取完成！")
        print(f"  - 搜索结果: {len(products)}")
        print(f"  - 商品详情: {len(details)}")
        print(f"  - 评论分析: {len(comments)}")
        print(f"  - 保存文件: {output_file}")
        print(f"{'='*60}")
        
        return output
    
    # ========================================
    # 工具方法
    # ========================================
    
    def _save_to_csv(self, products: List[Dict], filepath: str):
        """保存商品数据到CSV"""
        if not products:
            return
        
        # 获取所有字段
        headers = list(products[0].keys())
        
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            writer.writerows(products)
    
    def show_stats(self):
        """显示统计信息"""
        if not self.stats['start_time']:
            return
        
        duration = datetime.now() - self.stats['start_time']
        
        print(f"\n{'='*50}")
        print("  📊 爬取统计")
        print(f"{'='*50}")
        print(f"  运行时长: {duration}")
        print(f"  搜索商品: {self.stats['search_count']}")
        print(f"  详情爬取: {self.stats['detail_count']}")
        print(f"  评论爬取: {self.stats['comment_count']}")
        print(f"  店铺分析: {self.stats['shop_count']}")
        print(f"{'='*50}")


# ============================================================
# 交互式界面
# ============================================================

def interactive_menu(spider: JDSpiderPro):
    """交互式菜单"""
    while True:
        print(f"\n{'='*60}")
        print("  京东智能爬虫系统 - 主菜单")
        print(f"{'='*60}")
        print("  1. 🔍 关键词搜索（快速模式）")
        print("  2. 📦 关键词搜索 + 商品详情（完整模式）")
        print("  3. 📋 批量搜索（从 keywords.txt）")
        print("  4. 📄 获取单个商品详情")
        print("  5. 💬 获取商品评论分析")
        print("  6. 🏪 店铺信息分析")
        print("  7. 🚀 完整爬取（搜索+详情+评论）")
        print("  8. 📊 查看统计")
        print("  0. 退出")
        print(f"{'='*60}")
        
        choice = input("\n请选择: ").strip()
        
        if choice == '0':
            spider.show_stats()
            print("\n👋 再见！")
            break
        
        elif choice == '1':
            keyword = input("输入搜索关键词: ").strip()
            pages = input("爬取页数 [默认10]: ").strip() or '10'
            products = spider.search_keyword(keyword, max_pages=int(pages))
            
            if products:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                output_file = os.path.join(OUTPUT_DIR, f'search_{keyword}_{timestamp}.csv')
                spider._save_to_csv(products, output_file)
                print(f"\n✅ 已保存 {len(products)} 个商品到: {output_file}")
        
        elif choice == '2':
            keyword = input("输入搜索关键词: ").strip()
            pages = input("爬取页数 [默认5]: ").strip() or '5'
            products = spider.search_keyword(keyword, max_pages=int(pages), get_detail=True)
            
            if products:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                output_file = os.path.join(OUTPUT_DIR, f'detail_{keyword}_{timestamp}.csv')
                spider._save_to_csv(products, output_file)
                print(f"\n✅ 已保存 {len(products)} 个商品到: {output_file}")
        
        elif choice == '3':
            if os.path.exists(KEYWORDS_FILE):
                with open(KEYWORDS_FILE, 'r', encoding='utf-8') as f:
                    keywords = [line.strip() for line in f if line.strip()]
                print(f"读取到 {len(keywords)} 个关键词")
                pages = input("每个关键词爬取页数 [默认10]: ").strip() or '10'
                spider.batch_search(keywords, max_pages=int(pages))
            else:
                print(f"❌ 关键词文件不存在: {KEYWORDS_FILE}")
                print("请创建文件并每行写入一个关键词")
        
        elif choice == '4':
            sku = input("输入商品SKU: ").strip()
            product = spider.get_product_detail(sku)
            if product:
                output_file = os.path.join(OUTPUT_DIR, f'detail_{sku}.json')
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(product.to_dict(), f, ensure_ascii=False, indent=2)
                print(f"\n✅ 已保存到: {output_file}")
        
        elif choice == '5':
            sku = input("输入商品SKU: ").strip()
            pages = input("评论页数 [默认10]: ").strip() or '10'
            result = spider.get_comments(sku, max_pages=int(pages))
            
            output_file = os.path.join(OUTPUT_DIR, f'comments_{sku}.json')
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            
            # 显示分析结果
            analysis = result.get('analysis', {})
            print(f"\n📊 评论分析结果:")
            print(f"  评论总数: {analysis.get('total_count', 0)}")
            print(f"  平均评分: {analysis.get('avg_score', 0)}")
            print(f"  晒图评论: {analysis.get('with_image_count', 0)}")
            print(f"  追评数量: {analysis.get('with_after_count', 0)}")
            print(f"  正面关键词: {', '.join(analysis.get('positive_keywords', [])[:5])}")
            print(f"  负面关键词: {', '.join(analysis.get('negative_keywords', [])[:5])}")
            print(f"\n✅ 已保存到: {output_file}")
        
        elif choice == '6':
            print("获取店铺信息：")
            print("  a. 输入店铺ID")
            print("  b. 从商品SKU获取")
            sub = input("选择: ").strip().lower()
            
            if sub == 'a':
                shop_id = input("输入店铺ID: ").strip()
                shop = spider.get_shop_info(shop_id)
            else:
                sku = input("输入商品SKU: ").strip()
                shop = spider.get_shop_from_product(sku)
            
            if shop:
                output_file = os.path.join(OUTPUT_DIR, f'shop_{shop.shop_id}.json')
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(shop.to_dict(), f, ensure_ascii=False, indent=2)
                print(f"\n✅ 已保存到: {output_file}")
        
        elif choice == '7':
            keyword = input("输入搜索关键词: ").strip()
            spider.full_crawl(keyword)
        
        elif choice == '8':
            spider.show_stats()
        
        else:
            print("无效选择，请重新输入")


# ============================================================
# 主入口
# ============================================================

def main():
    spider = JDSpiderPro()
    
    if not spider.connect_to_edge():
        return
    
    try:
        # 预热
        print("\n⏳ 预热浏览器...")
        spider.page.goto('https://www.jd.com/')
        time.sleep(2)
        print("✅ 预热完成！")
        
        # 进入交互菜单
        interactive_menu(spider)
        
    except KeyboardInterrupt:
        print("\n\n👋 用户中断，正在退出...")
    
    finally:
        spider.close()


if __name__ == '__main__':
    main()
