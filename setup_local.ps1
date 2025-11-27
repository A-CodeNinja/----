# 京东爬虫本地启动脚本 (PowerShell)
# 用于在没有 Docker 的环境下运行爬虫

Write-Host "=" * 60
Write-Host "京东商品爬虫 - 本地启动脚本"
Write-Host "=" * 60

# 设置项目根目录
$PROJECT_ROOT = $PSScriptRoot
Set-Location $PROJECT_ROOT

# 检查 Python 环境
Write-Host "`n[1/5] 检查 Python 环境..."
try {
    $pythonVersion = python --version 2>&1
    Write-Host "Python 版本: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "错误: 未找到 Python，请先安装 Python 3.9+" -ForegroundColor Red
    exit 1
}

# 检查虚拟环境
Write-Host "`n[2/5] 检查虚拟环境..."
if (Test-Path "venv") {
    Write-Host "激活虚拟环境..." -ForegroundColor Yellow
    & ".\venv\Scripts\Activate.ps1"
} else {
    Write-Host "虚拟环境不存在，使用全局 Python 环境" -ForegroundColor Yellow
}

# 检查依赖
Write-Host "`n[3/5] 检查依赖..."
$missingPackages = @()
$requiredPackages = @("requests", "redis", "pymongo", "flask", "beautifulsoup4", "lxml")

foreach ($pkg in $requiredPackages) {
    try {
        python -c "import $($pkg.Replace('-', '_').Split('[')[0])" 2>$null
    } catch {
        $missingPackages += $pkg
    }
}

if ($missingPackages.Count -gt 0) {
    Write-Host "安装缺失的依赖: $($missingPackages -join ', ')" -ForegroundColor Yellow
    pip install $missingPackages -q
}
Write-Host "依赖检查完成" -ForegroundColor Green

# 创建必要目录
Write-Host "`n[4/5] 创建目录结构..."
$directories = @("logs", "data", "output", "config")
foreach ($dir in $directories) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
        Write-Host "  创建目录: $dir"
    }
}

# 检查配置文件
Write-Host "`n[5/5] 检查配置文件..."
if (-not (Test-Path ".env")) {
    Write-Host "创建默认 .env 配置文件..." -ForegroundColor Yellow
    @"
# 京东爬虫配置文件

# 开发模式（跳过数据库连接）
DEV_MODE=true
SKIP_DB=true

# Redis 配置（本地运行可选）
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=

# MongoDB 配置（本地运行可选）
MONGO_HOST=localhost
MONGO_PORT=27017
MONGO_DB=jd_product
MONGO_COLLECTION=products
MONGO_USER=
MONGO_PASSWORD=

# 爬虫配置
CRAWLER_THREADS=1
REQUEST_DELAY=2.0
RETRY_TIMES=3
TIMEOUT=30

# 代理配置（可选）
USE_PROXY=false
PROXY_API=

# 日志级别
LOG_LEVEL=INFO
"@ | Out-File -FilePath ".env" -Encoding UTF8
    Write-Host "  已创建 .env 文件，请根据需要修改配置" -ForegroundColor Green
}

# 检查 Cookie 配置
if (-not (Test-Path "data\cookies.json")) {
    Write-Host "创建 Cookie 配置模板..." -ForegroundColor Yellow
    @"
{
  "cookies": [
    {
      "id": "account_1",
      "username": "你的京东用户名",
      "cookie": "在这里粘贴从浏览器复制的完整 Cookie 字符串",
      "note": "主账号"
    }
  ]
}
"@ | Out-File -FilePath "data\cookies.json" -Encoding UTF8
    Write-Host "  已创建 data\cookies.json 模板" -ForegroundColor Green
    Write-Host "  请编辑该文件，填入真实的京东 Cookie" -ForegroundColor Yellow
}

# 检查 SKU 列表
if (-not (Test-Path "data\sku_list.txt")) {
    Write-Host "创建 SKU 列表模板..." -ForegroundColor Yellow
    @"
# 京东商品 SKU 列表
# 每行一个 SKU，# 开头的行是注释
# SKU 是商品链接中的数字，例如 https://item.jd.com/100012043978.html 的 SKU 是 100012043978

# 示例 SKU（可以删除）
100012043978
100026751842
"@ | Out-File -FilePath "data\sku_list.txt" -Encoding UTF8
    Write-Host "  已创建 data\sku_list.txt 模板" -ForegroundColor Green
}

Write-Host "`n" + "=" * 60
Write-Host "环境准备完成！" -ForegroundColor Green
Write-Host "=" * 60

Write-Host "`n可用的运行命令:"
Write-Host ""
Write-Host "  1. 测试模式（快速测试，爬取单个商品）:" -ForegroundColor Cyan
Write-Host "     python -m jd_crawler.main --mode test"
Write-Host ""
Write-Host "  2. 独立模式（从 SKU 文件读取）:" -ForegroundColor Cyan
Write-Host "     python -m jd_crawler.main --mode standalone --sku-file data\sku_list.txt"
Write-Host ""
Write-Host "  3. 指定 SKU 爬取:" -ForegroundColor Cyan
Write-Host "     python -m jd_crawler.main --mode standalone --sku 100012043978 100026751842"
Write-Host ""
Write-Host "  4. 启动 API 服务:" -ForegroundColor Cyan
Write-Host "     python start_api.py"
Write-Host ""
Write-Host "  5. 队列模式（需要 Redis）:" -ForegroundColor Cyan
Write-Host "     python -m jd_crawler.main --mode queue"
Write-Host ""

Write-Host "`n提示:" -ForegroundColor Yellow
Write-Host "  - 首次运行前请编辑 data\cookies.json 填入京东 Cookie"
Write-Host "  - Cookie 获取方法：登录京东网页版 -> F12 开发者工具 -> Network -> 复制 Cookie"
Write-Host "  - 如果遇到反爬，请考虑添加代理或降低请求频率"
Write-Host ""
