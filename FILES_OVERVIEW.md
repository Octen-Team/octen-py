# Octen Python SDK - 文件总览

本文档列出了项目中所有文件及其用途。

## 📁 项目结构

```
octen_py_sdk/
├── 📦 octen/                           # 主包（核心代码）
│   ├── __init__.py                     # 包入口，导出公共 API
│   ├── version.py                      # 版本信息（v0.1.0）
│   ├── client.py                       # 同步客户端（Octen）
│   ├── async_client.py                 # 异步客户端（AsyncOcten）
│   │
│   ├── 🔧 core/                        # 核心请求层
│   │   ├── __init__.py                 # 核心模块导出
│   │   ├── exceptions.py               # 自定义异常类（7个异常）
│   │   ├── http_client.py              # 同步 HTTP 客户端（HTTPClient）
│   │   ├── async_http_client.py        # 异步 HTTP 客户端（AsyncHTTPClient）
│   │   └── retry.py                    # 重试逻辑（RetryHandler + AsyncRetryHandler）
│   │
│   ├── 📊 models/                      # 数据模型层（Pydantic）
│   │   ├── __init__.py                 # 模型导出
│   │   ├── base.py                     # 基础模型（OctenBaseModel）
│   │   ├── search.py                   # Search API 模型（4个类）
│   │   └── embedding.py                # Embedding API 模型（3个类）
│   │
│   ├── 🎯 resources/                   # 业务资源层
│   │   ├── __init__.py                 # 资源导出
│   │   ├── base.py                     # 资源基类（Resource）
│   │   ├── search.py                   # Search 资源（SearchResource）
│   │   └── embedding.py                # Embedding 资源（EmbeddingResource）
│   │
│   └── 🛠️ utils/                        # 工具模块
│       ├── __init__.py                 # 工具导出
│       └── constants.py                # 常量定义（API 端点、配置等）
│
├── 🧪 tests/                           # 测试套件
│   ├── __init__.py                     # 测试包
│   ├── test_client.py                  # 客户端测试（5个测试）
│   ├── test_search.py                  # Search API 测试（8个测试）
│   └── test_embedding.py               # Embedding API 测试（9个测试）
│
├── 📚 examples/                        # 示例代码
│   ├── basic_usage.py                  # 基础用法（4个示例）
│   ├── advanced_usage.py               # 高级用法（8个示例）
│   └── async_usage.py                  # 异步用法（5个示例）
│
├── 📖 docs/                            # 文档（Markdown）
│   ├── README.md                       # 项目主文档（完整特性和 API 文档）
│   ├── QUICKSTART.md                   # 快速开始指南
│   ├── BUILD.md                        # 构建和发布指南
│   ├── CONTRIBUTING.md                 # 贡献指南
│   ├── PROJECT_SUMMARY.md              # 项目总结
│   ├── CHECKLIST.md                    # 完成检查清单
│   └── FILES_OVERVIEW.md               # 本文档
│
├── ⚙️ config/                          # 配置文件
│   ├── pyproject.toml                  # 项目配置（依赖、构建、工具）
│   ├── requirements.txt                # 依赖列表
│   ├── MANIFEST.in                     # 打包清单
│   └── .gitignore                      # Git 忽略规则
│
├── 📄 meta/                            # 元文件
│   ├── LICENSE                         # MIT 许可证
│   └── verify_structure.py            # 结构验证脚本
│
└── README.md                           # 根目录 README（指向文档）
```

## 📊 文件统计

### 按类型
- Python 代码: 27 个文件
- Markdown 文档: 6 个文件
- 配置文件: 4 个文件
- 总计: 37+ 个文件

### 按功能模块
- 核心层 (core/): 5 个文件
- 数据模型 (models/): 4 个文件
- 业务资源 (resources/): 4 个文件
- 客户端层: 3 个文件
- 测试: 4 个文件
- 示例: 3 个文件
- 文档: 7 个文件
- 配置: 4 个文件

## 🔑 关键文件说明

### 核心实现

#### `octen/client.py` (同步客户端)
- **功能**: 用户主要接口，整合所有资源
- **类**: `Octen`
- **特性**: 上下文管理器、连接池、自动重试
- **代码行**: ~120 行

#### `octen/async_client.py` (异步客户端)
- **功能**: 异步版本的客户端接口
- **类**: `AsyncOcten`, `AsyncSearchResource`, `AsyncEmbeddingResource`
- **特性**: 异步上下文管理器、并发支持
- **代码行**: ~170 行

#### `octen/core/http_client.py` (HTTP 客户端)
- **功能**: 底层 HTTP 通信
- **类**: `HTTPClient`
- **特性**: 连接池、HTTP/2、重试、错误处理
- **代码行**: ~210 行

#### `octen/core/exceptions.py` (异常定义)
- **功能**: 自定义异常类
- **类**: 7 个异常类
- **代码行**: ~80 行

#### `octen/core/retry.py` (重试逻辑)
- **功能**: 智能重试机制
- **类**: `RetryHandler`, `AsyncRetryHandler`
- **特性**: 指数退避、可重试状态码判断
- **代码行**: ~140 行

### 数据模型

#### `octen/models/search.py` (Search 模型)
- **功能**: Search API 的请求/响应模型
- **类**: `SearchRequest`, `SearchResponse`, `HighlightOptions`, `FullContentOptions`
- **特性**: Pydantic 验证、属性访问器
- **代码行**: ~180 行

#### `octen/models/embedding.py` (Embedding 模型)
- **功能**: Embedding API 的请求/响应模型
- **类**: `EmbeddingRequest`, `EmbeddingResponse`, `EmbeddingObject`
- **特性**: 批量处理、便捷方法
- **代码行**: ~120 行

### 业务资源

#### `octen/resources/search.py` (Search 资源)
- **功能**: Search API 的业务逻辑封装
- **类**: `SearchResource`
- **方法**: `search()`, `simple_search()`
- **代码行**: ~100 行

#### `octen/resources/embedding.py` (Embedding 资源)
- **功能**: Embedding API 的业务逻辑封装
- **类**: `EmbeddingResource`
- **方法**: `create()`, `embed_query()`, `embed_documents()`
- **代码行**: ~120 行

### 配置文件

#### `pyproject.toml` (项目配置)
- **内容**:
  - 项目元数据（名称、版本、作者）
  - 依赖声明（httpx, pydantic）
  - 开发依赖（pytest, black, ruff, mypy）
  - 工具配置（black, ruff, mypy, pytest）
- **行数**: ~150 行

#### `requirements.txt` (依赖列表)
- **内容**:
  - httpx>=0.25.0
  - pydantic>=2.0.0
- **行数**: ~10 行

### 文档文件

#### `README.md` (主文档)
- **内容**:
  - 项目介绍
  - 特性列表
  - 安装说明
  - 快速开始
  - API 文档
  - 错误处理
  - 示例代码
- **行数**: ~400 行

#### `QUICKSTART.md` (快速开始)
- **内容**: 最小化的入门指南
- **行数**: ~100 行

#### `BUILD.md` (构建指南)
- **内容**: 开发、构建、发布流程
- **行数**: ~200 行

## 💻 代码规模

### 总体统计
```
核心代码:       ~1,500 行
测试代码:       ~400 行
示例代码:       ~400 行
文档:           ~2,000 行
配置:           ~200 行
-----------------------------------
总计:           ~4,500 行
```

### 模块大小（按行数）
1. `http_client.py` - 210 行（最大）
2. `async_http_client.py` - 200 行
3. `search.py` (models) - 180 行
4. `async_client.py` - 170 行
5. `retry.py` - 140 行

## 📦 依赖关系

### 运行时依赖
```
httpx (>=0.25.0)
  └─ HTTP/2 支持
  └─ 连接池
  └─ 异步支持

pydantic (>=2.0.0)
  └─ 数据验证
  └─ 类型安全
```

### 开发依赖
```
pytest (>=7.0.0)         # 测试框架
pytest-asyncio           # 异步测试
pytest-cov               # 覆盖率
black (>=23.0.0)         # 代码格式化
ruff (>=0.1.0)           # Linting
mypy (>=1.0.0)           # 类型检查
build                    # 构建工具
twine                    # PyPI 发布
```

## 🎯 实现完整度

### ✅ 已完成 (100%)
- [x] 同步客户端
- [x] 异步客户端
- [x] Search API 完整支持
- [x] Embedding API 完整支持
- [x] 数据验证
- [x] 错误处理
- [x] 重试机制
- [x] 连接池
- [x] HTTP/2
- [x] 基础测试
- [x] 示例代码
- [x] 完整文档

### 📋 可选增强
- [ ] 更多单元测试
- [ ] 集成测试
- [ ] 性能测试
- [ ] CI/CD 配置
- [ ] Sphinx 文档

## 🚀 使用入口

### 主要导入
```python
from octen import Octen, AsyncOcten
from octen import (
    OctenError,
    OctenAPIError,
    HighlightOptions,
    FullContentOptions,
)
```

### 文件入口点
- **同步**: `octen/client.py` → `Octen`
- **异步**: `octen/async_client.py` → `AsyncOcten`
- **包入口**: `octen/__init__.py` → 公共 API

## 📝 许可证

所有源代码文件采用 MIT 许可证，详见 `LICENSE` 文件。

---

**最后更新**: 2024
**SDK 版本**: 0.1.0
**Python 支持**: >=3.8
