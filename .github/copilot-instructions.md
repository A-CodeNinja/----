# 京东爬虫项目 AI 编码指南

## 项目架构概览

这是一个基于 **Flask + Redis + MongoDB** 的分布式京东商品数据采集系统，核心功能包括：
- RESTful API 服务（`jd_crawler/api/`）：提供爬虫控制、任务管理、数据查询接口
- 爬虫核心（`jd_crawler/spiders/`）：商品页面爬虫和 API 爬虫
- 任务队列系统（Redis）：管理 SKU 爬取任务，键前缀统一为 `jd_crawler:`
- 数据存储（MongoDB）：存储商品数据到 `jd_product.products` 集合
- 命令行工具（根目录 `*.py`）：队列初始化、数据导出、数据清洗

```
├── main.py              # 爬虫主入口（根目录）
├── start_api.py         # API 服务启动入口
├── config.py            # 全局配置（环境变量驱动）
├── test_crawler.py      # 爬虫测试脚本
├── data/                # 数据文件
│   ├── cookies.json     # Cookie 配置
│   └── sku_list.txt     # SKU 列表
└── jd_crawler/
    ├── main.py          # 爬虫模块入口（CrawlerService 类）
    ├── spiders/         # 爬虫实现
    │   ├── product_spider.py  # 页面爬虫（ProductSpider）
    │   └── api_spider.py      # API 爬虫（JDApiSpider）
    ├── middlewares/     # 中间件
    │   ├── cookies.py   # Cookie 管理器
    │   └── proxy.py     # 代理 IP 管理器
    ├── api/             # Flask API 层
    │   ├── routes/      # 路由蓝图
    │   ├── controllers/ # 业务逻辑
    │   └── middleware/  # JWT 认证中间件
    └── utils/           # 工具模块
        ├── request_handler.py  # HTTP 请求封装
        ├── parser.py           # 数据解析器
        ├── database.py         # 数据库连接
        └── logger.py           # 日志工具
```

## 关键约定

### 1. 配置管理
- **所有配置通过环境变量**，`config.py` 的 `Config` 类从 `.env` 读取
- 开发模式：设置 `DEV_MODE=true`，`SKIP_DB=true` 可跳过数据库连接
- Redis 键名前缀：`jd_crawler:task_queue`、`jd_crawler:failed_queue`

### 2. 爬虫使用模式
- **测试模式**：`python -m jd_crawler.main --mode test`
- **独立模式**：`python -m jd_crawler.main --mode standalone --sku-file data/sku_list.txt`
- **队列模式**：需要 Redis，`python -m jd_crawler.main --mode queue`

### 3. Cookie 管理
- Cookie 配置在 `data/cookies.json`
- 使用 `CookieManager` 类管理多账号轮换
- Cookie 失效时自动标记并切换到下一个账号

### 4. API 规范
- 基础路径：`/api/v1`
- 统一响应格式：`{"code": 0, "message": "success", "data": {...}}`
- 需认证的接口使用 `@token_required` 装饰器

### 5. 数据库操作模式
- 连接失败时返回 `None` 而非抛异常，调用方需检查
- MongoDB 集合名：`config.MONGO_COLLECTION`（默认 `products`）

## 开发工作流

### 本地启动（无 Docker）
```powershell
# 1. 运行设置脚本
.\setup_local.ps1

# 2. 配置 Cookie（编辑 data/cookies.json）

# 3. 测试爬虫
python test_crawler.py

# 4. 启动 API 服务
python start_api.py
```

### 常用命令
```powershell
# 独立模式爬取
python -m jd_crawler.main --mode standalone --sku 100012043978

# 从文件爬取
python -m jd_crawler.main --mode standalone --sku-file data/sku_list.txt

# 导出数据
python export_data.py --format csv --output output/products.csv
```

## 添加新爬虫的模式

1. 在 `jd_crawler/spiders/` 创建爬虫类
2. 继承或参考 `ProductSpider` 的接口设计
3. 在 `__init__.py` 中导出
4. 核心方法：`crawl_product(sku)` 返回 `Dict`

## 注意事项

- **sys.path 处理**：多处使用 `sys.path.insert(0, ...)` 添加项目根目录
- **SKU 格式**：京东 SKU 为 6-15 位纯数字字符串
- **请求延迟**：默认 2 秒，通过 `config.REQUEST_DELAY` 配置
- **Cookie 必需**：大部分数据获取需要有效的登录 Cookie
