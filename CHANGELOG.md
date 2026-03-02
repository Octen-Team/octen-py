# 变更日志

本文档记录 Octen Python SDK 的所有重要变更。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

---

## [0.1.1] - 2026-03-02

### 🔒 安全修复
- **[严重]** 修复同步 HTTP 客户端的线程安全问题
  - 使用 `threading.local()` 为每个线程创建独立的 `httpx.Client` 实例
  - 现在可以安全地在多线程环境中使用同步客户端
  - 完全向后兼容，用户无需修改代码
  - 详见：`PERFORMANCE_FIXES.md`

### ⚡ 性能优化
- **JSON 解析优化**: 消除重复的 JSON 解析调用
  - `_handle_response()` 方法现在只解析 JSON 一次并重用结果
  - 减少 CPU 使用，提升响应处理速度约 10-15%
  - 同时优化了同步和异步 HTTP 客户端
  - 详见：`PERFORMANCE_FIXES.md`

### 🔧 内部改进
- 重构 `_extract_error_message()` 为 `_extract_error_message_from_data()`
- 改进连接池管理和清理逻辑
- 添加线程安全相关的测试用例

### 📚 文档
- 新增 `PERFORMANCE_FIXES.md` - 详细的修复报告
- 新增 `verify_fixes.py` - 自动化验证脚本
- 更新版本号到 0.1.1

### ⚠️ 升级建议
**强烈建议所有用户升级到此版本**，特别是在多线程环境中使用同步客户端的用户。

---

## [0.1.0] - 2026-03-01

### ✨ 新特性
- 🎉 首次发布 Octen Python SDK
- 完整的 Web Search API 支持
  - 支持语义搜索和关键词搜索
  - 灵活的过滤选项（域名、文本、时间范围）
  - 可配置的高亮和完整内容返回
- 完整的 Text Embeddings API 支持
  - 支持单文本和批量文本嵌入
  - 多种模型选择（0.6b/4b/8b）
  - 可配置的向量维度和输入类型
- 同步客户端 (`Octen`)
  - 简单易用的 API 接口
  - 支持上下文管理器
  - 连接池和长连接支持
- 异步客户端 (`AsyncOcten`)
  - 高性能异步 API
  - 支持并发请求
  - 异步上下文管理器
- HTTP/2 支持
  - 默认启用 HTTP/2 多路复用
  - 可配置的连接池参数
- 自动重试机制
  - 智能识别可重试错误（5xx, 429, 408）
  - 指数退避策略
  - 可配置的最大重试次数
- Pydantic v2 数据验证
  - 类型安全的请求和响应模型
  - 自动参数验证
  - IDE 友好的类型提示
- 完善的异常处理
  - 7 种自定义异常类型
  - 详细的错误消息和请求 ID
  - 保留原始响应数据用于调试
- 超时控制
  - 全局默认超时配置
  - 每个请求可独立设置超时
- 完整的文档和示例
  - 详细的 README
  - 快速开始指南
  - 多个实用示例
  - API 参考文档

### 📦 依赖
- `httpx >= 0.25.0` - HTTP 客户端
- `pydantic >= 2.0.0` - 数据验证
- Python >= 3.8

### 📝 文档
- `README.md` - 项目介绍和使用指南
- `QUICKSTART.md` - 快速开始
- `BUILD.md` - 构建和安装
- `CONTRIBUTING.md` - 贡献指南
- `examples/` - 示例代码目录
  - `basic_usage.py` - 基础用法
  - `advanced_usage.py` - 高级用法
  - `async_usage.py` - 异步用法

### 🧪 测试
- 单元测试覆盖
- 集成测试示例
- 结构验证脚本

---

## 链接

- [GitHub 仓库](https://github.com/octen-ai/octen-py-sdk)
- [问题跟踪](https://github.com/octen-ai/octen-py-sdk/issues)
- [API 文档](https://docs.octen.ai)
