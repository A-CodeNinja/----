#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
商品数据模型 - 电商老板需要的完整数据结构

这个数据模型涵盖了电商运营分析所需的所有核心字段：
- 基础信息：SKU、名称、品牌、分类
- 价格体系：原价、促销价、优惠券、满减
- 销售数据：销量、评论数、好评率
- 店铺信息：店铺名、评分、粉丝数
- 商品详情：规格参数、SKU属性
- 评论分析：评论摘要、关键词、情感分析
"""

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any
from datetime import datetime
import json


@dataclass
class PriceInfo:
    """价格信息"""
    current_price: float = 0.0          # 当前价格
    original_price: float = 0.0         # 原价/划线价
    plus_price: float = 0.0             # PLUS会员价
    lowest_price_30d: float = 0.0       # 30天最低价
    discount_rate: float = 0.0          # 折扣率
    
    # 促销信息
    has_coupon: bool = False            # 是否有优惠券
    coupon_info: str = ''               # 优惠券详情
    coupon_value: float = 0.0           # 优惠券面额
    
    # 满减
    promotion_tags: List[str] = field(default_factory=list)  # 促销标签
    full_reduction: str = ''            # 满减信息 如"满300减50"
    
    # 赠品
    gift_info: str = ''                 # 赠品信息


@dataclass
class SalesInfo:
    """销售数据"""
    # 评论相关
    comment_count: int = 0              # 评论总数
    good_rate: float = 0.0              # 好评率 (%)
    good_count: int = 0                 # 好评数
    medium_count: int = 0               # 中评数
    bad_count: int = 0                  # 差评数
    image_count: int = 0                # 晒图数
    video_count: int = 0                # 视频评论数
    after_count: int = 0                # 追评数
    
    # 销量相关
    sales_volume: str = ''              # 销量（京东不直接显示，通常是"10万+"这种形式）
    rank_in_category: int = 0           # 类目排名
    
    # 收藏关注
    follow_count: int = 0               # 关注人数
    
    # 评论标签
    hot_tags: List[str] = field(default_factory=list)  # 热门标签，如"外形外观", "运行速度"


@dataclass
class ShopInfo:
    """店铺信息"""
    shop_id: str = ''                   # 店铺ID
    shop_name: str = ''                 # 店铺名称
    shop_type: str = ''                 # 店铺类型：自营/POP/旗舰店
    is_self_operated: bool = False      # 是否京东自营
    
    # 店铺评分
    score_service: float = 0.0          # 服务态度评分
    score_delivery: float = 0.0         # 物流速度评分
    score_product: float = 0.0          # 商品质量评分
    score_overall: float = 0.0          # 综合评分
    
    # 对比行业
    vs_industry_service: str = ''       # 与行业对比（高于/低于）
    vs_industry_delivery: str = ''
    vs_industry_product: str = ''
    
    # 店铺规模
    follower_count: int = 0             # 粉丝数
    product_count: int = 0              # 商品数量
    shop_age: str = ''                  # 开店时长
    
    shop_url: str = ''                  # 店铺链接


@dataclass
class CategoryInfo:
    """分类信息"""
    cat1_id: str = ''                   # 一级类目ID
    cat1_name: str = ''                 # 一级类目名称
    cat2_id: str = ''                   # 二级类目ID
    cat2_name: str = ''                 # 二级类目名称
    cat3_id: str = ''                   # 三级类目ID
    cat3_name: str = ''                 # 三级类目名称
    breadcrumb: str = ''                # 面包屑路径


@dataclass
class SkuVariant:
    """SKU 变体（颜色/规格）"""
    sku_id: str = ''                    # SKU ID
    name: str = ''                      # 变体名称
    image: str = ''                     # 变体图片
    price: float = 0.0                  # 该规格价格
    stock_status: str = ''              # 库存状态
    is_current: bool = False            # 是否当前选中


@dataclass
class ProductSpec:
    """商品规格参数"""
    brand: str = ''                     # 品牌
    model: str = ''                     # 型号
    weight: str = ''                    # 重量
    origin: str = ''                    # 产地
    warranty: str = ''                  # 保修政策
    
    # 完整参数列表
    specs: Dict[str, str] = field(default_factory=dict)  # 所有规格参数


@dataclass
class ProductImage:
    """商品图片"""
    main_images: List[str] = field(default_factory=list)   # 主图列表
    detail_images: List[str] = field(default_factory=list) # 详情页图片
    video_url: str = ''                                     # 商品视频


@dataclass
class CommentSummary:
    """评论摘要分析"""
    # 评论统计
    total_count: int = 0
    good_rate: float = 0.0
    
    # 情感分析
    positive_keywords: List[str] = field(default_factory=list)  # 正面关键词
    negative_keywords: List[str] = field(default_factory=list)  # 负面关键词
    
    # 热门评论
    top_good_comment: str = ''          # 精选好评
    top_bad_comment: str = ''           # 精选差评
    
    # 买家关注点
    buyer_concerns: List[str] = field(default_factory=list)  # 买家关注点


@dataclass 
class LogisticsInfo:
    """物流配送信息"""
    delivery_area: str = ''             # 配送区域
    delivery_time: str = ''             # 预计送达
    is_211: bool = False                # 是否211限时达
    is_free_shipping: bool = False      # 是否包邮
    shipping_fee: float = 0.0           # 运费


@dataclass
class ProductData:
    """
    完整商品数据模型
    
    这是电商分析的核心数据结构，包含60+字段
    覆盖商品分析、竞品研究、价格监控等场景
    """
    
    # ========== 基础信息 ==========
    sku: str = ''                       # 商品SKU（唯一标识）
    spu: str = ''                       # SPU（标准产品单位）
    name: str = ''                      # 商品全称
    short_name: str = ''                # 短标题
    brand: str = ''                     # 品牌名称
    brand_id: str = ''                  # 品牌ID
    
    # ========== 分类信息 ==========
    category: CategoryInfo = field(default_factory=CategoryInfo)
    
    # ========== 价格信息 ==========
    price: PriceInfo = field(default_factory=PriceInfo)
    
    # ========== 销售数据 ==========
    sales: SalesInfo = field(default_factory=SalesInfo)
    
    # ========== 店铺信息 ==========
    shop: ShopInfo = field(default_factory=ShopInfo)
    
    # ========== 商品规格 ==========
    spec: ProductSpec = field(default_factory=ProductSpec)
    
    # ========== SKU变体 ==========
    variants: List[SkuVariant] = field(default_factory=list)
    
    # ========== 图片视频 ==========
    images: ProductImage = field(default_factory=ProductImage)
    
    # ========== 评论摘要 ==========
    comment_summary: CommentSummary = field(default_factory=CommentSummary)
    
    # ========== 物流信息 ==========
    logistics: LogisticsInfo = field(default_factory=LogisticsInfo)
    
    # ========== 商品状态 ==========
    status: str = ''                    # 在售/下架/缺货
    stock_status: str = ''              # 库存状态
    is_jd_logistics: bool = False       # 京东物流
    is_7day_return: bool = False        # 7天无理由
    is_authentic: bool = False          # 正品保障
    
    # ========== 搜索相关 ==========
    search_keyword: str = ''            # 搜索关键词
    search_rank: int = 0                # 搜索排名
    page_num: int = 0                   # 所在页码
    
    # ========== 链接 ==========
    url: str = ''                       # 商品详情页链接
    mobile_url: str = ''                # 移动端链接
    
    # ========== 元数据 ==========
    crawl_time: str = ''                # 爬取时间
    update_time: str = ''               # 更新时间
    data_source: str = 'search'         # 数据来源：search/detail/api
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    def to_flat_dict(self) -> Dict[str, Any]:
        """
        转换为扁平化字典（适合CSV导出）
        将嵌套结构展开为单层字段
        """
        result = {}
        data = self.to_dict()
        
        def flatten(obj, prefix=''):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    new_key = f"{prefix}_{k}" if prefix else k
                    flatten(v, new_key)
            elif isinstance(obj, list):
                # 列表转为JSON字符串
                result[prefix] = json.dumps(obj, ensure_ascii=False) if obj else ''
            else:
                result[prefix] = obj
        
        flatten(data)
        return result
    
    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ProductData':
        """从字典创建"""
        # 处理嵌套对象
        if 'category' in data and isinstance(data['category'], dict):
            data['category'] = CategoryInfo(**data['category'])
        if 'price' in data and isinstance(data['price'], dict):
            data['price'] = PriceInfo(**data['price'])
        if 'sales' in data and isinstance(data['sales'], dict):
            data['sales'] = SalesInfo(**data['sales'])
        if 'shop' in data and isinstance(data['shop'], dict):
            data['shop'] = ShopInfo(**data['shop'])
        if 'spec' in data and isinstance(data['spec'], dict):
            data['spec'] = ProductSpec(**data['spec'])
        if 'images' in data and isinstance(data['images'], dict):
            data['images'] = ProductImage(**data['images'])
        if 'comment_summary' in data and isinstance(data['comment_summary'], dict):
            data['comment_summary'] = CommentSummary(**data['comment_summary'])
        if 'logistics' in data and isinstance(data['logistics'], dict):
            data['logistics'] = LogisticsInfo(**data['logistics'])
        
        return cls(**data)


# ============================================================
# 评论数据模型
# ============================================================

@dataclass
class Comment:
    """单条评论"""
    comment_id: str = ''                # 评论ID
    sku: str = ''                       # 商品SKU
    
    # 用户信息
    user_name: str = ''                 # 用户昵称
    user_level: str = ''                # 用户等级
    user_vip: bool = False              # 是否Plus会员
    
    # 评论内容
    content: str = ''                   # 评论内容
    score: int = 5                      # 评分 1-5
    creation_time: str = ''             # 评论时间
    
    # 购买信息
    product_color: str = ''             # 购买颜色/规格
    product_size: str = ''              # 购买尺寸
    
    # 追评
    has_after: bool = False             # 是否有追评
    after_content: str = ''             # 追评内容
    after_time: str = ''                # 追评时间
    after_days: int = 0                 # 追评间隔天数
    
    # 晒图
    images: List[str] = field(default_factory=list)  # 晒图列表
    video_url: str = ''                 # 视频评论链接
    
    # 互动
    useful_count: int = 0               # 点赞数/有用数
    reply_count: int = 0                # 回复数
    
    # 标签
    is_top: bool = False                # 是否置顶
    is_verified: bool = False           # 是否已购买
    tags: List[str] = field(default_factory=list)  # 评论标签
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ============================================================
# 辅助函数
# ============================================================

def get_csv_headers() -> List[str]:
    """获取CSV导出的表头（扁平化）"""
    # 创建一个空的ProductData实例，获取所有字段
    sample = ProductData()
    return list(sample.to_flat_dict().keys())


def get_simple_csv_headers() -> List[str]:
    """获取简化版CSV表头（常用字段）"""
    return [
        'sku',
        'name',
        'brand',
        'current_price',
        'original_price',
        'discount_rate',
        'coupon_info',
        'promotion_tags',
        'comment_count',
        'good_rate',
        'good_count',
        'bad_count',
        'image_count',
        'sales_volume',
        'rank_in_category',
        'hot_tags',
        'shop_name',
        'shop_type',
        'is_self_operated',
        'score_service',
        'score_delivery',
        'score_product',
        'cat1_name',
        'cat2_name',
        'cat3_name',
        'status',
        'stock_status',
        'is_jd_logistics',
        'search_keyword',
        'search_rank',
        'url',
        'crawl_time'
    ]


if __name__ == '__main__':
    # 测试数据模型
    product = ProductData(
        sku='100012345678',
        name='Apple iPhone 15 Pro Max 256GB 原色钛金属',
        brand='Apple'
    )
    product.price.current_price = 9999
    product.price.original_price = 10999
    product.sales.comment_count = 50000
    product.sales.good_rate = 98.5
    product.shop.shop_name = 'Apple京东自营旗舰店'
    product.shop.is_self_operated = True
    
    print("完整数据:")
    print(product.to_json())
    print("\n扁平化字段数:", len(product.to_flat_dict()))
