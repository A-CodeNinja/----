"""产品数据控制器"""
import json
import csv
import sys
import os
from io import StringIO
from flask import Response
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from jd_crawler.utils.logger import get_logger
from jd_crawler.utils.database import get_mongo_client

logger = get_logger('api')

# 模拟商品数据
mock_products = [
    {
        "_id": "6555a1b2c3d4e5f6a7b8c9d0",
        "sku": "1000123456",
        "name": "商品名称示例1",
        "price": 999.00,
        "original_price": 1299.00,
        "stock": 100,
        "brand": "品牌名称1",
        "category": "商品分类1",
        "image_url": "https://img10.360buyimg.com/n7/jfs/t1/1234/567/89012/abcdefg/1234567890.jpg",
        "url": "https://item.jd.com/1000123456.html",
        "crawled_at": "2024-11-21T09:00:00Z",
        "updated_at": "2024-11-21T09:00:00Z"
    }
]

def get_products(sku=None, keyword=None, page=1, page_size=20, 
                sort_by='crawled_at', sort_order='desc',
                min_price=None, max_price=None, crawled_since=None):
    """查询商品数据"""
    try:
        # 这里应该调用实际的数据库查询
        # mongo_client = get_mongo_client()
        # db = mongo_client.jd_crawler
        # collection = db.products
        
        # 模拟查询
        products = mock_products
        
        # 过滤
        if sku:
            products = [p for p in products if p['sku'] == sku]
        if keyword:
            products = [p for p in products if keyword in p['name']]
        if min_price is not None:
            products = [p for p in products if p['price'] >= min_price]
        if max_price is not None:
            products = [p for p in products if p['price'] <= max_price]
        
        # 排序
        reverse = (sort_order == 'desc')
        products.sort(key=lambda x: x.get(sort_by, ''), reverse=reverse)
        
        # 分页
        total = len(products)
        start = (page - 1) * page_size
        end = start + page_size
        paginated_products = products[start:end]
        
        return {
            'code': 0,
            'message': 'success',
            'data': {
                'total': total,
                'page': page,
                'page_size': page_size,
                'products': paginated_products
            }
        }
    except Exception as e:
        logger.error(f"查询商品数据失败: {str(e)}")
        return {
            'code': 500,
            'message': '查询商品数据失败',
            'error': str(e)
        }

def get_product_detail(sku):
    """获取单个商品详情"""
    try:
        # 这里应该调用实际的数据库查询
        # mongo_client = get_mongo_client()
        # db = mongo_client.jd_crawler
        # product = db.products.find_one({'sku': sku})
        
        # 模拟查询
        product = next((p for p in mock_products if p['sku'] == sku), None)
        
        if not product:
            return {
                'code': 404,
                'message': '商品不存在',
                'error': 'Product not found'
            }
        
        # 添加更多详情信息
        detailed_product = product.copy()
        detailed_product['specifications'] = {
            "颜色": "黑色",
            "尺寸": "M",
            "材质": "棉质"
        }
        detailed_product['images'] = [
            "https://img10.360buyimg.com/n7/jfs/t1/1234/567/89012/abcdefg/1234567890.jpg",
            "https://img11.360buyimg.com/n7/jfs/t1/2345/678/90123/bcdefgh/2345678901.jpg"
        ]
        detailed_product['description'] = "商品详细描述..."
        detailed_product['reviews_count'] = 1234
        detailed_product['rating'] = 4.8
        detailed_product['shop_info'] = {
            "name": "店铺名称",
            "id": "shop12345",
            "score": 4.9
        }
        
        return {
            'code': 0,
            'message': 'success',
            'data': detailed_product
        }
    except Exception as e:
        logger.error(f"获取商品详情失败: {str(e)}")
        return {
            'code': 500,
            'message': '获取商品详情失败',
            'error': str(e)
        }

def export_products(format='json', skus=None, keyword=None, crawled_since=None):
    """导出商品数据"""
    try:
        # 获取数据
        result = get_products(sku=None, keyword=keyword, 
                            page=1, page_size=10000,  # 导出时获取更多数据
                            crawled_since=crawled_since)
        
        if result['code'] != 0:
            return result
        
        products = result['data']['products']
        
        # 按SKU过滤
        if skus:
            sku_list = skus.split(',')
            products = [p for p in products if p['sku'] in sku_list]
        
        if format == 'json':
            # 导出JSON
            data = json.dumps(products, ensure_ascii=False, indent=2)
            return Response(
                data,
                mimetype='application/json',
                headers={
                    'Content-Disposition': f'attachment; filename=jd_products_{keyword or "all"}.json'
                }
            )
        elif format == 'csv':
            # 导出CSV
            output = StringIO()
            fieldnames = ['sku', 'name', 'price', 'original_price', 'stock', 'brand', 'category', 'crawled_at']
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            
            for product in products:
                writer.writerow({
                    'sku': product.get('sku', ''),
                    'name': product.get('name', ''),
                    'price': product.get('price', 0),
                    'original_price': product.get('original_price', 0),
                    'stock': product.get('stock', 0),
                    'brand': product.get('brand', ''),
                    'category': product.get('category', ''),
                    'crawled_at': product.get('crawled_at', '')
                })
            
            return Response(
                output.getvalue(),
                mimetype='text/csv',
                headers={
                    'Content-Disposition': f'attachment; filename=jd_products_{keyword or "all"}.csv'
                }
            )
        else:
            return {
                'code': 400,
                'message': '不支持的导出格式',
                'error': 'Unsupported export format'
            }
    except Exception as e:
        logger.error(f"导出商品数据失败: {str(e)}")
        return {
            'code': 500,
            'message': '导出商品数据失败',
            'error': str(e)
        }