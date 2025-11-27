"""任务管理路由"""
from flask import Blueprint, request, jsonify
from jd_crawler.api.controllers import task_controller

task_bp = Blueprint('task', __name__)


@task_bp.route('', methods=['POST'])
def add_task():
    """添加爬取任务"""
    data = request.get_json() or {}
    result = task_controller.add_task(
        skus=data.get('skus'),
        file_url=data.get('file_url'),
        keyword=data.get('keyword'),
        page_count=data.get('page_count'),
        priority=data.get('priority')
    )
    return jsonify(result)


@task_bp.route('/skus', methods=['POST'])
def batch_add_skus():
    """批量添加SKU任务"""
    data = request.get_json() or {}
    result = task_controller.batch_add_skus(
        skus=data.get('skus'),
        batch_size=data.get('batch_size'),
        priority=data.get('priority')
    )
    return jsonify(result)


@task_bp.route('/queue', methods=['GET'])
def get_task_queue():
    """获取任务队列状态"""
    result = task_controller.get_task_queue()
    return jsonify(result)


@task_bp.route('/failed', methods=['GET'])
def get_failed_tasks():
    """查询失败任务"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    error_type = request.args.get('error_type')
    retry_count_max = request.args.get('retry_count_max', type=int)
    
    result = task_controller.get_failed_tasks(
        page=page,
        page_size=page_size,
        error_type=error_type,
        retry_count_max=retry_count_max
    )
    return jsonify(result)


@task_bp.route('/retry', methods=['POST'])
def retry_tasks():
    """重试失败任务"""
    data = request.get_json() or {}
    result = task_controller.retry_tasks(
        task_ids=data.get('task_ids'),
        all=data.get('all', False),
        error_type=data.get('error_type'),
        max_retry_count=data.get('max_retry_count')
    )
    return jsonify(result)


@task_bp.route('/<task_id>', methods=['DELETE'])
def delete_task(task_id):
    """删除任务"""
    result = task_controller.delete_task(task_id)
    return jsonify(result)