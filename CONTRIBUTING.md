# 贡献指南

感谢您对 Octen Python SDK 的贡献！

## 开发环境设置

1. **克隆仓库**

```bash
git clone https://github.com/octen/octen-python-sdk.git
cd octen-python-sdk
```

2. **安装开发依赖**

```bash
pip install -e ".[dev]"
```

3. **运行测试**

```bash
pytest tests/
```

## 代码规范

### 格式化

使用 Black 进行代码格式化：

```bash
black octen/
```

### Linting

使用 Ruff 进行代码检查：

```bash
ruff check octen/ --fix
```

### 类型检查

使用 MyPy 进行类型检查：

```bash
mypy octen/
```

## 提交代码

1. **创建分支**

```bash
git checkout -b feature/your-feature-name
```

2. **编写代码和测试**

- 确保所有测试通过
- 添加新功能的测试
- 更新文档（如果需要）

3. **提交变更**

```bash
git add .
git commit -m "feat: add your feature description"
```

提交消息格式：
- `feat:` 新功能
- `fix:` 修复 bug
- `docs:` 文档更新
- `test:` 测试相关
- `refactor:` 代码重构
- `style:` 代码格式调整
- `chore:` 构建/工具相关

4. **推送并创建 Pull Request**

```bash
git push origin feature/your-feature-name
```

然后在 GitHub 上创建 Pull Request。

## 代码审查

所有 Pull Request 都需要经过代码审查。请确保：

- 代码符合项目风格
- 包含适当的测试
- 文档已更新
- 所有 CI 检查通过

## 问题报告

如果您发现 bug 或有功能建议，请在 GitHub Issues 中提交。

提交 Issue 时请包含：
- 问题描述
- 复现步骤
- 期望行为
- 实际行为
- 环境信息（Python 版本、OS 等）

## 许可证

通过贡献代码，您同意您的贡献将按照 MIT 许可证发布。
