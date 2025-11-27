# 京东智能爬虫系统 Pro v2.0

一个专业的京东电商数据采集系统，为电商运营者提供全面的商品数据分析能力。

## 🚀 功能特性

### 1. 搜索爬虫 (已完成 ✅)
- 关键词批量搜索
- 自动翻页
- 实时保存 CSV

### 2. 商品详情爬虫 (框架完成 ✅)
- 60+ 数据字段
- 价格体系（原价、促销价、优惠券）
- 规格参数
- SKU 变体
- 商品图片

### 3. 评论爬虫 (框架完成 ✅)
- 评论分页获取
- 好评/差评分类
- 情感分析
- 关键词提取

### 4. 店铺分析 (框架完成 ✅)
- 店铺评分
- 粉丝数据
- 商品列表

## 📁 项目结构

```
京东爬虫/
├── jd_spider_pro.py        # 🎯 主入口（智能爬虫系统）
├── edge_spider.py          # 基础搜索爬虫（已验证可用）
├── jd_crawler/
│   ├── models/
│   │   └── product.py      # 商品数据模型 (60+ 字段)
│   └── spiders/
│       ├── detail_spider.py  # 商品详情爬虫
│       ├── comment_spider.py # 评论爬虫
│       └── shop_spider.py    # 店铺爬虫
├── data/
│   └── keywords.txt        # 关键词列表
└── output/                 # 输出目录
```

## 🛠️ 快速开始

### 1. 安装依赖
```powershell
pip install playwright
playwright install chromium
```

### 2. 启动 Edge 浏览器
```powershell
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222
```

### 3. 登录京东
在打开的 Edge 中登录你的京东账号

### 4. 运行爬虫

**方式一：快速搜索（推荐）**
```powershell
python edge_spider.py
```

**方式二：智能系统（完整功能）**
```powershell
python jd_spider_pro.py
```

## 📊 数据字段

### 基础信息
| 字段 | 说明 |
|------|------|
| sku | 商品唯一标识 |
| name | 商品名称 |
| brand | 品牌 |
| category | 分类路径 |

### 价格信息
| 字段 | 说明 |
|------|------|
| current_price | 当前价格 |
| original_price | 原价/划线价 |
| plus_price | PLUS会员价 |
| discount_rate | 折扣率 |
| coupon_info | 优惠券信息 |
| promotion_tags | 促销标签 |

### 销售数据
| 字段 | 说明 |
|------|------|
| comment_count | 评论总数 |
| good_rate | 好评率 |
| good_count | 好评数 |
| bad_count | 差评数 |
| image_count | 晒图数 |
| hot_tags | 热门标签 |

### 店铺信息
| 字段 | 说明 |
|------|------|
| shop_name | 店铺名称 |
| shop_type | 店铺类型（自营/旗舰店/POP） |
| score_service | 服务评分 |
| score_delivery | 物流评分 |
| score_product | 商品评分 |
| follower_count | 粉丝数 |

### 商品规格
| 字段 | 说明 |
|------|------|
| specs | 规格参数字典 |
| variants | SKU变体列表 |
| main_images | 主图列表 |

## 📝 使用示例

### 批量搜索
编辑 `data/keywords.txt`，每行一个关键词：
```
手机
笔记本电脑
无线耳机
```

运行：
```powershell
python edge_spider.py
# 选择 2 - 批量爬取
```

### 获取商品详情
```python
from jd_crawler.spiders.detail_spider import ProductDetailSpider

# page 是 Playwright page 对象
spider = ProductDetailSpider(page)
product = spider.crawl_product("100012043978")

print(product.name)
print(product.price.current_price)
print(product.sales.comment_count)
```

### 获取评论
```python
from jd_crawler.spiders.comment_spider import CommentSpider

spider = CommentSpider(page)
result = spider.crawl_and_analyze("100012043978", max_pages=10)

print(result['analysis']['positive_keywords'])
print(result['analysis']['negative_keywords'])
```

## ⚠️ 注意事项

1. **保持登录状态** - 京东大部分数据需要登录才能获取
2. **控制爬取速度** - 系统已内置随机延迟，避免被封
3. **定期刷新Cookie** - 长时间运行可能需要重新登录
4. **详情页结构** - 京东页面结构经常更新，如遇问题请反馈

## 🔧 问题排查

### 连接失败
1. 确保 Edge 使用 `--remote-debugging-port=9222` 启动
2. 确保没有其他程序占用 9222 端口

### 数据为空
1. 检查是否登录京东
2. 检查页面是否被重定向
3. 可能需要更新选择器

### 被反爬
1. 降低爬取速度
2. 更换账号
3. 等待一段时间后重试

## 📈 后续开发计划

- [ ] 价格历史监控
- [ ] 竞品分析报告
- [ ] 自动化报表生成
- [ ] API 接口服务
- [ ] Web 管理界面

---

**版本**: 2.0.0  
**更新日期**: 2025-11-28
