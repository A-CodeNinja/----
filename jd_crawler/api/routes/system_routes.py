"""系统管理路由"""
from flask import Blueprint, request, jsonify
from jd_crawler.api.controllers import system_controller

system_bp = Blueprint('system', __name__)


@system_bp.route('/status', methods=['GET'])
def get_system_status():
    """获取系统状态"""
    result = system_controller.get_system_status()
    return jsonify(result)


@system_bp.route('/config', methods=['GET'])
def get_system_config():
    """获取系统配置"""
    result = system_controller.get_system_config()
    return jsonify(result)


@system_bp.route('/config', methods=['PUT'])
def update_system_config():
    """更新系统配置"""
    data = request.get_json() or {}
    result = system_controller.update_system_config(data)
    return jsonify(result)