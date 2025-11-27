# 京东爬虫 API 设计文档

## 1. API 概述

本文档定义京东爬虫系统的 RESTful API 接口规范，提供对爬虫服务的远程控制和管理能力。

### 1.1 基本信息

- **Base URL**: `/api/v1`
- **协议**: HTTP/HTTPS
- **认证**: JWT Token (可选)
- **响应格式**: JSON
- **错误处理**: 标准HTTP状态码 + JSON错误信息

### 1.2 通用响应格式

```json
{
  "code": 0,                  // 业务状态码，0表示成功，非0表示失败
  "message": "success",      // 响应消息
  "data": { ... }             // 响应数据
}
```

### 1.3 错误响应格式

```json
{
  "code": 400,                // HTTP状态码
  "message": "参数错误",      // 错误描述
  "error": "Invalid parameter"
}
```

## 2. 爬虫控制 API

### 2.1 启动爬虫

**URL**: `/crawler/start`
**Method**: `POST`
**功能**: 启动爬虫服务

**请求参数**:
| 名称 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| threads | int | 否 | 10 | 爬虫线程数 |
| delay | float | 否 | 2.0 | 请求延迟(秒) |
| start_mode | string | 否 | "normal" | 启动模式(normal/full/retry) |

**请求示例**:
```json
{
  "threads": 5,
  "delay": 3.0,
  "start_mode": "normal"
}
```

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "crawler_id": "crawler_20241121_100000",
    "status": "starting",
    "threads": 5,
    "delay": 3.0,
    "start_time": "2024-11-21T10:00:00Z"
  }
}
```

### 2.2 停止爬虫

**URL**: `/crawler/stop`
**Method**: `POST`
**功能**: 停止爬虫服务

**请求参数**:
| 名称 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| force | boolean | 否 | false | 是否强制停止 |

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "status": "stopping",
    "stopped_at": "2024-11-21T10:05:00Z"
  }
}
```

### 2.3 获取爬虫状态

**URL**: `/crawler/status`
**Method**: `GET`
**功能**: 查询爬虫运行状态

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "status": "running",        // running, stopped, paused, error
    "start_time": "2024-11-21T10:00:00Z",
    "uptime": "00:30:00",      // 运行时间
    "stats": {
      "total_tasks": 100,
      "completed_tasks": 30,
      "failed_tasks": 5,
      "pending_tasks": 65,
      "current_speed": 10,      // 每分钟任务数
      "average_time": 2.5       // 平均任务耗时(秒)
    },
    "config": {
      "threads": 5,
      "delay": 3.0,
      "running_mode": "normal"
    }
  }
}
```

### 2.4 暂停爬虫

**URL**: `/crawler/pause`
**Method**: `POST`
**功能**: 暂停爬虫服务

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "status": "paused",
    "paused_at": "2024-11-21T10:15:00Z"
  }
}
```

### 2.5 恢复爬虫

**URL**: `/crawler/resume`
**Method**: `POST`
**功能**: 恢复已暂停的爬虫服务

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "status": "running",
    "resumed_at": "2024-11-21T10:20:00Z"
  }
}
```

## 3. 任务管理 API

### 3.1 添加爬取任务

**URL**: `/tasks`
**Method**: `POST`
**功能**: 添加商品爬取任务

**请求参数**:
| 名称 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| skus | array | 否 | - | SKU列表 |
| file_url | string | 否 | - | 包含SKU的文件URL |
| keyword | string | 否 | - | 搜索关键词 |
| page_count | int | 否 | 1 | 搜索结果页数 |
| priority | int | 否 | 10 | 任务优先级(1-100) |

**请求示例**:
```json
{
  "skus": ["1000123456", "1000234567"],
  "priority": 50
}
```

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "task_id": "task_20241121_100000",
    "added_count": 2,
    "duplicate_count": 0,
    "task_queue_size": 102
  }
}
```

### 3.2 批量添加SKU任务

**URL**: `/tasks/skus`
**Method**: `POST`
**功能**: 批量添加SKU任务（支持大量数据）

**请求示例**:
```json
{
  "skus": ["1000123456", "1000234567", "1000345678"],
  "batch_size": 1000,
  "priority": 30
}
```

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "batch_id": "batch_20241121_100000",
    "total_skus": 3,
    "added_skus": 3,
    "queued_batches": 1
  }
}
```

### 3.3 获取任务队列状态

**URL**: `/tasks/queue`
**Method**: `GET`
**功能**: 获取任务队列状态

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "pending_tasks": 100,
    "processing_tasks": 5,
    "failed_tasks": 10,
    "completed_tasks": 90,
    "queue_depth": {
      "high_priority": 30,
      "medium_priority": 50,
      "low_priority": 20
    }
  }
}
```

### 3.4 查询失败任务

**URL**: `/tasks/failed`
**Method**: `GET`
**功能**: 查询失败的任务列表

**查询参数**:
| 名称 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| page | int | 否 | 1 | 页码 |
| page_size | int | 否 | 20 | 每页数量 |
| error_type | string | 否 | - | 错误类型筛选 |
| retry_count_max | int | 否 | - | 最大重试次数筛选 |

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "total": 10,
    "page": 1,
    "page_size": 20,
    "tasks": [
      {
        "task_id": "task_1",
        "sku": "1000123456",
        "error_type": "captcha",
        "error_message": "验证码处理失败",
        "retry_count": 2,
        "last_attempt": "2024-11-21T09:50:00Z",
        "priority": 50
      }
    ]
  }
}
```

### 3.5 重试失败任务

**URL**: `/tasks/retry`
**Method**: `POST`
**功能**: 重试失败的任务

**请求参数**:
| 名称 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| task_ids | array | 否 | - | 特定任务ID列表 |
| all | boolean | 否 | false | 是否重试所有失败任务 |
| error_type | string | 否 | - | 按错误类型筛选 |
| max_retry_count | int | 否 | 3 | 最大重试次数 |

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "retried_count": 5,
    "remaining_failed_count": 5
  }
}
```

### 3.6 删除任务

**URL**: `/tasks/{task_id}`
**Method**: `DELETE`
**功能**: 删除指定任务

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "deleted": true
  }
}
```

## 4. 数据查询 API

### 4.1 查询商品数据

**URL**: `/products`
**Method**: `GET`
**功能**: 查询爬取的商品数据

**查询参数**:
| 名称 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| sku | string | 否 | - | 商品SKU |
| keyword | string | 否 | - | 关键词搜索 |
| page | int | 否 | 1 | 页码 |
| page_size | int | 否 | 20 | 每页数量 |
| sort_by | string | 否 | "crawled_at" | 排序字段 |
| sort_order | string | 否 | "desc" | 排序方向(asc/desc) |
| min_price | float | 否 | - | 最低价格 |
| max_price | float | 否 | - | 最高价格 |
| crawled_since | string | 否 | - | 爬取时间过滤 |

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "total": 100,
    "page": 1,
    "page_size": 20,
    "products": [
      {
        "_id": "6555a1b2c3d4e5f6a7b8c9d0",
        "sku": "1000123456",
        "name": "商品名称",
        "price": 999.00,
        "original_price": 1299.00,
        "stock": 100,
        "brand": "品牌名称",
        "category": "商品分类",
        "image_url": "https://img10.360buyimg.com/n7/jfs/t1/1234/567/89012/abcdefg/1234567890.jpg",
        "url": "https://item.jd.com/1000123456.html",
        "crawled_at": "2024-11-21T09:00:00Z",
        "updated_at": "2024-11-21T09:00:00Z"
      }
    ]
  }
}
```

### 4.2 获取单个商品详情

**URL**: `/products/{sku}`
**Method**: `GET`
**功能**: 获取单个商品的详细信息

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "_id": "6555a1b2c3d4e5f6a7b8c9d0",
    "sku": "1000123456",
    "name": "商品名称",
    "price": 999.00,
    "original_price": 1299.00,
    "stock": 100,
    "brand": "品牌名称",
    "category": "商品分类",
    "specifications": {
      "颜色": "黑色",
      "尺寸": "M",
      "材质": "棉质"
    },
    "images": ["url1", "url2", "url3"],
    "description": "商品详细描述...",
    "reviews_count": 1234,
    "rating": 4.8,
    "shop_info": {
      "name": "店铺名称",
      "id": "shop12345",
      "score": 4.9
    },
    "crawled_at": "2024-11-21T09:00:00Z",
    "updated_at": "2024-11-21T09:00:00Z"
  }
}
```

### 4.3 导出商品数据

**URL**: `/products/export`
**Method**: `GET`
**功能**: 导出商品数据

**查询参数**:
| 名称 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| format | string | 否 | "json" | 导出格式(json/csv) |
| skus | string | 否 | - | SKU列表，逗号分隔 |
| keyword | string | 否 | - | 关键词搜索 |
| crawled_since | string | 否 | - | 爬取时间过滤 |

**响应**: 返回文件流

## 5. 系统管理 API

### 5.1 获取系统状态

**URL**: `/system/status`
**Method**: `GET`
**功能**: 获取系统运行状态

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "system": {
      "cpu_usage": 0.3,
      "memory_usage": 0.5,
      "disk_usage": 0.2,
      "uptime": "10d 05h 30m"
    },
    "services": {
      "redis": {
        "status": "connected",
        "version": "6.2.5",
        "memory_usage": "100MB"
      },
      "mongodb": {
        "status": "connected",
        "version": "5.0.5",
        "collections": 5,
        "documents": 10000
      }
    },
    "api": {
      "version": "1.0.0",
      "requests_count": 1000,
      "error_rate": 0.01
    }
  }
}
```

### 5.2 获取系统配置

**URL**: `/system/config`
**Method**: `GET`
**功能**: 获取当前系统配置

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "crawler": {
      "max_threads": 50,
      "default_delay": 2.0,
      "max_retries": 3
    },
    "proxy": {
      "enabled": false,
      "api_url": ""
    },
    "captcha": {
      "api_key": "",
      "timeout": 60
    },
    "logging": {
      "level": "INFO",
      "rotation": "10MB"
    }
  }
}
```

### 5.3 更新系统配置

**URL**: `/system/config`
**Method**: `PUT`
**功能**: 更新系统配置（需要管理员权限）

**请求示例**:
```json
{
  "crawler": {
    "default_delay": 3.0
  },
  "logging": {
    "level": "DEBUG"
  }
}
```

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "updated": true,
    "restart_required": false
  }
}
```

## 6. API 认证与安全

### 6.1 认证方式

- **JWT Token 认证**：使用 JSON Web Token 进行身份验证
- **API Key 认证**：简单的 API Key 验证（可选）

### 6.2 获取 Token

**URL**: `/auth/token`
**Method**: `POST`

**请求参数**:
| 名称 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| username | string | 是 | - | 用户名 |
| password | string | 是 | - | 密码 |

**响应示例**:
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "Bearer",
    "expires_in": 3600,
    "user": {
      "id": "user123",
      "username": "admin",
      "role": "admin"
    }
  }
}
```

### 6.3 权限控制

API 权限分为以下几个级别：
- **public**: 无需认证即可访问的接口
- **user**: 普通用户权限
- **admin**: 管理员权限

## 7. 速率限制

- **公共接口**: 60 次/分钟
- **认证接口**: 300 次/分钟
- **管理员接口**: 600 次/分钟

## 8. WebSocket 支持

提供 WebSocket 接口用于实时监控爬虫状态：

**URL**: `/ws/status`

**消息格式**:
```json
{
  "type": "status_update",
  "data": {
    "status": "running",
    "stats": {
      "completed_tasks": 30,
      "pending_tasks": 70,
      "speed": 10
    },
    "timestamp": "2024-11-21T10:00:00Z"
  }
}
```

---

本 API 设计文档定义了京东爬虫系统的标准接口规范，为系统集成和前端开发提供指导。