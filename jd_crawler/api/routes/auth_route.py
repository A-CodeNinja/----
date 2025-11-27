"""认证路由模块"""
from flask import Blueprint, request, jsonify
from jd_crawler.api.controllers import auth_controller
from jd_crawler.api.middleware.auth_middleware import token_required

# 创建认证蓝图
auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['POST'])
def login():
    """
    用户登录接口
    
    请求体:
        {"username": "...", "password": "..."}
    
    响应:
        {"status": "success|error", "message": "...", "data": {...}, "code": 200|401|500}
    """
    # 获取请求数据
    data = request.get_json()
    
    # 验证请求数据
    if not data:
        return jsonify({
            'status': 'error',
            'message': '请求数据不能为空',
            'code': 400
        }), 400
    
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({
            'status': 'error',
            'message': '用户名和密码不能为空',
            'code': 400
        }), 400
    
    # 调用登录控制器
    result = auth_controller.login(username, password)
    
    # 返回结果
    return jsonify(result), result.get('code', 200)


@auth_bp.route('/refresh', methods=['POST'])
def refresh():
    """
    刷新令牌接口
    
    请求头:
        Authorization: Bearer <token>
    
    响应:
        {"status": "success|error", "message": "...", "data": {...}, "code": 200|401|500}
    """
    # 从请求头获取令牌
    auth_header = request.headers.get('Authorization')
    if not auth_header:
        return jsonify({
            'status': 'error',
            'message': '请提供认证令牌',
            'code': 401
        }), 401
    
    try:
        token_type, token = auth_header.split(' ', 1)
        if token_type.lower() != 'bearer':
            return jsonify({
                'status': 'error',
                'message': '无效的认证类型',
                'code': 401
            }), 401
    except ValueError:
        return jsonify({
            'status': 'error',
            'message': '认证头格式错误',
            'code': 401
        }), 401
    
    # 调用刷新令牌控制器
    result = auth_controller.refresh_token(token)
    
    # 返回结果
    return jsonify(result), result.get('code', 200)


@auth_bp.route('/logout', methods=['POST'])
@token_required
def logout():
    """
    用户登出接口
    
    请求头:
        Authorization: Bearer <token>
    
    响应:
        {"status": "success|error", "message": "...", "code": 200|401|500}
    """
    # 从请求头获取令牌
    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ', 1)[1] if auth_header else None
    
    # 调用登出控制器
    result = auth_controller.logout(token)
    
    # 返回结果
    return jsonify(result), result.get('code', 200)


@auth_bp.route('/me', methods=['GET'])
@token_required
def get_me():
    """
    获取当前用户信息接口
    
    请求头:
        Authorization: Bearer <token>
    
    响应:
        {"status": "success|error", "message": "...", "data": {...}, "code": 200|401|500}
    """
    # 从请求上下文中获取用户信息
    user_info = request.current_user
    
    # 调用获取用户信息控制器
    result = auth_controller.get_user_info(user_info)
    
    # 返回结果
    return jsonify(result), result.get('code', 200)