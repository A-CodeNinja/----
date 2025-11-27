#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东商品详情页爬虫 - 获取完整商品数据

这个爬虫进入商品详情页，抓取完整的商品信息：
- 基础信息：标题、品牌、分类
- 价格信息：当前价、原价、促销、优惠券
- 销售数据：评论数、好评率、销量排名
- 店铺信息：店铺名、评分、粉丝数
- 规格参数：所有商品属性
- 评论概况：评分分布、热门标签
"""

import os
import sys
import json
import time
import random
import re
from typing import Dict, List, Optional, Any
from datetime import datetime

# 添加项目根目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from jd_crawler.models.product import (
    ProductData, PriceInfo, SalesInfo, ShopInfo, 
    CategoryInfo, ProductSpec, ProductImage, 
    CommentSummary, LogisticsInfo, SkuVariant
)


class ProductDetailSpider:
    """
    商品详情页爬虫
    需要传入已连接的 Playwright page 对象
    """
    
    def __init__(self, page):
        """
        初始化爬虫
        
        Args:
            page: Playwright page 对象（已登录的浏览器页面）
        """
        self.page = page
        self.current_sku = None
    
    def crawl_product(self, sku: str) -> Optional[ProductData]:
        """
        爬取单个商品的完整信息
        
        Args:
            sku: 商品SKU
            
        Returns:
            ProductData 对象，失败返回 None
        """
        self.current_sku = sku
        url = f'https://item.jd.com/{sku}.html'
        
        try:
            # 访问商品页
            self.page.goto(url, timeout=30000)
            time.sleep(random.uniform(2, 4))
            
            # 检查页面是否正常
            if not self._check_page_valid():
                print(f"  ⚠️ 商品页面无效: {sku}")
                return None
            
            # 滚动页面加载更多内容
            self._scroll_page()
            
            # 创建商品数据对象
            product = ProductData(
                sku=sku,
                url=url,
                mobile_url=f'https://item.m.jd.com/product/{sku}.html',
                crawl_time=datetime.now().isoformat(),
                data_source='detail'
            )
            
            # 获取各模块数据
            self._extract_basic_info(product)
            self._extract_price_info(product)
            self._extract_category_info(product)
            self._extract_shop_info(product)
            self._extract_sales_info(product)
            self._extract_specs(product)
            self._extract_images(product)
            self._extract_variants(product)
            self._extract_service_tags(product)
            
            return product
            
        except Exception as e:
            print(f"  ❌ 爬取失败 {sku}: {e}")
            return None
    
    def _check_page_valid(self) -> bool:
        """检查页面是否有效"""
        try:
            # 检查是否是商品详情页
            if 'item.jd.com' not in self.page.url:
                return False
            
            # 检查商品是否存在（下架提示）
            if self.page.locator('.itemover-tip').count() > 0:
                return False
            
            # 检查是否有商品名称（多种选择器）
            name_selectors = [
                '.sku-name',
                '.itemInfo-wrap .sku-name',
                '.product-intro .sku-name',
                '[class*="SkuName"]',
                'h1'
            ]
            for selector in name_selectors:
                if self.page.locator(selector).count() > 0:
                    return True
            
            # 如果都没有，检查是否有价格（最后的验证）
            if self.page.locator('.p-price, [class*="price"]').count() > 0:
                return True
                
            return False
            
        except:
            return False
    
    def _scroll_page(self):
        """滚动页面加载更多内容"""
        try:
            # 滚动几次加载懒加载内容
            for i in range(5):
                self.page.evaluate(f'window.scrollTo(0, {i * 800})')
                time.sleep(0.3)
            
            # 滚回顶部
            self.page.evaluate('window.scrollTo(0, 0)')
            time.sleep(0.5)
        except:
            pass
    
    def _extract_basic_info(self, product: ProductData):
        """提取基础信息"""
        try:
            # 商品名称
            name_el = self.page.locator('.sku-name')
            if name_el.count() > 0:
                product.name = name_el.first.inner_text().strip()
            
            # 品牌（从面包屑或参数中获取）
            brand_el = self.page.locator('#parameter-brand li[title]')
            if brand_el.count() > 0:
                product.brand = brand_el.first.get_attribute('title') or ''
            
            # SPU
            spu_script = self.page.evaluate('''() => {
                if (window.pageConfig && window.pageConfig.product) {
                    return window.pageConfig.product.spuid || '';
                }
                return '';
            }''')
            product.spu = str(spu_script)
            
        except Exception as e:
            print(f"    提取基础信息出错: {e}")
    
    def _extract_price_info(self, product: ProductData):
        """提取价格信息"""
        try:
            price_info = self.page.evaluate('''() => {
                const result = {
                    current: 0,
                    original: 0,
                    plus: 0,
                    coupon: '',
                    promotion: []
                };
                
                // 当前价格
                const priceEl = document.querySelector('.p-price .price, .price-box .p-price .price');
                if (priceEl) {
                    result.current = parseFloat(priceEl.textContent.replace(/[^0-9.]/g, '')) || 0;
                }
                
                // 原价/划线价
                const origEl = document.querySelector('.p-price-s, .p-price .p-cost, .price-box .p-sku-price del');
                if (origEl) {
                    result.original = parseFloat(origEl.textContent.replace(/[^0-9.]/g, '')) || 0;
                }
                
                // PLUS价
                const plusEl = document.querySelector('.p-price-plus .price');
                if (plusEl) {
                    result.plus = parseFloat(plusEl.textContent.replace(/[^0-9.]/g, '')) || 0;
                }
                
                // 优惠券
                const couponEls = document.querySelectorAll('.quan-item, .J-open-tb .quan');
                couponEls.forEach(el => {
                    const text = el.textContent.trim();
                    if (text) result.coupon += text + '; ';
                });
                
                // 促销信息
                const promoEls = document.querySelectorAll('.p-promotion .p-tag, .prom-item, .J-prom-item');
                promoEls.forEach(el => {
                    const text = el.textContent.trim();
                    if (text && text.length < 50) result.promotion.push(text);
                });
                
                // 满减
                const fullRedEls = document.querySelectorAll('.quan-grid, .J-man-jian');
                fullRedEls.forEach(el => {
                    const text = el.textContent.trim();
                    if (text && text.includes('满')) result.promotion.push(text);
                });
                
                return result;
            }''')
            
            product.price.current_price = price_info.get('current', 0)
            product.price.original_price = price_info.get('original', 0)
            product.price.plus_price = price_info.get('plus', 0)
            product.price.coupon_info = price_info.get('coupon', '').strip('; ')
            product.price.has_coupon = bool(product.price.coupon_info)
            product.price.promotion_tags = price_info.get('promotion', [])
            
            # 计算折扣率
            if product.price.original_price > 0 and product.price.current_price > 0:
                product.price.discount_rate = round(
                    product.price.current_price / product.price.original_price * 100, 1
                )
            
        except Exception as e:
            print(f"    提取价格信息出错: {e}")
    
    def _extract_category_info(self, product: ProductData):
        """提取分类信息"""
        try:
            cat_info = self.page.evaluate('''() => {
                const result = {
                    breadcrumb: '',
                    cats: []
                };
                
                // 面包屑导航
                const crumbEls = document.querySelectorAll('.crumb-wrap .crumb .item a');
                crumbEls.forEach(el => {
                    const text = el.textContent.trim();
                    if (text && text !== '京东' && text !== '>') {
                        result.cats.push(text);
                    }
                });
                
                result.breadcrumb = result.cats.join(' > ');
                
                // 从页面变量获取分类ID
                if (window.pageConfig && window.pageConfig.product) {
                    const p = window.pageConfig.product;
                    result.cat1Id = p.cat ? p.cat[0] : '';
                    result.cat2Id = p.cat ? p.cat[1] : '';
                    result.cat3Id = p.cat ? p.cat[2] : '';
                }
                
                return result;
            }''')
            
            cats = cat_info.get('cats', [])
            product.category.cat1_name = cats[0] if len(cats) > 0 else ''
            product.category.cat2_name = cats[1] if len(cats) > 1 else ''
            product.category.cat3_name = cats[2] if len(cats) > 2 else ''
            product.category.breadcrumb = cat_info.get('breadcrumb', '')
            product.category.cat1_id = str(cat_info.get('cat1Id', ''))
            product.category.cat2_id = str(cat_info.get('cat2Id', ''))
            product.category.cat3_id = str(cat_info.get('cat3Id', ''))
            
        except Exception as e:
            print(f"    提取分类信息出错: {e}")
    
    def _extract_shop_info(self, product: ProductData):
        """提取店铺信息"""
        try:
            shop_info = self.page.evaluate('''() => {
                const result = {
                    name: '',
                    type: '',
                    isSelf: false,
                    id: '',
                    url: '',
                    scoreService: 0,
                    scoreDelivery: 0,
                    scoreProduct: 0,
                    followers: 0,
                    vsService: '',
                    vsDelivery: '',
                    vsProduct: ''
                };
                
                // 店铺名称
                const shopNameEl = document.querySelector('.J-hove-wrap .name a, .shopName a, .J-data-shop a');
                if (shopNameEl) {
                    result.name = shopNameEl.textContent.trim();
                    result.url = shopNameEl.href || '';
                }
                
                // 判断是否自营
                const selfEl = document.querySelector('.u-jd, .jd-self-icon, .self-icon, [class*="self"]');
                result.isSelf = selfEl !== null || result.name.includes('自营');
                
                // 店铺类型
                if (result.isSelf) {
                    result.type = '京东自营';
                } else if (result.name.includes('旗舰店')) {
                    result.type = '品牌旗舰店';
                } else if (result.name.includes('专营店')) {
                    result.type = '专营店';
                } else if (result.name.includes('专卖店')) {
                    result.type = '专卖店';
                } else {
                    result.type = 'POP店铺';
                }
                
                // 店铺评分
                const scoreEls = document.querySelectorAll('.score-count span, .shopJos .item span.count');
                if (scoreEls.length >= 3) {
                    result.scoreService = parseFloat(scoreEls[0].textContent) || 0;
                    result.scoreDelivery = parseFloat(scoreEls[1].textContent) || 0;
                    result.scoreProduct = parseFloat(scoreEls[2].textContent) || 0;
                }
                
                // 与行业对比
                const vsEls = document.querySelectorAll('.shopJos .item');
                vsEls.forEach(el => {
                    const text = el.textContent;
                    const isHigh = el.querySelector('.red, .high') !== null;
                    const isLow = el.querySelector('.green, .low') !== null;
                    const vs = isHigh ? '高于行业' : (isLow ? '低于行业' : '持平');
                    
                    if (text.includes('服务')) result.vsService = vs;
                    if (text.includes('物流')) result.vsDelivery = vs;
                    if (text.includes('商品')) result.vsProduct = vs;
                });
                
                // 关注人数
                const followEl = document.querySelector('.J-follow-count, .follow-count');
                if (followEl) {
                    const text = followEl.textContent;
                    result.followers = parseInt(text.replace(/[^0-9]/g, '')) || 0;
                    if (text.includes('万')) result.followers *= 10000;
                }
                
                // 店铺ID (从URL提取)
                if (result.url) {
                    const match = result.url.match(/\/(\d+)\.html/) || result.url.match(/venderId=(\d+)/);
                    if (match) result.id = match[1];
                }
                
                return result;
            }''')
            
            product.shop.shop_name = shop_info.get('name', '')
            product.shop.shop_type = shop_info.get('type', '')
            product.shop.is_self_operated = shop_info.get('isSelf', False)
            product.shop.shop_id = shop_info.get('id', '')
            product.shop.shop_url = shop_info.get('url', '')
            product.shop.score_service = shop_info.get('scoreService', 0)
            product.shop.score_delivery = shop_info.get('scoreDelivery', 0)
            product.shop.score_product = shop_info.get('scoreProduct', 0)
            product.shop.vs_industry_service = shop_info.get('vsService', '')
            product.shop.vs_industry_delivery = shop_info.get('vsDelivery', '')
            product.shop.vs_industry_product = shop_info.get('vsProduct', '')
            product.shop.follower_count = shop_info.get('followers', 0)
            
            # 计算综合评分
            scores = [
                product.shop.score_service,
                product.shop.score_delivery,
                product.shop.score_product
            ]
            valid_scores = [s for s in scores if s > 0]
            if valid_scores:
                product.shop.score_overall = round(sum(valid_scores) / len(valid_scores), 2)
            
        except Exception as e:
            print(f"    提取店铺信息出错: {e}")
    
    def _extract_sales_info(self, product: ProductData):
        """提取销售数据（评论数、好评率等）"""
        try:
            # 点击评论Tab加载评论数据（使用Playwright选择器）
            try:
                # 尝试多种选择器找到评论标签
                for selector in ['#detail .tab-main-item >> text=评价', '.tab-main-item >> text=评价', 'text=商品评价']:
                    try:
                        tab = self.page.locator(selector)
                        if tab.count() > 0:
                            tab.first.click()
                            time.sleep(1.5)
                            break
                    except:
                        continue
            except:
                pass
            
            sales_info = self.page.evaluate('''() => {
                const result = {
                    commentCount: 0,
                    goodRate: 0,
                    goodCount: 0,
                    mediumCount: 0,
                    badCount: 0,
                    imageCount: 0,
                    videoCount: 0,
                    afterCount: 0,
                    hotTags: []
                };
                
                // 评论总数 - 多种选择器
                const countSelectors = ['.comment-count a', '.comment-percent .count', '.J-comm-count', '[class*="commentCount"]'];
                for (const sel of countSelectors) {
                    const el = document.querySelector(sel);
                    if (el) {
                        const text = el.textContent;
                        const match = text.match(/(\\d+[\\d万\\+]*)/);
                        if (match) {
                            let count = match[1].replace('+', '');
                            if (count.includes('万')) {
                                count = parseFloat(count) * 10000;
                            }
                            result.commentCount = parseInt(count) || 0;
                            break;
                        }
                    }
                }
                
                // 好评度
                const rateEl = document.querySelector('.percent-con, .comment-percent .percent-num, .good-rate, [class*="goodRate"]');
                if (rateEl) {
                    const match = rateEl.textContent.match(/(\\d+\\.?\\d*)/);
                    if (match) {
                        result.goodRate = parseFloat(match[1]);
                    }
                }
                
                // 评论分类统计
                const commentTabs = document.querySelectorAll('.filter-list .filter-item, .comment-tabs li, [class*="commentTab"]');
                commentTabs.forEach(tab => {
                    const text = tab.textContent;
                    const match = text.match(/\\((\\d+[\\d万\\+]*)\\)/);
                    if (match) {
                        let count = match[1].replace('+', '');
                        if (count.includes('万')) count = parseFloat(count) * 10000;
                        count = parseInt(count);
                        
                        if (text.includes('好评')) result.goodCount = count;
                        if (text.includes('中评')) result.mediumCount = count;
                        if (text.includes('差评')) result.badCount = count;
                        if (text.includes('晒图') || text.includes('有图')) result.imageCount = count;
                        if (text.includes('视频')) result.videoCount = count;
                        if (text.includes('追评') || text.includes('追加')) result.afterCount = count;
                    }
                });
                
                // 热门标签
                const tagEls = document.querySelectorAll('.comment-tags .tag, .tag-list .tag-item, .comment-tag');
                tagEls.forEach(el => {
                    const text = el.textContent.trim().replace(/\\(\\d+\\)/, '').trim();
                    if (text && text.length < 20) result.hotTags.push(text);
                });
                
                return result;
            }''')
            
            product.sales.comment_count = sales_info.get('commentCount', 0)
            product.sales.good_rate = sales_info.get('goodRate', 0)
            product.sales.good_count = sales_info.get('goodCount', 0)
            product.sales.medium_count = sales_info.get('mediumCount', 0)
            product.sales.bad_count = sales_info.get('badCount', 0)
            product.sales.image_count = sales_info.get('imageCount', 0)
            product.sales.video_count = sales_info.get('videoCount', 0)
            product.sales.after_count = sales_info.get('afterCount', 0)
            product.sales.hot_tags = sales_info.get('hotTags', [])[:10]  # 最多10个标签
            
        except Exception as e:
            print(f"    提取销售数据出错: {e}")
    
    def _extract_specs(self, product: ProductData):
        """提取规格参数"""
        try:
            specs = self.page.evaluate('''() => {
                const result = {
                    brand: '',
                    model: '',
                    weight: '',
                    origin: '',
                    warranty: '',
                    all: {}
                };
                
                // 规格参数列表
                const specEls = document.querySelectorAll('.Ptable-item dl, .p-parameter-list li, #detail .Ptable dt, .product-parameter li');
                specEls.forEach(el => {
                    const dt = el.querySelector('dt, .name') || el;
                    const dd = el.querySelector('dd, .value');
                    
                    let key = '', value = '';
                    
                    if (dd) {
                        key = dt.textContent.trim().replace('：', '').replace(':', '');
                        value = dd.textContent.trim();
                    } else {
                        // li格式: "品牌：Apple"
                        const text = el.textContent;
                        const parts = text.split(/[：:]/);
                        if (parts.length >= 2) {
                            key = parts[0].trim();
                            value = parts.slice(1).join('：').trim();
                        }
                    }
                    
                    if (key && value) {
                        result.all[key] = value;
                        
                        // 识别特定字段
                        if (key.includes('品牌')) result.brand = value;
                        if (key.includes('型号')) result.model = value;
                        if (key.includes('重量') || key.includes('净重')) result.weight = value;
                        if (key.includes('产地') || key.includes('产区')) result.origin = value;
                        if (key.includes('保修') || key.includes('质保')) result.warranty = value;
                    }
                });
                
                // 从品牌参数区域获取
                const brandParamEl = document.querySelector('#parameter-brand li[title]');
                if (brandParamEl && !result.brand) {
                    result.brand = brandParamEl.getAttribute('title');
                }
                
                return result;
            }''')
            
            product.spec.brand = specs.get('brand', '')
            product.spec.model = specs.get('model', '')
            product.spec.weight = specs.get('weight', '')
            product.spec.origin = specs.get('origin', '')
            product.spec.warranty = specs.get('warranty', '')
            product.spec.specs = specs.get('all', {})
            
            # 如果主模型品牌为空，用规格中的品牌
            if not product.brand and product.spec.brand:
                product.brand = product.spec.brand
                
        except Exception as e:
            print(f"    提取规格参数出错: {e}")
    
    def _extract_images(self, product: ProductData):
        """提取商品图片"""
        try:
            images = self.page.evaluate('''() => {
                const result = {
                    main: [],
                    detail: [],
                    video: ''
                };
                
                // 主图
                const mainImgs = document.querySelectorAll('#spec-list img, .lh-photowrap img, .img-thumb img');
                mainImgs.forEach(img => {
                    let src = img.getAttribute('data-origin') || img.getAttribute('data-url') || img.src;
                    if (src) {
                        // 获取大图
                        src = src.replace(/s\d+x\d+_/, 's800x800_').replace('/n5/', '/n1/');
                        if (src.startsWith('//')) src = 'https:' + src;
                        if (!result.main.includes(src)) result.main.push(src);
                    }
                });
                
                // 商品视频
                const videoEl = document.querySelector('.video-wrap video source, .J-video source, [data-video-url]');
                if (videoEl) {
                    result.video = videoEl.src || videoEl.getAttribute('data-video-url') || '';
                }
                
                return result;
            }''')
            
            product.images.main_images = images.get('main', [])[:10]
            product.images.video_url = images.get('video', '')
            
        except Exception as e:
            print(f"    提取图片出错: {e}")
    
    def _extract_variants(self, product: ProductData):
        """提取SKU变体（颜色、规格）"""
        try:
            variants = self.page.evaluate('''() => {
                const result = [];
                
                // 颜色选择
                const colorEls = document.querySelectorAll('#choose-attr-1 .item, .sku-color .item');
                colorEls.forEach(el => {
                    const sku = el.getAttribute('data-sku') || '';
                    const name = el.getAttribute('title') || el.textContent.trim();
                    const img = el.querySelector('img');
                    const imgSrc = img ? (img.getAttribute('data-origin') || img.src) : '';
                    const isSelected = el.classList.contains('selected') || el.classList.contains('active');
                    
                    if (name) {
                        result.push({
                            sku: sku,
                            name: name,
                            image: imgSrc,
                            isCurrent: isSelected,
                            type: '颜色'
                        });
                    }
                });
                
                // 版本/规格选择
                const specEls = document.querySelectorAll('#choose-attr-2 .item, .sku-size .item');
                specEls.forEach(el => {
                    const sku = el.getAttribute('data-sku') || '';
                    const name = el.getAttribute('title') || el.textContent.trim();
                    const isSelected = el.classList.contains('selected') || el.classList.contains('active');
                    
                    if (name) {
                        result.push({
                            sku: sku,
                            name: name,
                            isCurrent: isSelected,
                            type: '规格'
                        });
                    }
                });
                
                return result;
            }''')
            
            for v in variants:
                variant = SkuVariant(
                    sku_id=v.get('sku', ''),
                    name=v.get('name', ''),
                    image=v.get('image', ''),
                    is_current=v.get('isCurrent', False)
                )
                product.variants.append(variant)
                
        except Exception as e:
            print(f"    提取变体出错: {e}")
    
    def _extract_service_tags(self, product: ProductData):
        """提取服务标签（自营、7天退货等）"""
        try:
            tags = self.page.evaluate('''() => {
                const result = {
                    isJdLogistics: false,
                    is7dayReturn: false,
                    isAuthentic: false,
                    stockStatus: '',
                    status: ''
                };
                
                // 京东物流
                const jdLogisticsEl = document.querySelector('.u-jd, .jdshop, [class*="jd-icon"], [class*="self"]');
                result.isJdLogistics = jdLogisticsEl !== null;
                
                // 7天无理由 - 遍历所有policy-item检查文本
                const policyItems = document.querySelectorAll('.policy-item, [class*="policy"], [class*="service"]');
                policyItems.forEach(el => {
                    const text = el.textContent || '';
                    if (text.includes('7天') || text.includes('七天')) {
                        result.is7dayReturn = true;
                    }
                    if (text.includes('正品') || text.includes('保障')) {
                        result.isAuthentic = true;
                    }
                });
                
                // 库存状态
                const stockEl = document.querySelector('#store-prompt, .stock-info, .J-stock, [class*="stock"]');
                if (stockEl) {
                    const text = stockEl.textContent.trim();
                    if (text.includes('无货') || text.includes('缺货')) {
                        result.stockStatus = '无货';
                        result.status = '缺货';
                    } else if (text.includes('有货') || text.includes('现货')) {
                        result.stockStatus = '有货';
                        result.status = '在售';
                    } else {
                        result.stockStatus = text;
                        result.status = '在售';
                    }
                }
                
                return result;
            }''')
            
            product.is_jd_logistics = tags.get('isJdLogistics', False)
            product.is_7day_return = tags.get('is7dayReturn', False)
            product.is_authentic = tags.get('isAuthentic', False)
            product.stock_status = tags.get('stockStatus', '')
            product.status = tags.get('status', '在售')
            
        except Exception as e:
            print(f"    提取服务标签出错: {e}")
    
    def batch_crawl(self, skus: List[str], callback=None) -> List[ProductData]:
        """
        批量爬取商品详情
        
        Args:
            skus: SKU列表
            callback: 每完成一个商品的回调函数 callback(product, index, total)
            
        Returns:
            ProductData 列表
        """
        results = []
        total = len(skus)
        
        for i, sku in enumerate(skus):
            print(f"\n[{i+1}/{total}] 爬取 SKU: {sku}")
            
            product = self.crawl_product(sku)
            
            if product:
                results.append(product)
                print(f"  ✅ {product.name[:30]}... 价格:{product.price.current_price} 评论:{product.sales.comment_count}")
                
                if callback:
                    callback(product, i, total)
            else:
                print(f"  ❌ 失败")
            
            # 随机延迟
            if i < total - 1:
                delay = random.uniform(3, 6)
                time.sleep(delay)
        
        return results


# ============================================================
# 用于测试
# ============================================================

if __name__ == '__main__':
    print("商品详情爬虫模块")
    print("请通过 jd_spider_pro.py 使用此模块")
