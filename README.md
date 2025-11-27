# 京东商品数据采集系统

一个基于 Python 的京东商品数据采集系统，支持单机和分布式部署。

## 🚀 快速开始

### 环境要求

- Python 3.9+
- Redis（可选，队列模式需要）
- MongoDB（可选，数据持久化需要）

### 安装依赖

```bash
pip install -r requirements.txt
```

### 首次运行

1. **运行环境设置脚本**（PowerShell）:
```powershell
.\setup_local.ps1
```

2. **配置 Cookie**（重要！）:
   - 登录京东网页版 (www.jd.com)
   - 按 F12 打开开发者工具
   - 在 Network 标签中刷新页面
   - 点击任意请求，复制 Request Headers 中的 Cookie 值
   - 编辑 `data/cookies.json`，将 Cookie 粘贴进去

3. **测试运行**:
```bash
python test_crawler.py
```

## 📖 使用方式

### 1. 测试模式（快速验证）

```bash
python -m jd_crawler.main --mode test
```

### 2. 独立模式（推荐新手使用）

从 SKU 文件读取:
```bash
python -m jd_crawler.main --mode standalone --sku-file data/sku_list.txt
```

指定 SKU 爬取:
```bash
python -m jd_crawler.main --mode standalone --sku 100012043978 100026751842
```

### 3. 队列模式（需要 Redis）

```bash
# 先初始化任务队列
python init_queue.py --file data/sku_list.txt

# 启动爬虫
python -m jd_crawler.main --mode queue
```

### 4. API 服务模式

```bash
python start_api.py
```

然后访问 http://localhost:5000/api/v1/

## 📁 项目结构

```
├── main.py                 # 根目录爬虫入口
├── start_api.py            # API 服务启动
├── test_crawler.py         # 测试脚本
├── config.py               # 配置管理
├── data/
│   ├── cookies.json        # Cookie 配置
│   └── sku_list.txt        # SKU 列表
├── jd_crawler/
│   ├── main.py             # 爬虫核心入口
│   ├── api/                # Flask API
│   ├── spiders/            # 爬虫实现
│   │   ├── product_spider.py   # 页面爬虫
│   │   └── api_spider.py       # API 爬虫
│   ├── middlewares/        # 中间件
│   │   ├── cookies.py      # Cookie 管理
│   │   └── proxy.py        # 代理管理
│   └── utils/              # 工具模块
│       ├── request_handler.py  # 请求处理
│       ├── parser.py       # 数据解析
│       ├── database.py     # 数据库连接
│       └── logger.py       # 日志工具
└── logs/                   # 日志目录
```

## ⚙️ 配置说明

### 环境变量 (.env)

```bash
# 开发模式（跳过数据库）
DEV_MODE=true
SKIP_DB=true

# Redis 配置
REDIS_HOST=localhost
REDIS_PORT=6379

# MongoDB 配置
MONGO_HOST=localhost
MONGO_PORT=27017
MONGO_DB=jd_product

# 爬虫配置
CRAWLER_THREADS=1
REQUEST_DELAY=2.0

# 代理配置（可选）
USE_PROXY=false
PROXY_API=
```

### Cookie 配置 (data/cookies.json)

```json
{
  "cookies": [
    {
      "id": "account_1",
      "username": "你的用户名",
      "cookie": "从浏览器复制的完整 Cookie 字符串",
      "note": "主账号"
    }
  ]
}
```

## 📝 获取 Cookie 的方法

1. 打开 Chrome 浏览器，登录 www.jd.com
2. 按 F12 打开开发者工具
3. 切换到 Network（网络）标签
4. 刷新页面
5. 点击第一个请求（通常是 www.jd.com）
6. 在右侧 Headers 中找到 Request Headers
7. 复制 Cookie 字段的完整值
8. 粘贴到 `data/cookies.json` 中

## ⚠️ 注意事项

1. **遵守京东使用条款**：本工具仅供学习研究使用
2. **控制请求频率**：默认 2 秒延迟，避免对服务器造成压力
3. **定期更新 Cookie**：Cookie 有效期有限，失效后需重新获取
4. **使用代理 IP**：大规模爬取建议使用代理 IP 轮换

## 🔧 常见问题

### Q: 爬取失败，显示"需要登录"
A: Cookie 已失效，请重新获取并更新 `data/cookies.json`

### Q: 连接超时
A: 检查网络连接，部分京东域名可能需要代理访问

### Q: 商品信息获取不完整
A: 京东部分数据需要 JavaScript 渲染，确保 Cookie 有效

## 📄 License

MIT License
