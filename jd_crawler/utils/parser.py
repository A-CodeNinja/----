#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东商品数据解析器
负责解析商品页面 HTML 和 API 返回的 JSON 数据
"""

import os
import sys
import re
import json
from typing import Dict, Optional, Any, List
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from jd_crawler.utils.logger import get_logger

logger = get_logger('parser')

# 尝试导入解析库
try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False
    logger.warning("未安装 beautifulsoup4，部分解析功能可能受限")

try:
    from lxml import etree
    HAS_LXML = True
except ImportError:
    HAS_LXML = False


class JDParser:
    """京东商品数据解析器"""
    
    def __init__(self):
        """初始化解析器"""
        if not HAS_BS4:
            logger.warning("建议安装 beautifulsoup4: pip install beautifulsoup4")
    
    def parse_product_page(self, html: str, sku: str) -> Dict[str, Any]:
        """
        解析商品详情页面
        
        Args:
            html: 页面 HTML 内容
            sku: 商品 SKU
        
        Returns:
            Dict: 解析后的商品数据
        """
        result = {
            'sku': sku,
            'url': f'https://item.jd.com/{sku}.html',
            'crawled_at': datetime.now().isoformat(),
            'parse_success': False
        }
        
        try:
            if HAS_BS4:
                soup = BeautifulSoup(html, 'lxml' if HAS_LXML else 'html.parser')
            else:
                # 使用正则表达式作为后备方案
                return self._parse_with_regex(html, sku, result)
            
            # 解析商品名称
            result['name'] = self._parse_name(soup)
            
            # 解析品牌
            result['brand'] = self._parse_brand(soup)
            
            # 解析店铺信息
            result['shop'] = self._parse_shop(soup)
            
            # 解析商品分类
            result['category'] = self._parse_category(soup)
            
            # 解析商品图片
            result['images'] = self._parse_images(soup)
            result['main_image'] = result['images'][0] if result['images'] else None
            
            # 解析商品规格参数
            result['specs'] = self._parse_specs(soup)
            
            # 解析促销信息
            result['promotions'] = self._parse_promotions(soup)
            
            # 从页面脚本中提取更多数据
            script_data = self._parse_page_config(html)
            if script_data:
                result['vendor_id'] = script_data.get('venderId')
                result['cat'] = script_data.get('cat')
                result['brand_id'] = script_data.get('brandId')
            
            # 标记解析成功
            if result.get('name'):
                result['parse_success'] = True
            
            logger.debug(f"商品 {sku} 解析完成: {result.get('name', '未知')[:30]}")
            
        except Exception as e:
            logger.error(f"解析商品 {sku} 失败: {str(e)}", exc_info=True)
            result['parse_error'] = str(e)
        
        return result
    
    def _parse_name(self, soup) -> Optional[str]:
        """解析商品名称"""
        # 方法1: 从 sku-name 类获取
        name_elem = soup.select_one('.sku-name')
        if name_elem:
            return name_elem.get_text(strip=True)
        
        # 方法2: 从 itemInfo-wrap 中获取
        name_elem = soup.select_one('.itemInfo-wrap .name')
        if name_elem:
            return name_elem.get_text(strip=True)
        
        # 方法3: 从 title 标签获取
        title = soup.find('title')
        if title:
            title_text = title.get_text(strip=True)
            # 移除 "【xxx】" 和 " - 京东" 后缀
            title_text = re.sub(r'【.*?】', '', title_text)
            title_text = re.sub(r'\s*[-–]\s*京东.*$', '', title_text)
            return title_text.strip()
        
        return None
    
    def _parse_brand(self, soup) -> Optional[str]:
        """解析品牌"""
        # 方法1: 从面包屑导航获取
        brand_elem = soup.select_one('#parameter-brand li[title]')
        if brand_elem:
            return brand_elem.get('title')
        
        # 方法2: 从商品参数区获取
        brand_elem = soup.select_one('.p-parameter a[href*="brand"]')
        if brand_elem:
            return brand_elem.get_text(strip=True)
        
        return None
    
    def _parse_shop(self, soup) -> Dict[str, Any]:
        """解析店铺信息"""
        shop_info = {}
        
        # 店铺名称
        shop_name = soup.select_one('.shopName, .name a.name, .J-hoverPop')
        if shop_name:
            shop_info['name'] = shop_name.get_text(strip=True)
            href = shop_name.get('href', '')
            if href:
                shop_info['url'] = href if href.startswith('http') else f'https:{href}'
        
        # 自营标识
        self_run = soup.select_one('.u-jd, .icon-jd-self')
        shop_info['is_self_run'] = self_run is not None
        
        return shop_info
    
    def _parse_category(self, soup) -> List[str]:
        """解析商品分类（面包屑导航）"""
        categories = []
        
        # 从面包屑导航获取
        crumbs = soup.select('.crumb-wrap .crumb a, .breadcrumb a')
        for crumb in crumbs:
            text = crumb.get_text(strip=True)
            if text and text != '首页':
                categories.append(text)
        
        return categories
    
    def _parse_images(self, soup) -> List[str]:
        """解析商品图片列表"""
        images = []
        
        # 从缩略图列表获取
        img_list = soup.select('#spec-list img, .lh img')
        for img in img_list:
            src = img.get('data-url') or img.get('src') or img.get('data-lazy-img')
            if src:
                # 处理图片 URL
                if src.startswith('//'):
                    src = 'https:' + src
                # 获取大图（替换尺寸参数）
                src = re.sub(r'/n\d+/', '/n1/', src)
                if src not in images:
                    images.append(src)
        
        # 如果没有找到缩略图，尝试主图
        if not images:
            main_img = soup.select_one('#spec-img, .main-img img')
            if main_img:
                src = main_img.get('data-origin') or main_img.get('src')
                if src:
                    if src.startswith('//'):
                        src = 'https:' + src
                    images.append(src)
        
        return images
    
    def _parse_specs(self, soup) -> Dict[str, str]:
        """解析商品规格参数"""
        specs = {}
        
        # 从商品参数表格获取
        spec_items = soup.select('.p-parameter li, .Ptable li, .parameter2 li')
        for item in spec_items:
            text = item.get_text(strip=True)
            if '：' in text:
                key, value = text.split('：', 1)
                specs[key.strip()] = value.strip()
            elif ':' in text:
                key, value = text.split(':', 1)
                specs[key.strip()] = value.strip()
        
        # 尝试从详细参数区获取
        if not specs:
            spec_rows = soup.select('.Ptable-item dl')
            for row in spec_rows:
                dt = row.find('dt')
                dd = row.find('dd')
                if dt and dd:
                    specs[dt.get_text(strip=True)] = dd.get_text(strip=True)
        
        return specs
    
    def _parse_promotions(self, soup) -> List[Dict[str, str]]:
        """解析促销信息"""
        promotions = []
        
        # 促销标签
        promo_items = soup.select('.J-prom-item, .promotion-item')
        for item in promo_items:
            promo_type = item.select_one('.tit, .promotion-name')
            promo_content = item.select_one('.cnt, .promotion-value')
            if promo_type and promo_content:
                promotions.append({
                    'type': promo_type.get_text(strip=True),
                    'content': promo_content.get_text(strip=True)
                })
        
        return promotions
    
    def _parse_page_config(self, html: str) -> Dict[str, Any]:
        """从页面脚本中提取配置数据"""
        config_data = {}
        
        try:
            # 提取 pageConfig
            match = re.search(r'var\s+pageConfig\s*=\s*(\{[\s\S]*?\});', html)
            if match:
                # 这是 JS 对象，不是标准 JSON，需要特殊处理
                js_obj = match.group(1)
                
                # 提取常用字段
                vendor_match = re.search(r"venderId['\"]?\s*[:=]\s*['\"]?(\d+)", js_obj)
                if vendor_match:
                    config_data['venderId'] = vendor_match.group(1)
                
                cat_match = re.search(r"cat['\"]?\s*[:=]\s*\[([^\]]+)\]", js_obj)
                if cat_match:
                    config_data['cat'] = cat_match.group(1)
                
                brand_match = re.search(r"brandId['\"]?\s*[:=]\s*['\"]?(\d+)", js_obj)
                if brand_match:
                    config_data['brandId'] = brand_match.group(1)
            
        except Exception as e:
            logger.debug(f"提取页面配置失败: {str(e)}")
        
        return config_data
    
    def _parse_with_regex(self, html: str, sku: str, result: Dict) -> Dict[str, Any]:
        """使用正则表达式解析（无 BS4 时的后备方案）"""
        logger.debug("使用正则表达式解析")
        
        # 解析标题
        title_match = re.search(r'<title>([^<]+)</title>', html)
        if title_match:
            title = title_match.group(1)
            title = re.sub(r'【.*?】', '', title)
            title = re.sub(r'\s*[-–]\s*京东.*$', '', title)
            result['name'] = title.strip()
        
        # 解析主图
        img_match = re.search(r'data-origin="(//[^"]+)"', html)
        if img_match:
            result['main_image'] = 'https:' + img_match.group(1)
            result['images'] = [result['main_image']]
        
        # 提取配置数据
        config_data = self._parse_page_config(html)
        if config_data:
            result.update(config_data)
        
        if result.get('name'):
            result['parse_success'] = True
        
        return result
    
    def parse_price_data(self, data: Dict) -> Dict[str, Any]:
        """
        解析价格接口返回的数据
        
        Args:
            data: 价格 API 返回的数据
        
        Returns:
            Dict: 格式化的价格数据
        """
        result = {
            'price': None,
            'original_price': None,
            'price_type': None
        }
        
        try:
            if isinstance(data, dict):
                # 当前价格
                result['price'] = float(data.get('p', 0)) if data.get('p') else None
                # 原价
                result['original_price'] = float(data.get('m', 0)) if data.get('m') else None
                # 价格类型标识
                result['price_type'] = data.get('op')
                
        except Exception as e:
            logger.error(f"解析价格数据失败: {str(e)}")
        
        return result
    
    def parse_stock_data(self, data: Dict) -> Dict[str, Any]:
        """
        解析库存接口返回的数据
        
        Args:
            data: 库存 API 返回的数据
        
        Returns:
            Dict: 格式化的库存数据
        """
        result = {
            'stock_state': None,
            'stock_state_name': None,
            'in_stock': False
        }
        
        try:
            if isinstance(data, dict):
                stock = data.get('stock', {})
                
                # 库存状态代码
                result['stock_state'] = stock.get('StockState')
                result['stock_state_name'] = stock.get('StockStateName')
                
                # 是否有货
                # 33: 有货, 34: 无货, 36: 预订, 40: 可配货
                in_stock_states = [33, 40, 36]
                result['in_stock'] = result['stock_state'] in in_stock_states
                
                # 配送区域
                result['area'] = stock.get('area')
                
        except Exception as e:
            logger.error(f"解析库存数据失败: {str(e)}")
        
        return result
    
    def parse_comments_count(self, data: Dict) -> Dict[str, Any]:
        """
        解析评价数量数据
        
        Args:
            data: 评价 API 返回的数据
        
        Returns:
            Dict: 格式化的评价数据
        """
        result = {
            'comment_count': 0,
            'good_count': 0,
            'general_count': 0,
            'poor_count': 0,
            'good_rate': 0
        }
        
        try:
            if isinstance(data, dict):
                result['comment_count'] = int(data.get('CommentCount', 0))
                result['good_count'] = int(data.get('GoodCount', 0))
                result['general_count'] = int(data.get('GeneralCount', 0))
                result['poor_count'] = int(data.get('PoorCount', 0))
                result['good_rate'] = float(data.get('GoodRate', 0))
                
        except Exception as e:
            logger.error(f"解析评价数据失败: {str(e)}")
        
        return result


# 创建默认解析器实例
_parser = None

def get_parser() -> JDParser:
    """获取解析器实例"""
    global _parser
    if _parser is None:
        _parser = JDParser()
    return _parser


if __name__ == '__main__':
    # 测试代码
    print("测试 JDParser...")
    
    parser = JDParser()
    
    # 模拟 HTML（简化版）
    test_html = '''
    <!DOCTYPE html>
    <html>
    <head><title>【测试商品】Apple iPhone 15 Pro Max - 京东</title></head>
    <body>
        <div class="sku-name">Apple iPhone 15 Pro Max 256GB 原色钛金属</div>
        <div class="p-parameter">
            <li title="Apple">品牌：Apple</li>
            <li>存储容量：256GB</li>
            <li>颜色：原色钛金属</li>
        </div>
        <img id="spec-img" data-origin="//img14.360buyimg.com/n1/test.jpg">
    </body>
    </html>
    '''
    
    result = parser.parse_product_page(test_html, '100012043978')
    print(f"\n解析结果:")
    for key, value in result.items():
        print(f"  {key}: {value}")
