#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东爬虫API服务启动脚本
"""
import os
import sys
import argparse
import logging

# 添加项目根目录到Python路径，确保可以正确导入jd_crawler包
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

# 现在导入必要的模块
from dotenv import load_dotenv

# 加载环境变量
load_dotenv(os.path.join(project_root, '.env'))

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def parse_arguments():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='京东爬虫API服务')
    parser.add_argument('--host', type=str, default='0.0.0.0',
                        help='API服务监听的主机地址')
    parser.add_argument('--port', type=int, default=5000,
                        help='API服务监听的端口')
    parser.add_argument('--debug', action='store_true',
                        help='启用调试模式')
    return parser.parse_args()


def main():
    """主函数"""
    args = parse_arguments()
    
    try:
        # 延迟导入，确保路径设置正确后再导入Flask应用
        from jd_crawler.api.app import create_app
        
        # 创建Flask应用
        app = create_app()
        
        # 启动API服务
        logger.info(f'启动API服务，监听地址: {args.host}:{args.port}')
        logger.info(f'调试模式: {args.debug}')
        
        app.run(
            host=args.host,
            port=args.port,
            debug=args.debug,
            threaded=True
        )
        
    except ImportError as e:
        logger.error(f'导入错误: {str(e)}')
        logger.error('请确保项目结构正确，并且所有依赖已安装')
        raise
    except Exception as e:
        logger.error(f'API服务启动失败: {str(e)}')
        raise


if __name__ == '__main__':
    main()