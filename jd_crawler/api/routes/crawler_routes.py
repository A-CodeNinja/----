"""爬虫控制路由"""
from flask import Blueprint, request, jsonify
from jd_crawler.api.controllers import crawler_controller
from jd_crawler.api.middleware.auth_middleware import (
    crawler_control_required,
    data_view_required
)

crawler_bp = Blueprint('crawler', __name__)


@crawler_bp.route('/start', methods=['POST'])
@crawler_control_required
def start_crawler():
    """启动爬虫"""
    data = request.get_json() or {}
    result = crawler_controller.start_crawler(
        threads=data.get('threads'),
        delay=data.get('delay'),
        start_mode=data.get('start_mode')
    )
    return jsonify(result)


@crawler_bp.route('/stop', methods=['POST'])
@crawler_control_required
def stop_crawler():
    """停止爬虫"""
    data = request.get_json() or {}
    result = crawler_controller.stop_crawler(force=data.get('force', False))
    return jsonify(result)


@crawler_bp.route('/status', methods=['GET'])
@data_view_required
def get_crawler_status():
    """获取爬虫状态"""
    result = crawler_controller.get_crawler_status()
    return jsonify(result)


@crawler_bp.route('/pause', methods=['POST'])
@crawler_control_required
def pause_crawler():
    """暂停爬虫"""
    result = crawler_controller.pause_crawler()
    return jsonify(result)


@crawler_bp.route('/resume', methods=['POST'])
@crawler_control_required
def resume_crawler():
    """恢复爬虫"""
    result = crawler_controller.resume_crawler()
    return jsonify(result)