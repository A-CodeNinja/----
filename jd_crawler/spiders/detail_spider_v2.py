#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东商品详情页爬虫 v2.0 - 基于实际页面结构优化

根据实际页面 HTML 结构重新设计的爬虫，支持：
- 新版京东商品详情页
- POP店铺和自营店铺
- 完整的价格、评论、店铺信息提取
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


class ProductDetailSpiderV2:
    """
    商品详情页爬虫 v2.0
    基于实际页面结构优化
    
    特性：
    - 通过网络拦截捕获 API 响应获取规格参数
    - 支持 POP 店铺和自营店铺
    - 完整的价格、评论、店铺信息提取
    """
    
    def __init__(self, page=None, context=None):
        """
        初始化爬虫
        
        Args:
            page: Playwright page 对象（已登录的浏览器页面）
            context: Playwright browser context（用于创建可拦截的新页面）
        """
        self.page = page
        self.context = context
        self.current_sku = None
        self._captured_ware_business = None  # 存储拦截到的 API 数据
    
    def _handle_response(self, response):
        """处理网络响应，拦截 wareBusiness API"""
        url = response.url
        if 'pc_detailpage_wareBusiness' in url or 'wareBusiness' in url:
            try:
                self._captured_ware_business = response.json()
            except:
                pass
    
    def crawl_product(self, sku: str) -> Optional[ProductData]:
        """
        爬取单个商品的完整信息
        
        Args:
            sku: 商品SKU
            
        Returns:
            ProductData 对象，失败返回 None
        """
        self.current_sku = sku
        self._captured_ware_business = None  # 重置拦截数据
        url = f'https://item.jd.com/{sku}.html'
        
        # 决定使用哪个 page
        use_new_page = False
        work_page = self.page
        
        try:
            # 如果有 context，创建新页面以便设置拦截
            if self.context:
                work_page = self.context.new_page()
                work_page.on('response', self._handle_response)
                use_new_page = True
            
            # 访问商品页（使用 networkidle 确保 API 请求完成）
            work_page.goto(url, timeout=60000, wait_until='networkidle')
            time.sleep(random.uniform(1, 2))
            
            # 检查页面是否正常
            self.page = work_page  # 临时设置以便其他方法使用
            if not self._check_page_valid():
                print(f"  ⚠️ 商品页面无效: {sku}")
                if use_new_page:
                    work_page.close()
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
            
            # 使用新版提取逻辑
            self._extract_all_info(product)
            
            # 从拦截到的 API 数据提取规格参数
            if self._captured_ware_business:
                self._parse_ware_business_data(product, self._captured_ware_business)
            else:
                # 备用：尝试主动调用 API
                self._fetch_ware_business_api(product)
            
            # 如果店铺名仍为空，通过店铺ID获取
            if not product.shop.shop_name and product.shop.shop_id:
                self._fetch_shop_name_by_id(product)
            
            # 如果仍然没有店铺名，检查是否为自营商品
            if not product.shop.shop_name:
                if product.shop.is_self_operated:
                    product.shop.shop_name = '京东自营'
                    product.shop.shop_type = '京东自营'
                else:
                    # 尝试从品牌推断
                    if product.brand:
                        product.shop.shop_name = f'{product.brand}官方'
            
            # 关闭新创建的页面
            if use_new_page:
                work_page.close()
            
            return product
            
        except Exception as e:
            print(f"  ❌ 爬取失败 {sku}: {e}")
            import traceback
            traceback.print_exc()
            if use_new_page and work_page:
                try:
                    work_page.close()
                except:
                    pass
            return None
    
    def _check_page_valid(self) -> bool:
        """检查页面是否有效"""
        try:
            # 检查URL
            if 'item.jd.com' not in self.page.url:
                return False
            
            # 检查是否下架
            page_text = self.page.content()
            if '该商品已下柜' in page_text or '商品已下架' in page_text:
                return False
            
            return True
        except:
            return False
    
    def _scroll_page(self):
        """滚动页面加载懒加载内容"""
        try:
            for i in range(6):
                self.page.evaluate(f'window.scrollTo(0, {i * 600})')
                time.sleep(0.4)
            self.page.evaluate('window.scrollTo(0, 0)')
            time.sleep(0.5)
        except:
            pass
    
    def _extract_all_info(self, product: ProductData):
        """一次性提取所有信息（减少JS执行次数）"""
        
        # 大型JS提取脚本 - 一次获取所有数据
        all_data = self.page.evaluate(r'''() => {
            const data = {
                // 基础信息
                name: '',
                brand: '',
                
                // 价格
                price: 0,
                originalPrice: 0,
                plusPrice: 0,
                priceText: '',
                
                // 评论
                commentCount: 0,
                commentCountText: '',
                goodRate: 0,
                goodRateText: '',
                commentTags: [],
                
                // 店铺
                shopName: '',
                shopId: '',
                shopUrl: '',
                isSelfOperated: false,
                shopScores: [],
                
                // 分类
                categories: [],
                
                // 服务
                services: [],
                
                // 规格参数
                specs: {},
                
                // 图片
                images: [],
                
                // SKU变体
                skuVariants: [],
                
                // 页面配置（优先数据源）
                pageConfig: null,
                venderId: ''
            };
            
            try {
                // ==================== 优先从 pageConfig 获取（最可靠的数据源）====================
                if (window.pageConfig && window.pageConfig.product) {
                    const p = window.pageConfig.product;
                    data.pageConfig = {
                        skuid: p.skuid,
                        name: p.name,
                        brand: p.brand,
                        shopId: p.shopId,
                        venderId: p.venderId,
                        cat: p.cat,
                        skuMark: p.skuMark,
                        brandId: p.brandId
                    };
                    // 直接使用 pageConfig 的数据（这是最可靠的）
                    data.name = p.name || '';
                    data.venderId = p.venderId || p.shopId || '';
                    data.shopId = p.shopId || p.venderId || '';
                    
                    // 品牌可能是数字ID，需要特殊处理
                    if (p.brand && typeof p.brand === 'string' && p.brand.length > 0 && !/^\d+$/.test(p.brand)) {
                        data.brand = p.brand;
                    }
                }
                
                // ==================== 商品名称（备用）====================
                if (!data.name) {
                    const nameSelectors = [
                        '.sku-name',
                        '.itemInfo-wrap .sku-name',
                        '.product-intro .sku-name',
                        '.p-name',
                        '.item-name',
                        'h1.name',
                        '.title-text'
                    ];
                    for (const sel of nameSelectors) {
                        const el = document.querySelector(sel);
                        if (el && el.textContent.trim().length > 5) {
                            data.name = el.textContent.trim();
                            break;
                        }
                    }
                }
                
                // ==================== 价格 ====================
                // 当前价格 - 多种格式
                const priceSelectors = [
                    '.p-price .price',
                    '.p-price strong',
                    '.p-price i',
                    '.price-box .p-price',
                    '[class*="Price"] span',
                    '.jd-price',
                    '.summary-price-wrap .price'
                ];
                for (const sel of priceSelectors) {
                    const el = document.querySelector(sel);
                    if (el) {
                        const text = el.textContent.trim();
                        const match = text.match(/[\d.]+/);
                        if (match) {
                            data.price = parseFloat(match[0]);
                            data.priceText = text;
                            break;
                        }
                    }
                }
                
                // 原价
                const origPriceEl = document.querySelector('.p-price del, .p-price-s, .price-origin');
                if (origPriceEl) {
                    const match = origPriceEl.textContent.match(/[\d.]+/);
                    if (match) data.originalPrice = parseFloat(match[0]);
                }
                
                // ==================== 评论数据 ====================
                // 从"买家评价"标签获取
                const commentTabSelectors = [
                    '#detail .tab-main-item',
                    '.tab-content-item',
                    '.comment-count',
                    '.J-comm-wrap .count'
                ];
                
                // 遍历所有可能包含评论数的元素
                const allElements = document.querySelectorAll('*');
                for (const el of allElements) {
                    const text = el.textContent || '';
                    
                    // 匹配 "买家评价(2000+)" 或 "累计评价 2000+"
                    const countMatch = text.match(/评价[^\d]*(\d+[\d万\+]*)/);
                    if (countMatch && !data.commentCountText) {
                        data.commentCountText = countMatch[1];
                        let count = countMatch[1].replace('+', '');
                        if (count.includes('万')) {
                            count = parseFloat(count) * 10000;
                        }
                        data.commentCount = parseInt(count) || 0;
                    }
                    
                    // 匹配好评率 "97%"
                    const rateMatch = text.match(/(\d+\.?\d*)%.*?买家/);
                    if (rateMatch && !data.goodRateText) {
                        data.goodRate = parseFloat(rateMatch[1]);
                        data.goodRateText = rateMatch[0];
                    }
                }
                
                // 评论标签（如 "买用性强 17"）
                const tagEls = document.querySelectorAll('.comment-tag, .tag-item, [class*="commentTag"]');
                tagEls.forEach(el => {
                    const text = el.textContent.trim();
                    if (text && text.length < 20) {
                        data.commentTags.push(text);
                    }
                });
                
                // ==================== 店铺信息（优化：直接找 mall.jd.com 链接）====================
                // 最可靠的方式：查找所有指向 mall.jd.com 的链接
                const mallLinks = document.querySelectorAll('a[href*="mall.jd.com/index-"]');
                for (const link of mallLinks) {
                    const text = link.textContent.trim();
                    // 店铺名通常2-30字符，排除"进店逛逛"等按钮文字
                    if (text.length >= 2 && text.length <= 30 && 
                        !text.includes('进店') && !text.includes('逛逛') && !text.includes('更多')) {
                        data.shopName = text;
                        data.shopUrl = link.href;
                        const idMatch = link.href.match(/index-(\d+)\.html/);
                        if (idMatch) data.shopId = idMatch[1];
                        break;
                    }
                }
                
                // 备用：从 pageConfig 获取店铺ID
                if (!data.shopId && data.pageConfig) {
                    data.shopId = String(data.pageConfig.shopId || data.pageConfig.venderId || '');
                }
                
                // 是否自营
                const selfOpEl = document.querySelector('.u-jd, .self-icon, [class*="self-operated"], .self-support, .jd-self');
                data.isSelfOperated = selfOpEl !== null || 
                    (data.shopName && (data.shopName.includes('自营') || data.shopName.includes('京东')));
                
                // 店铺评分
                document.querySelectorAll('.score-item em, .shopJos .item em, .shop-score em, .grade em').forEach(el => {
                    const score = parseFloat(el.textContent);
                    if (!isNaN(score) && score > 0 && score < 10) data.shopScores.push(score);
                });
                
                // ==================== 分类面包屑 ====================
                const crumbEls = document.querySelectorAll('.crumb-wrap .crumb .item a, .breadcrumb a');
                crumbEls.forEach(el => {
                    const text = el.textContent.trim();
                    if (text && text !== '>' && text.length < 30) {
                        data.categories.push(text);
                    }
                });
                
                // ==================== 服务标签 ====================
                const serviceEls = document.querySelectorAll('.p-service-item, .service-item, [class*="service"]');
                serviceEls.forEach(el => {
                    const text = el.textContent.trim();
                    if (text && text.length < 50) {
                        data.services.push(text);
                    }
                });
                
                // ==================== 规格参数 ====================
                // 方式1：表格形式 (Ptable)
                document.querySelectorAll('.Ptable-item dl').forEach(dl => {
                    const dt = dl.querySelector('dt');
                    const dd = dl.querySelector('dd');
                    if (dt && dd) {
                        const key = dt.textContent.trim().replace(/[：:]/g, '');
                        const value = dd.textContent.trim();
                        if (key && value && key.length < 20) data.specs[key] = value;
                    }
                });
                
                // 方式2：列表形式 (p-parameter-list)
                document.querySelectorAll('.p-parameter-list li, #parameter-brand li, .parameter2 li').forEach(li => {
                    const title = li.getAttribute('title');
                    const text = li.textContent.trim();
                    if (title) {
                        const key = text.split(/[：:]/)[0].trim();
                        if (key && key.length < 20) data.specs[key] = title;
                    } else {
                        const parts = text.split(/[：:]/);
                        if (parts.length >= 2) {
                            const key = parts[0].trim();
                            const value = parts.slice(1).join('：').trim();
                            if (key && value && key.length < 20) data.specs[key] = value;
                        }
                    }
                });
                
                // 方式3：详情页底部参数
                document.querySelectorAll('#detail .p-parameter li, .detail-list li').forEach(li => {
                    const text = li.textContent.trim();
                    const parts = text.split(/[：:]/);
                    if (parts.length >= 2) {
                        const key = parts[0].trim();
                        const value = parts.slice(1).join('：').trim();
                        if (key && value && key.length < 20 && !data.specs[key]) {
                            data.specs[key] = value;
                        }
                    }
                });
                
                // 从品牌参数获取
                const brandParam = document.querySelector('#parameter-brand li');
                if (brandParam) {
                    const brandTitle = brandParam.getAttribute('title');
                    if (brandTitle) {
                        data.brand = brandTitle;
                    } else {
                        const brandText = brandParam.textContent.trim();
                        const match = brandText.match(/品牌[：:]\s*(.+)/);
                        if (match) data.brand = match[1].trim();
                    }
                }
                
                // ==================== 商品图片 ====================
                const imgEls = document.querySelectorAll('#spec-list img, .lh-photowrap img, .img-thumb img');
                imgEls.forEach(img => {
                    let src = img.getAttribute('data-origin') || img.getAttribute('data-url') || 
                              img.getAttribute('data-lazy-img') || img.src;
                    if (src) {
                        // 转换为大图
                        src = src.replace(/s\d+x\d+_/, 's800x800_').replace('/n5/', '/n1/');
                        if (src.startsWith('//')) src = 'https:' + src;
                        if (!data.images.includes(src) && src.includes('jfs')) {
                            data.images.push(src);
                        }
                    }
                });
                
                // ==================== SKU变体 ====================
                // 颜色
                document.querySelectorAll('#choose-attr-1 .item, .sku-color .item').forEach(el => {
                    const sku = el.getAttribute('data-sku');
                    const name = el.getAttribute('title') || el.textContent.trim();
                    if (name && name.length < 50 && name.length > 1) {
                        data.skuVariants.push({ sku: sku || '', name: name, type: 'color' });
                    }
                });
                
                // 规格/尺寸
                document.querySelectorAll('#choose-attr-2 .item, .sku-size .item').forEach(el => {
                    const sku = el.getAttribute('data-sku');
                    const name = el.getAttribute('title') || el.textContent.trim();
                    if (name && name.length < 50 && name.length > 1) {
                        data.skuVariants.push({ sku: sku || '', name: name, type: 'size' });
                    }
                });
                
            } catch (e) {
                data.error = e.message;
            }
            
            return data;
        }''')
        
        # 填充 ProductData 对象
        self._fill_product_data(product, all_data)
        
        # 调用评论 API 获取更准确的数据
        self._fetch_comment_summary(product)
    
    def _fill_product_data(self, product: ProductData, data: Dict):
        """填充商品数据"""
        
        # 基础信息
        product.name = data.get('name', '') or product.name
        product.brand = data.get('brand', '') or product.brand
        
        # 价格
        product.price.current_price = data.get('price', 0)
        product.price.original_price = data.get('originalPrice', 0)
        product.price.plus_price = data.get('plusPrice', 0)
        
        if product.price.original_price > 0 and product.price.current_price > 0:
            product.price.discount_rate = round(
                product.price.current_price / product.price.original_price * 100, 1
            )
        
        # 评论
        product.sales.comment_count = data.get('commentCount', 0)
        product.sales.good_rate = data.get('goodRate', 0)
        product.sales.hot_tags = data.get('commentTags', [])[:10]
        
        # 店铺
        product.shop.shop_name = data.get('shopName', '')
        product.shop.shop_id = data.get('shopId', '')
        product.shop.shop_url = data.get('shopUrl', '')
        product.shop.is_self_operated = data.get('isSelfOperated', False)
        
        # 店铺类型判断
        if product.shop.is_self_operated:
            product.shop.shop_type = '京东自营'
        elif '旗舰店' in product.shop.shop_name:
            product.shop.shop_type = '品牌旗舰店'
        elif '专营店' in product.shop.shop_name:
            product.shop.shop_type = '专营店'
        elif '专卖店' in product.shop.shop_name:
            product.shop.shop_type = '专卖店'
        else:
            product.shop.shop_type = 'POP店铺'
        
        # 店铺评分
        scores = data.get('shopScores', [])
        if len(scores) >= 3:
            product.shop.score_service = scores[0]
            product.shop.score_delivery = scores[1]
            product.shop.score_product = scores[2]
            product.shop.score_overall = round(sum(scores) / len(scores), 2)
        
        # 分类
        cats = data.get('categories', [])
        if len(cats) >= 1:
            product.category.cat1_name = cats[0]
        if len(cats) >= 2:
            product.category.cat2_name = cats[1]
        if len(cats) >= 3:
            product.category.cat3_name = cats[2]
        product.category.breadcrumb = ' > '.join(cats)
        
        # pageConfig 中的分类ID
        pc = data.get('pageConfig') or {}
        if pc.get('cat'):
            cats_id = pc['cat']
            if len(cats_id) >= 1:
                product.category.cat1_id = str(cats_id[0])
            if len(cats_id) >= 2:
                product.category.cat2_id = str(cats_id[1])
            if len(cats_id) >= 3:
                product.category.cat3_id = str(cats_id[2])
        
        # 规格参数
        specs = data.get('specs', {})
        product.spec.specs = specs
        product.spec.brand = specs.get('品牌', product.brand)
        product.spec.model = specs.get('型号', '')
        product.spec.weight = specs.get('商品毛重', '') or specs.get('重量', '')
        product.spec.origin = specs.get('产地', '') or specs.get('生产厂家', '')
        
        # 图片
        product.images.main_images = data.get('images', [])[:10]
        
        # SKU变体
        seen = set()
        for variant in data.get('skuVariants', []):
            name = variant.get('name', '')
            if name and name not in seen:
                seen.add(name)
                product.variants.append(SkuVariant(
                    sku_id=variant.get('sku', ''),
                    name=name
                ))
        
        # 服务标签
        services = data.get('services', [])
        for s in services:
            if '7天' in s or '七天' in s:
                product.is_7day_return = True
            if '正品' in s:
                product.is_authentic = True
        
        product.is_jd_logistics = product.shop.is_self_operated
        product.status = '在售'
    
    def _fetch_comment_summary(self, product: ProductData):
        """通过 JSONP API 获取评论统计（包含真实数据）"""
        try:
            sku = product.sku
            
            # 使用 JSONP 方式调用评论 API
            result = self.page.evaluate(f'''async () => {{
                try {{
                    return await new Promise((resolve, reject) => {{
                        const script = document.createElement('script');
                        const callbackName = 'jsonpCallback_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
                        
                        window[callbackName] = function(data) {{
                            delete window[callbackName];
                            if (script.parentNode) script.parentNode.removeChild(script);
                            resolve(data);
                        }};
                        
                        script.src = 'https://club.jd.com/comment/productCommentSummaries.action?referenceIds={sku}&callback=' + callbackName;
                        script.onerror = () => {{
                            delete window[callbackName];
                            reject('Script error');
                        }};
                        document.body.appendChild(script);
                        
                        setTimeout(() => {{
                            delete window[callbackName];
                            if (script.parentNode) script.parentNode.removeChild(script);
                            reject('Timeout');
                        }}, 5000);
                    }});
                }} catch(e) {{
                    return {{ error: e.message }};
                }}
            }}''')
            
            if result and 'CommentsCount' in result and result['CommentsCount']:
                c = result['CommentsCount'][0]
                
                # 解析 xxxStr 字段（真实数据）
                def parse_count_str(s):
                    """解析 '2000+', '20万+' 这样的字符串"""
                    if not s:
                        return 0
                    s = str(s).replace('+', '').replace(',', '')
                    if '万' in s:
                        return int(float(s.replace('万', '')) * 10000)
                    return int(float(s)) if s.replace('.', '').isdigit() else 0
                
                # 使用 Str 字段获取真实数据
                product.sales.comment_count = parse_count_str(c.get('CommentCountStr', '')) or product.sales.comment_count
                product.sales.good_count = parse_count_str(c.get('GoodCountStr', ''))
                product.sales.medium_count = parse_count_str(c.get('GeneralCountStr', ''))
                product.sales.bad_count = parse_count_str(c.get('PoorCountStr', ''))
                product.sales.after_count = parse_count_str(c.get('AfterCountStr', ''))
                product.sales.image_count = parse_count_str(c.get('ShowCountStr', ''))
                product.sales.video_count = parse_count_str(c.get('VideoCountStr', ''))
                
                # 好评率直接使用数字
                if c.get('GoodRate'):
                    product.sales.good_rate = round(float(c['GoodRate']) * 100, 1)
                elif c.get('GoodRateShow'):
                    product.sales.good_rate = float(c['GoodRateShow'])
                
        except Exception as e:
            pass  # API失败不影响其他数据
    
    def _parse_ware_business_data(self, product: ProductData, data: dict):
        """
        解析拦截到的 wareBusiness API 数据
        
        Args:
            product: 商品数据对象
            data: 拦截到的 API 响应数据
        """
        try:
            # 提取规格参数
            if 'productAttributeVO' in data and 'attributes' in data['productAttributeVO']:
                attrs = data['productAttributeVO']['attributes']
                
                for attr in attrs:
                    label = attr.get('labelName', '')
                    value = attr.get('labelValue', '')
                    
                    if label and value and value != '1':  # 过滤无效值
                        # 添加到规格参数
                        product.spec.specs[label] = value
                        
                        # 特殊字段处理
                        if label == '店铺' and not product.shop.shop_name:
                            product.shop.shop_name = value
                        elif label == '品牌':
                            product.brand = value
                            product.spec.brand = value
                        elif label == '型号':
                            product.spec.model = value
                        elif label == '生产企业':
                            product.spec.origin = value
                        elif label == '商品产地':
                            product.spec.origin = value
                        elif label == '包装形式':
                            product.spec.specs['包装形式'] = value
            
            # 从 shopInfo 获取店铺信息（如果有）
            if 'shopInfo' in data and not product.shop.shop_name:
                shop_info = data['shopInfo']
                if shop_info.get('shopName'):
                    product.shop.shop_name = shop_info['shopName']
                if shop_info.get('shopId'):
                    product.shop.shop_id = str(shop_info['shopId'])
            
            # 从 itemShopInfo 获取店铺信息（新版 API）
            if 'itemShopInfo' in data and not product.shop.shop_name:
                item_shop = data['itemShopInfo']
                if item_shop.get('shopName'):
                    product.shop.shop_name = item_shop['shopName']
                if item_shop.get('shopId'):
                    product.shop.shop_id = str(item_shop['shopId'])
                # venderType 1 表示自营
                if item_shop.get('venderType') == '1' or item_shop.get('venderType') == 1:
                    product.shop.is_self_operated = True
            
            # 更新店铺类型
            if product.shop.shop_name:
                if '自营' in product.shop.shop_name:
                    product.shop.shop_type = '京东自营'
                    product.shop.is_self_operated = True
                elif '旗舰店' in product.shop.shop_name:
                    product.shop.shop_type = '品牌旗舰店'
                elif '专营店' in product.shop.shop_name:
                    product.shop.shop_type = '专营店'
                elif '专卖店' in product.shop.shop_name:
                    product.shop.shop_type = '专卖店'
            
            # 提取价格信息（如果有）
            if 'price' in data:
                price_info = data['price']
                if price_info.get('p'):
                    try:
                        product.price.current_price = float(price_info['p'])
                    except:
                        pass
                if price_info.get('op'):
                    try:
                        product.price.original_price = float(price_info['op'])
                    except:
                        pass
            
            # 提取库存信息
            if 'stockInfo' in data:
                stock_info = data['stockInfo']
                product.stock_status = stock_info.get('stockState', 0)
                if stock_info.get('stockStateName'):
                    product.logistics.stock_info = stock_info['stockStateName']
                    
        except Exception as e:
            pass  # 解析失败不影响其他数据
    
    def _fetch_ware_business_api(self, product: ProductData):
        """
        调用 pc_detailpage_wareBusiness API 获取规格参数、店铺名等
        这是备用方法，主要使用拦截方式获取
        """
        try:
            sku = product.sku
            
            result = self.page.evaluate(f'''async () => {{
                try {{
                    const timestamp = Date.now();
                    const url = `https://api.m.jd.com/?appid=pc-item-soa&functionId=pc_detailpage_wareBusiness&client=pc&clientVersion=1.0.0&t=${{timestamp}}&body=${{encodeURIComponent(JSON.stringify({{skuId: "{sku}"}}))}}`;
                    
                    const resp = await fetch(url, {{
                        credentials: 'include',
                        headers: {{
                            'Referer': 'https://item.jd.com/{sku}.html'
                        }}
                    }});
                    
                    const data = await resp.json();
                    return data;
                }} catch(e) {{
                    return {{ error: e.message }};
                }}
            }}''')
            
            if result and not result.get('error'):
                # 提取规格参数
                if 'productAttributeVO' in result and 'attributes' in result['productAttributeVO']:
                    attrs = result['productAttributeVO']['attributes']
                    
                    for attr in attrs:
                        label = attr.get('labelName', '')
                        value = attr.get('labelValue', '')
                        
                        if label and value and value != '1':  # 过滤无效值
                            # 添加到规格参数
                            product.spec.specs[label] = value
                            
                            # 特殊字段处理
                            if label == '店铺' and not product.shop.shop_name:
                                product.shop.shop_name = value
                            elif label == '品牌':
                                product.brand = value
                                product.spec.brand = value
                            elif label == '型号':
                                product.spec.model = value
                            elif label == '生产企业':
                                product.spec.origin = value
                            elif label == '类别':
                                product.spec.specs['类别'] = value
                
                # 更新店铺类型
                if product.shop.shop_name:
                    if '自营' in product.shop.shop_name:
                        product.shop.shop_type = '京东自营'
                        product.shop.is_self_operated = True
                    elif '旗舰店' in product.shop.shop_name:
                        product.shop.shop_type = '品牌旗舰店'
                    elif '专营店' in product.shop.shop_name:
                        product.shop.shop_type = '专营店'
                    elif '专卖店' in product.shop.shop_name:
                        product.shop.shop_type = '专卖店'
                
        except Exception as e:
            pass  # API失败不影响其他数据
    
    def _fetch_shop_name_by_id(self, product: ProductData):
        """通过店铺ID获取店铺名称（当页面提取失败时使用）"""
        try:
            shop_id = product.shop.shop_id
            if not shop_id:
                return
            
            # 访问店铺首页获取名称
            result = self.page.evaluate(f'''async () => {{
                try {{
                    const resp = await fetch('https://mall.jd.com/index-{shop_id}.html', {{
                        credentials: 'include'
                    }});
                    const html = await resp.text();
                    
                    // 从 title 提取店铺名
                    const titleMatch = html.match(/<title>([^<]+)/);
                    if (titleMatch) {{
                        let name = titleMatch[1].replace(/-京东$/, '').replace(/京东$/, '').trim();
                        return {{ shopName: name }};
                    }}
                    return null;
                }} catch(e) {{
                    return null;
                }}
            }}''')
            
            if result and result.get('shopName'):
                product.shop.shop_name = result['shopName']
                
        except:
            pass
    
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
                print(f"  ✅ {product.name[:30]}...")
                print(f"     价格: ¥{product.price.current_price} | 评论: {product.sales.comment_count} | 好评: {product.sales.good_rate}%")
                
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
# 测试入口
# ============================================================

if __name__ == '__main__':
    print("商品详情爬虫 v2.0")
    print("请通过 jd_spider_pro.py 使用此模块")
