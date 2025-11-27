#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
京东爬虫工具集主入口
功能：整合所有工具脚本，提供统一的命令行接口
"""

import os
import sys
import argparse
import logging
import importlib.util
import subprocess
from typing import Optional, List, Dict, Any

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('tools.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('tools')

# 工具脚本映射表
TOOLS_MAPPING = {
    'init_queue': {
        'file': 'init_queue.py',
        'description': '初始化队列，向Redis中添加SKU任务',
        'help': '管理爬虫任务队列'
    },
    'export_data': {
        'file': 'export_data.py',
        'description': '从MongoDB导出数据为CSV/JSON格式',
        'help': '导出和备份爬虫数据'
    },
    'clean_data': {
        'file': 'clean_data.py',
        'description': '清理和修复MongoDB中的数据',
        'help': '数据维护和优化'
    }
}


def find_tool_script(tool_name: str) -> Optional[str]:
    """查找工具脚本文件路径"""
    if tool_name not in TOOLS_MAPPING:
        logger.error(f"未知的工具: {tool_name}")
        return None
    
    script_file = TOOLS_MAPPING[tool_name]['file']
    script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), script_file)
    
    if not os.path.exists(script_path):
        logger.error(f"工具脚本文件不存在: {script_path}")
        return None
    
    return script_path


def run_tool_as_subprocess(tool_name: str, args: List[str]) -> int:
    """以子进程方式运行工具脚本"""
    script_path = find_tool_script(tool_name)
    if not script_path:
        return 1
    
    logger.info(f"开始运行工具: {tool_name}")
    
    # 构建完整的命令行参数
    cmd = [sys.executable, script_path] + args
    logger.debug(f"执行命令: {' '.join(cmd)}")
    
    try:
        # 运行子进程
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1  # 行缓冲
        )
        
        # 实时输出 stdout 和 stderr
        stdout_lines = []
        stderr_lines = []
        
        for line in process.stdout:
            print(line, end='', flush=True)
            stdout_lines.append(line)
        
        for line in process.stderr:
            print(line, end='', flush=True)
            stderr_lines.append(line)
        
        # 等待进程完成
        process.wait()
        
        exit_code = process.returncode
        
        if exit_code == 0:
            logger.info(f"工具 {tool_name} 运行成功")
        else:
            logger.error(f"工具 {tool_name} 运行失败，退出码: {exit_code}")
        
        return exit_code
    
    except KeyboardInterrupt:
        logger.info("用户中断运行")
        if 'process' in locals():
            process.terminate()
        return 130
    except Exception as e:
        logger.error(f"运行工具 {tool_name} 时发生错误: {e}")
        return 1


def load_tool_module(tool_name: str) -> Optional[Any]:
    """动态加载工具模块"""
    script_path = find_tool_script(tool_name)
    if not script_path:
        return None
    
    try:
        spec = importlib.util.spec_from_file_location(tool_name, script_path)
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            sys.modules[tool_name] = module
            spec.loader.exec_module(module)
            return module
    except Exception as e:
        logger.error(f"加载工具模块 {tool_name} 失败: {e}")
    
    return None


def show_tool_help(tool_name: str) -> None:
    """显示特定工具的帮助信息"""
    if tool_name not in TOOLS_MAPPING:
        logger.error(f"未知的工具: {tool_name}")
        return
    
    script_path = find_tool_script(tool_name)
    if not script_path:
        return
    
    print(f"\n{tool_name} 工具帮助信息:")
    print(f"描述: {TOOLS_MAPPING[tool_name]['description']}")
    print("\n参数:")
    
    # 运行脚本并显示帮助信息
    try:
        subprocess.run([sys.executable, script_path, '--help'], check=True)
    except subprocess.CalledProcessError:
        logger.error(f"获取 {tool_name} 帮助信息失败")


def show_available_tools() -> None:
    """显示所有可用的工具"""
    print("\n可用工具列表:")
    print("-" * 60)
    
    # 按工具名称排序
    sorted_tools = sorted(TOOLS_MAPPING.items(), key=lambda x: x[0])
    
    for tool_name, tool_info in sorted_tools:
        print(f"  {tool_name:<15} - {tool_info['help']}")
    
    print("-" * 60)
    print("使用方法: tools.py <工具名称> [参数...]")
    print("查看帮助: tools.py <工具名称> --help")


def check_dependencies() -> Dict[str, bool]:
    """检查工具依赖"""
    dependencies = {
        'pymongo': False,
        'redis': False,
        'argparse': False
    }
    
    logger.info("检查工具依赖...")
    
    try:
        import pymongo
        dependencies['pymongo'] = True
    except ImportError:
        logger.warning("未安装 pymongo，请运行: pip install pymongo")
    
    try:
        import redis
        dependencies['redis'] = True
    except ImportError:
        logger.warning("未安装 redis，请运行: pip install redis")
    
    try:
        import argparse
        dependencies['argparse'] = True
    except ImportError:
        logger.warning("未安装 argparse，请运行: pip install argparse")
    
    return dependencies


def create_requirements_file() -> None:
    """创建requirements.txt文件"""
    requirements_content = """
pymongo>=4.0.0
redis>=4.0.0
"""
    
    requirements_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'requirements.txt')
    
    try:
        with open(requirements_path, 'w', encoding='utf-8') as f:
            f.write(requirements_content.strip())
        logger.info(f"已创建 requirements.txt 文件: {requirements_path}")
        print(f"\n已生成依赖文件: {requirements_path}")
        print("请运行以下命令安装依赖:")
        print(f"pip install -r {requirements_path}")
    except Exception as e:
        logger.error(f"创建 requirements.txt 失败: {e}")


def main():
    """主函数"""
    try:
        # 解析命令行参数
        parser = argparse.ArgumentParser(
            description='京东爬虫工具集',
            usage='tools.py <工具名称> [参数...] 或 tools.py --list 或 tools.py --install'
        )
        
        # 添加子命令参数
        parser.add_argument('tool', nargs='?', help='工具名称')
        parser.add_argument('--list', action='store_true', help='显示所有可用工具')
        parser.add_argument('--install', action='store_true', help='创建依赖文件并显示安装指南')
        parser.add_argument('--check', action='store_true', help='检查依赖')
        
        # 捕获剩余的参数
        args, unknown_args = parser.parse_known_args()
        
        # 显示工具列表
        if args.list:
            show_available_tools()
            return 0
        
        # 检查依赖
        if args.check:
            dependencies = check_dependencies()
            print("\n依赖检查结果:")
            for dep, installed in dependencies.items():
                status = "✓ 已安装" if installed else "✗ 未安装"
                print(f"  {dep:<10} - {status}")
            return 0
        
        # 创建依赖文件
        if args.install:
            check_dependencies()
            create_requirements_file()
            return 0
        
        # 执行特定工具
        if args.tool:
            # 特殊情况：如果工具参数以 --help 结尾，显示特定工具的帮助
            if len(unknown_args) == 1 and unknown_args[0] == '--help':
                show_tool_help(args.tool)
                return 0
            
            # 运行工具
            return run_tool_as_subprocess(args.tool, unknown_args)
        else:
            # 没有指定工具，显示帮助
            parser.print_help()
            show_available_tools()
            return 1
            
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
        return 130
    except Exception as e:
        logger.error(f"程序运行失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return 1


if __name__ == '__main__':
    sys.exit(main())