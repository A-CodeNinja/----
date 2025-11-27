"""API路由注册模块"""
import sys
import os
from flask import Blueprint
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

# 创建API蓝图
api_bp = Blueprint('api', __name__)

# 导入路由模块
from jd_crawler.api.routes import crawler_routes
from jd_crawler.api.routes import task_routes
from jd_crawler.api.routes import product_routes
from jd_crawler.api.routes import system_routes
from jd_crawler.api.routes import auth_route

# 注册子路由
# 认证路由（不需要认证）
api_bp.register_blueprint(auth_route.auth_bp, url_prefix='/auth')

# 爬虫控制路由（将在crawler_routes.py中添加权限控制）
api_bp.register_blueprint(crawler_routes.crawler_bp, url_prefix='/crawler')

# 任务管理路由
api_bp.register_blueprint(task_routes.task_bp, url_prefix='/tasks')

# 产品数据路由
api_bp.register_blueprint(product_routes.product_bp, url_prefix='/products')

# 系统管理路由
api_bp.register_blueprint(system_routes.system_bp, url_prefix='/system')