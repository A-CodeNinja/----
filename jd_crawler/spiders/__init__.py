"""
京东爬虫 - Spiders 模块
"""

# 新版爬虫
from jd_crawler.spiders.detail_spider import ProductDetailSpider
from jd_crawler.spiders.comment_spider import CommentSpider
from jd_crawler.spiders.shop_spider import ShopSpider, ShopData

# 旧版爬虫（保留兼容）
try:
    from jd_crawler.spiders.product_spider import (
        ProductSpider,
        crawl_single_product,
        crawl_products
    )
    from jd_crawler.spiders.api_spider import (
        JDApiSpider,
        crawl_product_api
    )
except ImportError:
    pass

__all__ = [
    'ProductSpider',
    'crawl_single_product',
    'crawl_products',
    'JDApiSpider',
    'crawl_product_api'
]
