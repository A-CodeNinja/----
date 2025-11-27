#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东店铺分析爬虫 - 获取店铺详细数据

功能：
- 店铺基础信息：名称、类型、ID
- 店铺评分：服务、物流、商品评分
- 店铺规模：粉丝数、商品数、开店时长
- 店铺商品列表
- 竞品分析
"""

import os
import sys
import json
import time
import random
import re
from typing import Dict, List, Optional, Any
from datetime import datetime
from dataclasses import dataclass, field, asdict

# 添加项目根目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)


@dataclass
class ShopData:
    """店铺完整数据"""
    
    # 基础信息
    shop_id: str = ''
    shop_name: str = ''
    shop_type: str = ''                 # 自营/旗舰店/专营店/专卖店/普通店
    is_self_operated: bool = False
    
    # 店铺评分
    score_service: float = 0.0          # 服务态度
    score_delivery: float = 0.0         # 物流速度
    score_product: float = 0.0          # 商品质量
    score_overall: float = 0.0          # 综合评分
    
    # 与行业对比
    vs_industry_service: str = ''
    vs_industry_delivery: str = ''
    vs_industry_product: str = ''
    
    # 店铺规模
    follower_count: int = 0             # 粉丝数
    product_count: int = 0              # 商品数
    shop_age: str = ''                  # 开店时长
    
    # 主营信息
    main_category: str = ''             # 主营类目
    main_brands: List[str] = field(default_factory=list)  # 主营品牌
    
    # 链接
    shop_url: str = ''
    
    # 元数据
    crawl_time: str = ''
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ShopSpider:
    """
    店铺分析爬虫
    需要传入已连接的 Playwright page 对象
    """
    
    def __init__(self, page):
        """
        初始化爬虫
        
        Args:
            page: Playwright page 对象（已登录的浏览器页面）
        """
        self.page = page
    
    def crawl_shop(self, shop_id: str) -> Optional[ShopData]:
        """
        爬取店铺信息
        
        Args:
            shop_id: 店铺ID
            
        Returns:
            ShopData 对象
        """
        shop = ShopData(
            shop_id=shop_id,
            shop_url=f'https://mall.jd.com/index-{shop_id}.html',
            crawl_time=datetime.now().isoformat()
        )
        
        try:
            # 访问店铺首页
            self.page.goto(shop.shop_url, timeout=30000)
            time.sleep(2)
            
            # 提取店铺信息
            self._extract_basic_info(shop)
            self._extract_scores(shop)
            self._extract_scale(shop)
            
            return shop
            
        except Exception as e:
            print(f"  店铺爬取失败: {e}")
            return None
    
    def crawl_shop_from_product(self, sku: str) -> Optional[ShopData]:
        """
        从商品页面获取店铺信息
        
        Args:
            sku: 商品SKU
            
        Returns:
            ShopData 对象
        """
        product_url = f'https://item.jd.com/{sku}.html'
        
        try:
            self.page.goto(product_url, timeout=30000)
            time.sleep(2)
            
            # 从商品页提取店铺信息
            shop_info = self.page.evaluate('''() => {
                const result = {
                    id: '',
                    name: '',
                    url: '',
                    isSelf: false,
                    scores: [],
                    followers: 0
                };
                
                // 店铺链接和名称
                const shopEl = document.querySelector('.J-hove-wrap .name a, .shopName a');
                if (shopEl) {
                    result.name = shopEl.textContent.trim();
                    result.url = shopEl.href;
                    
                    // 从URL提取ID
                    const match = result.url.match(/index-(\d+)\.html/) || 
                                  result.url.match(/\/(\d+)\.html/);
                    if (match) result.id = match[1];
                }
                
                // 是否自营
                result.isSelf = document.querySelector('.u-jd, .self-icon') !== null;
                
                // 评分
                const scoreEls = document.querySelectorAll('.score-count span, .shopJos .item em');
                scoreEls.forEach(el => {
                    const score = parseFloat(el.textContent);
                    if (!isNaN(score)) result.scores.push(score);
                });
                
                // 关注数
                const followEl = document.querySelector('.J-follow-count, .follow-count');
                if (followEl) {
                    let text = followEl.textContent;
                    let count = parseFloat(text.replace(/[^0-9.]/g, ''));
                    if (text.includes('万')) count *= 10000;
                    result.followers = Math.floor(count);
                }
                
                return result;
            }''')
            
            shop = ShopData(
                shop_id=shop_info.get('id', ''),
                shop_name=shop_info.get('name', ''),
                shop_url=shop_info.get('url', ''),
                is_self_operated=shop_info.get('isSelf', False),
                follower_count=shop_info.get('followers', 0),
                crawl_time=datetime.now().isoformat()
            )
            
            scores = shop_info.get('scores', [])
            if len(scores) >= 3:
                shop.score_service = scores[0]
                shop.score_delivery = scores[1]
                shop.score_product = scores[2]
                shop.score_overall = round(sum(scores) / len(scores), 2)
            
            # 店铺类型
            if shop.is_self_operated:
                shop.shop_type = '京东自营'
            elif '旗舰店' in shop.shop_name:
                shop.shop_type = '品牌旗舰店'
            elif '专营店' in shop.shop_name:
                shop.shop_type = '专营店'
            elif '专卖店' in shop.shop_name:
                shop.shop_type = '专卖店'
            else:
                shop.shop_type = 'POP店铺'
            
            return shop
            
        except Exception as e:
            print(f"  从商品页获取店铺信息失败: {e}")
            return None
    
    def _extract_basic_info(self, shop: ShopData):
        """提取店铺基础信息"""
        try:
            info = self.page.evaluate('''() => {
                const result = {
                    name: '',
                    isSelf: false
                };
                
                // 店铺名
                const nameEl = document.querySelector('.shop-name, .shop-title h2, .hd-shopname');
                if (nameEl) result.name = nameEl.textContent.trim();
                
                // 是否自营
                result.isSelf = document.querySelector('.u-jd, .self-icon, .jd-icon') !== null;
                
                return result;
            }''')
            
            shop.shop_name = info.get('name', '') or shop.shop_name
            shop.is_self_operated = info.get('isSelf', False)
            
            # 判断店铺类型
            if shop.is_self_operated:
                shop.shop_type = '京东自营'
            elif '旗舰店' in shop.shop_name:
                shop.shop_type = '品牌旗舰店'
            elif '专营店' in shop.shop_name:
                shop.shop_type = '专营店'
            elif '专卖店' in shop.shop_name:
                shop.shop_type = '专卖店'
            else:
                shop.shop_type = 'POP店铺'
                
        except Exception as e:
            print(f"    提取基础信息出错: {e}")
    
    def _extract_scores(self, shop: ShopData):
        """提取店铺评分"""
        try:
            scores = self.page.evaluate('''() => {
                const result = {
                    service: 0,
                    delivery: 0,
                    product: 0,
                    vsService: '',
                    vsDelivery: '',
                    vsProduct: ''
                };
                
                // 评分项
                const scoreItems = document.querySelectorAll('.score-item, .shop-score-item');
                scoreItems.forEach(item => {
                    const text = item.textContent;
                    const scoreEl = item.querySelector('.score, em, span');
                    const score = scoreEl ? parseFloat(scoreEl.textContent) : 0;
                    
                    const isHigh = item.querySelector('.high, .red') !== null;
                    const isLow = item.querySelector('.low, .green') !== null;
                    const vs = isHigh ? '高于行业' : (isLow ? '低于行业' : '持平');
                    
                    if (text.includes('服务') || text.includes('态度')) {
                        result.service = score;
                        result.vsService = vs;
                    }
                    if (text.includes('物流') || text.includes('配送')) {
                        result.delivery = score;
                        result.vsDelivery = vs;
                    }
                    if (text.includes('商品') || text.includes('描述')) {
                        result.product = score;
                        result.vsProduct = vs;
                    }
                });
                
                return result;
            }''')
            
            shop.score_service = scores.get('service', 0)
            shop.score_delivery = scores.get('delivery', 0)
            shop.score_product = scores.get('product', 0)
            shop.vs_industry_service = scores.get('vsService', '')
            shop.vs_industry_delivery = scores.get('vsDelivery', '')
            shop.vs_industry_product = scores.get('vsProduct', '')
            
            # 综合评分
            valid_scores = [s for s in [shop.score_service, shop.score_delivery, shop.score_product] if s > 0]
            if valid_scores:
                shop.score_overall = round(sum(valid_scores) / len(valid_scores), 2)
                
        except Exception as e:
            print(f"    提取评分出错: {e}")
    
    def _extract_scale(self, shop: ShopData):
        """提取店铺规模信息"""
        try:
            scale = self.page.evaluate('''() => {
                const result = {
                    followers: 0,
                    products: 0,
                    age: ''
                };
                
                // 粉丝数
                const followEl = document.querySelector('.shop-fans, .follower-count, .fans-num');
                if (followEl) {
                    let text = followEl.textContent;
                    let count = parseFloat(text.replace(/[^0-9.]/g, ''));
                    if (text.includes('万')) count *= 10000;
                    result.followers = Math.floor(count);
                }
                
                // 商品数
                const productEl = document.querySelector('.shop-goods-count, .goods-num');
                if (productEl) {
                    result.products = parseInt(productEl.textContent.replace(/[^0-9]/g, ''));
                }
                
                // 开店时长
                const ageEl = document.querySelector('.shop-age, .open-time');
                if (ageEl) {
                    result.age = ageEl.textContent.trim();
                }
                
                return result;
            }''')
            
            shop.follower_count = scale.get('followers', 0) or shop.follower_count
            shop.product_count = scale.get('products', 0)
            shop.shop_age = scale.get('age', '')
            
        except Exception as e:
            print(f"    提取规模信息出错: {e}")
    
    def get_shop_products(
        self, 
        shop_id: str, 
        max_pages: int = 5,
        sort_by: str = 'sale'
    ) -> List[Dict]:
        """
        获取店铺商品列表
        
        Args:
            shop_id: 店铺ID
            max_pages: 最大页数
            sort_by: 排序方式 sale/price_asc/price_desc/comment
            
        Returns:
            商品列表
        """
        products = []
        
        sort_map = {
            'sale': 'sort=0',       # 销量
            'price_asc': 'sort=1',  # 价格升序
            'price_desc': 'sort=2', # 价格降序
            'comment': 'sort=3'     # 评论数
        }
        sort_param = sort_map.get(sort_by, 'sort=0')
        
        for page_num in range(1, max_pages + 1):
            url = f'https://mall.jd.com/view_search-{shop_id}-0-0-0-0-0-0-0-0-0-0-{page_num}-1-24.html?{sort_param}'
            
            try:
                self.page.goto(url, timeout=30000)
                time.sleep(2)
                
                # 滚动加载
                for _ in range(3):
                    self.page.evaluate('window.scrollBy(0, 500)')
                    time.sleep(0.3)
                
                # 提取商品
                items = self.page.evaluate('''() => {
                    const products = [];
                    const items = document.querySelectorAll('.j-sku-item, .gl-item');
                    
                    items.forEach(item => {
                        const sku = item.getAttribute('data-sku');
                        if (!sku) return;
                        
                        const nameEl = item.querySelector('.p-name a, .p-name em');
                        const priceEl = item.querySelector('.p-price i, .p-price strong');
                        const imgEl = item.querySelector('img');
                        
                        products.push({
                            sku: sku,
                            name: nameEl ? nameEl.textContent.trim() : '',
                            price: priceEl ? parseFloat(priceEl.textContent) : 0,
                            image: imgEl ? (imgEl.getAttribute('data-lazy-img') || imgEl.src) : ''
                        });
                    });
                    
                    return products;
                }''')
                
                if not items:
                    break
                
                products.extend(items)
                print(f"  第 {page_num} 页: {len(items)} 个商品")
                
                time.sleep(random.uniform(1, 2))
                
            except Exception as e:
                print(f"  第 {page_num} 页失败: {e}")
                break
        
        return products
    
    def compare_shops(self, shop_ids: List[str]) -> List[Dict]:
        """
        对比多个店铺
        
        Args:
            shop_ids: 店铺ID列表
            
        Returns:
            对比数据
        """
        shops_data = []
        
        for shop_id in shop_ids:
            print(f"\n分析店铺: {shop_id}")
            shop = self.crawl_shop(shop_id)
            if shop:
                shops_data.append(shop.to_dict())
        
        return shops_data


# ============================================================
# 用于测试
# ============================================================

if __name__ == '__main__':
    print("店铺分析爬虫模块")
    print("请通过 jd_spider_pro.py 使用此模块")
