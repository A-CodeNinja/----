"""Flask API应用主文件"""
import os
import sys
from flask import Flask
from flask_cors import CORS
from dotenv import load_dotenv
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from jd_crawler.utils.logger import get_logger

# 加载环境变量
load_dotenv()


def create_app():
    """创建Flask应用实例"""
    # 创建Flask应用
    app = Flask(__name__)
    
    # 配置CORS
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    
    # 应用配置
    app.config['JSON_AS_ASCII'] = False
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev_secret_key')
    app.config['DEBUG'] = os.getenv('DEV_MODE', 'false').lower() == 'true'
    
    # 注册蓝图
    from jd_crawler.api.routes import api_bp
    app.register_blueprint(api_bp, url_prefix='/api/v1')
    
    # 健康检查路由
    @app.route('/health')
    def health_check():
        """健康检查接口"""
        return {
            "status": "healthy",
            "version": "1.0.0",
            "service": "jd-crawler-api"
        }
    
    # 404错误处理
    @app.errorhandler(404)
    def not_found(error):
        return {
            "code": 404,
            "message": "接口不存在",
            "error": str(error)
        }, 404
    
    # 500错误处理
    @app.errorhandler(500)
    def internal_error(error):
        return {
            "code": 500,
            "message": "服务器内部错误",
            "error": str(error) if app.config['DEBUG'] else "Internal Server Error"
        }, 500
    
    return app


if __name__ == '__main__':
    app = create_app()
    host = os.getenv('API_HOST', '0.0.0.0')
    port = int(os.getenv('API_PORT', 5000))
    app.run(host=host, port=port, debug=app.config['DEBUG'])