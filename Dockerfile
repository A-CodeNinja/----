# 京东爬虫Dockerfile
# 基于Python 3.10官方镜像
FROM python:3.10-slim

# 维护者信息
LABEL maintainer="JD Crawler Team"
LABEL description="京东爬虫容器化部署镜像"

# 设置时区（解决日志和定时任务时区问题）
ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 防止Python写入pyc文件和缓存
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8

# 创建并切换到工作目录
WORKDIR /app

# 安装系统依赖（先安装系统包，这样可以利用Docker缓存）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    default-libmysqlclient-dev \
    curl \
    gnupg2 \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件（利用缓存机制，只有requirements.txt变化时才会重新安装依赖）
COPY requirements.txt .

# 升级pip并安装Python依赖
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 复制项目代码
COPY . .

# 创建日志目录
RUN mkdir -p /app/logs && \
    chmod -R 777 /app/logs

# 创建.env文件（默认配置，实际使用时应该通过环境变量覆盖）
RUN echo "# 默认环境变量配置\n" > .env.example && \
    echo "# Redis配置\nREDIS_HOST=redis\nREDIS_PORT=6379\nREDIS_DB=0\nREDIS_PASSWORD=\n" >> .env.example && \
    echo "# MongoDB配置\nMONGO_HOST=mongodb\nMONGO_PORT=27017\nMONGO_DB=jd_product\nMONGO_COLLECTION=products\nMONGO_USER=\nMONGO_PASSWORD=\n" >> .env.example

# 设置可执行权限
RUN chmod +x tools.py init_queue.py export_data.py clean_data.py

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 默认命令（可以被docker-compose或docker run覆盖）
CMD ["python", "-m", "jd_crawler.main"]