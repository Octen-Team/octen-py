# PyPI 上传指南

本文档提供将 Octen Python SDK 上传到 PyPI 的详细步骤。

---

## 📦 包信息

- **包名**: `octen`
- **版本**: `0.1.1`
- **分发包**:
  - `dist/octen-0.1.1-py3-none-any.whl` (28KB) - Wheel 包
  - `dist/octen-0.1.1.tar.gz` (26KB) - 源码包

---

## ✅ 构建完成

包已成功构建并通过所有验证：

```bash
✅ Checking dist/octen-0.1.1-py3-none-any.whl: PASSED
✅ Checking dist/octen-0.1.1.tar.gz: PASSED
```

---

## 🚀 上传步骤

### 方法 1: 上传到 PyPI（正式环境）

#### 1. 注册 PyPI 账号
如果还没有账号，请访问 https://pypi.org/account/register/ 注册。

#### 2. 创建 API Token（推荐）
1. 登录 PyPI: https://pypi.org/
2. 进入账号设置: https://pypi.org/manage/account/
3. 滚动到 "API tokens" 部分
4. 点击 "Add API token"
5. 设置 Token 名称（如 "octen-sdk-upload"）
6. 选择作用域：
   - 推荐：选择 "Scope to project" 并输入 "octen"（首次上传后）
   - 或选择 "Scope to account"（用于首次上传）
7. 复制生成的 Token（格式：`pypi-...`）

#### 3. 配置认证信息

**选项 A: 使用 Token（推荐）**

创建或编辑 `~/.pypirc` 文件：

```ini
[pypi]
username = __token__
password = pypi-your-token-here
```

**选项 B: 使用用户名密码（不推荐）**

```ini
[pypi]
username = your-username
password = your-password
```

**重要**: 设置文件权限
```bash
chmod 600 ~/.pypirc
```

#### 4. 上传到 PyPI

```bash
# 上传所有分发包
python -m twine upload dist/*

# 或者手动输入认证信息
python -m twine upload dist/* --username __token__ --password pypi-your-token-here
```

上传成功后，包将在以下地址可用：
- **PyPI 页面**: https://pypi.org/project/octen/
- **安装命令**: `pip install octen`

---

### 方法 2: 先上传到 TestPyPI（测试环境，推荐）

在正式上传之前，建议先上传到 TestPyPI 进行测试。

#### 1. 注册 TestPyPI 账号
访问 https://test.pypi.org/account/register/

#### 2. 创建 TestPyPI Token
1. 登录 TestPyPI: https://test.pypi.org/
2. 进入账号设置: https://test.pypi.org/manage/account/
3. 创建 API token（步骤同上）

#### 3. 配置 TestPyPI 认证

编辑 `~/.pypirc`：

```ini
[testpypi]
repository = https://test.pypi.org/legacy/
username = __token__
password = pypi-your-test-token-here

[pypi]
username = __token__
password = pypi-your-production-token-here
```

#### 4. 上传到 TestPyPI

```bash
python -m twine upload --repository testpypi dist/*
```

#### 5. 从 TestPyPI 测试安装

```bash
# 安装测试版本
pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ octen

# 测试导入
python -c "from octen import Octen; print('Import successful!')"
```

**注意**: 使用 `--extra-index-url` 是因为依赖（httpx, pydantic）在正式 PyPI 上。

#### 6. 确认无误后上传到正式 PyPI

```bash
python -m twine upload dist/*
```

---

## 📋 上传前检查清单

在上传之前，请确认：

- ✅ 版本号已更新（当前：0.1.1）
- ✅ CHANGELOG.md 已更新
- ✅ README.md 完整且准确
- ✅ 所有测试通过
- ✅ `twine check dist/*` 通过
- ✅ 依赖声明正确（httpx[http2], pydantic>=2.0.0）
- ✅ 许可证文件包含在包中
- ✅ 已清理 __pycache__ 和 .pyc 文件
- ✅ Git 已提交所有更改

---

## 🔄 版本更新流程

未来发布新版本时：

### 1. 更新版本号

```bash
# 编辑 octen/version.py
# 编辑 pyproject.toml
```

### 2. 更新 CHANGELOG.md

记录所有更改。

### 3. 提交更改

```bash
git add .
git commit -m "release: v0.x.x"
git tag v0.x.x
git push origin main --tags
```

### 4. 清理旧构建

```bash
rm -rf dist/ build/ *.egg-info
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
```

### 5. 重新构建

```bash
python -m build
```

### 6. 检查和上传

```bash
python -m twine check dist/*
python -m twine upload --repository testpypi dist/*  # 先测试
python -m twine upload dist/*  # 正式上传
```

---

## 🛠️ 常见问题

### Q: 上传失败，提示 "File already exists"

A: PyPI 不允许覆盖已上传的版本。需要：
1. 增加版本号
2. 重新构建
3. 重新上传

### Q: 如何删除已上传的版本？

A:
1. 登录 PyPI
2. 进入项目管理页面
3. 选择要删除的版本
4. 注意：删除的版本号不能再次使用

### Q: 上传速度很慢怎么办？

A:
- 使用国内网络可能较慢，考虑使用代理
- 或者在云服务器上上传

### Q: 如何撤回已发布的版本？

A:
- PyPI 不支持完全撤回，但可以使用 "yank" 功能：
```bash
twine yank -u <username> -p <password> <package-name> <version>
```
- Yank 后的版本仍可被明确指定版本号安装，但不会出现在默认搜索结果中

---

## 📚 相关资源

- [PyPI 官方文档](https://packaging.python.org/)
- [Twine 文档](https://twine.readthedocs.io/)
- [Python 打包指南](https://packaging.python.org/tutorials/packaging-projects/)
- [语义化版本规范](https://semver.org/lang/zh-CN/)

---

## 🔐 安全建议

1. **永远不要**将 API Token 提交到 Git 仓库
2. **永远不要**在公共代码中硬编码 Token
3. 使用 Token 而不是用户名密码
4. 为不同项目创建不同的 Token
5. 定期轮换 Token
6. 设置 `~/.pypirc` 文件权限为 600

---

## ✨ 首次上传后

1. **配置项目页面**
   - 添加项目描述
   - 设置项目分类
   - 添加项目链接

2. **启用 GitHub Actions（可选）**
   - 设置自动发布流程
   - 在创建 Git Tag 时自动发布到 PyPI

3. **添加徽章到 README**
   ```markdown
   ![PyPI](https://img.shields.io/pypi/v/octen)
   ![Python](https://img.shields.io/pypi/pyversions/octen)
   ![Downloads](https://img.shields.io/pypi/dm/octen)
   ![License](https://img.shields.io/pypi/l/octen)
   ```

4. **通知用户**
   - 在项目文档中更新安装说明
   - 发布公告

---

**准备就绪！祝上传顺利！** 🎉
