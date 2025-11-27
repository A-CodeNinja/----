"""产品数据路由"""
from flask import Blueprint, request, jsonify
from jd_crawler.api.controllers import product_controller

product_bp = Blueprint('product', __name__)


@product_bp.route('', methods=['GET'])
def get_products():
    """查询商品数据"""
    sku = request.args.get('sku')
    keyword = request.args.get('keyword')
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    sort_by = request.args.get('sort_by', 'crawled_at')
    sort_order = request.args.get('sort_order', 'desc')
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    crawled_since = request.args.get('crawled_since')
    
    result = product_controller.get_products(
        sku=sku,
        keyword=keyword,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
        min_price=min_price,
        max_price=max_price,
        crawled_since=crawled_since
    )
    return jsonify(result)


@product_bp.route('/<sku>', methods=['GET'])
def get_product_detail(sku):
    """获取单个商品详情"""
    result = product_controller.get_product_detail(sku)
    return jsonify(result)


@product_bp.route('/export', methods=['GET'])
def export_products():
    """导出商品数据"""
    format = request.args.get('format', 'json')
    skus = request.args.get('skus')
    keyword = request.args.get('keyword')
    crawled_since = request.args.get('crawled_since')
    
    return product_controller.export_products(
        format=format,
        skus=skus,
        keyword=keyword,
        crawled_since=crawled_since
    )