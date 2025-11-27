#!/bin/bash
# 京东爬虫容器入口脚本
set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}京东爬虫容器启动脚本${NC}"
echo -e "${BLUE}========================================${NC}"

# 等待依赖服务启动
wait_for_service() {
    local host=$1
    local port=$2
    local service_name=$3
    local timeout=${4:-30}
    
    echo -e "${YELLOW}等待${service_name}服务启动...${NC}"
    
    local start_time=$(date +%s)
    while ! nc -z $host $port 2> /dev/null; do
        sleep 1
        
        local current_time=$(date +%s)
        local elapsed=$((current_time - start_time))
        
        if [ $elapsed -ge $timeout ]; then
            echo -e "${RED}错误：${service_name}服务(${host}:${port})在${timeout}秒内未启动${NC}"
            return 1
        fi
        
        echo -e "${YELLOW}.${NC}" | tr -d '\n' >&2
    done
    
    echo -e "${GREEN}✓ ${service_name}服务已就绪${NC}"
    return 0
}

# 检查环境变量
check_env_vars() {
    echo -e "${BLUE}检查必要的环境变量...${NC}"
    
    local required_vars=(
        "REDIS_HOST"
        "REDIS_PORT"
        "MONGO_HOST"
        "MONGO_PORT"
        "MONGO_DB"
    )
    
    local missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if [ -z "${!var}" ]; then
            missing_vars+=("$var")
        fi
    done
    
    if [ ${#missing_vars[@]} -ne 0 ]; then
        echo -e "${RED}错误：缺少必要的环境变量：${missing_vars[*]}${NC}"
        echo -e "${YELLOW}提示：请检查.env文件或docker-compose.yml中的环境变量配置${NC}"
        return 1
    fi
    
    echo -e "${GREEN}✓ 所有必要的环境变量已配置${NC}"
    return 0
}

# 创建日志目录
create_log_dir() {
    if [ ! -d "/app/logs" ]; then
        echo -e "${YELLOW}创建日志目录...${NC}"
        mkdir -p /app/logs
        chmod -R 777 /app/logs
    fi
    echo -e "${GREEN}✓ 日志目录已准备就绪${NC}"
}

# 初始化队列（如果需要）
init_queue_if_needed() {
    if [ "$INIT_QUEUE" = "true" ] || [ "$1" = "--init-queue" ]; then
        echo -e "${BLUE}初始化任务队列...${NC}"
        
        # 检查是否存在示例SKU文件
        if [ -f "/app/skus.txt" ]; then
            echo -e "${YELLOW}从skus.txt文件加载SKU...${NC}"
            python tools.py init_queue --file /app/skus.txt
        else
            echo -e "${YELLOW}没有找到skus.txt文件，使用示例数据...${NC}"
            # 生成10个示例SKU
            python tools.py init_queue --generate 10
        fi
    fi
}

# 显示环境信息
show_environment() {
    echo -e "${BLUE}\n环境配置信息：${NC}"
    echo -e "${YELLOW}Redis:${NC} ${REDIS_HOST}:${REDIS_PORT}/${REDIS_DB}"
    echo -e "${YELLOW}MongoDB:${NC} ${MONGO_HOST}:${MONGO_PORT}/${MONGO_DB}"
    echo -e "${YELLOW}线程数:${NC} ${CRAWLER_THREADS:-10}"
    echo -e "${YELLOW}请求延迟:${NC} ${REQUEST_DELAY:-2}秒"
    echo -e "${YELLOW}重试次数:${NC} ${RETRY_TIMES:-3}"
    echo -e "${YELLOW}超时时间:${NC} ${TIMEOUT:-30}秒"
    echo -e "${YELLOW}使用代理:${NC} ${USE_PROXY:-false}"
}

# 主函数
main() {
    # 1. 创建必要的目录
    create_log_dir
    
    # 2. 检查环境变量
    check_env_vars || {
        echo -e "${RED}环境检查失败，程序退出${NC}"
        exit 1
    }
    
    # 3. 等待依赖服务启动
    wait_for_service "$REDIS_HOST" "$REDIS_PORT" "Redis" || {
        echo -e "${RED}Redis服务不可用，程序退出${NC}"
        exit 1
    }
    
    wait_for_service "$MONGO_HOST" "$MONGO_PORT" "MongoDB" || {
        echo -e "${RED}MongoDB服务不可用，程序退出${NC}"
        exit 1
    }
    
    # 4. 显示环境信息
    show_environment
    
    # 5. 初始化队列（如果需要）
    init_queue_if_needed "$@"
    
    echo -e "${BLUE}\n========================================${NC}"
    echo -e "${GREEN}初始化完成，启动爬虫...${NC}"
    echo -e "${BLUE}========================================${NC}\n"
    
    # 6. 执行用户指定的命令或默认命令
    if [ $# -gt 0 ]; then
        # 执行用户指定的命令
        exec "$@"
    else
        # 执行默认命令
        if [ -f "/app/jd_crawler/main.py" ]; then
            exec python -m jd_crawler.main
        else
            echo -e "${YELLOW}警告：未找到爬虫主程序，启动交互式shell${NC}"
            exec bash
        fi
    fi
}

# 执行主函数
main "$@"