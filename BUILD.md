# 构建和发布指南

## 本地开发

### 1. 安装开发环境

```bash
# 克隆仓库
git clone https://github.com/octen/octen-python-sdk.git
cd octen-python-sdk

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows

# 安装开发依赖
pip install -e ".[dev]"
```

### 2. 运行测试

```bash
# 运行所有测试
pytest tests/

# 运行测试并生成覆盖率报告
pytest tests/ --cov=octen --cov-report=html

# 查看覆盖率报告
open htmlcov/index.html
```

### 3. 代码质量检查

```bash
# 格式化代码
black octen/

# Linting
ruff check octen/ --fix

# 类型检查
mypy octen/
```

## 构建包

### 1. 更新版本号

编辑 `octen/version.py`:

```python
__version__ = "0.1.1"  # 更新版本号
```

同时更新 `pyproject.toml` 中的版本号。

### 2. 构建分发包

```bash
# 安装构建工具
pip install build twine

# 清理之前的构建
rm -rf dist/ build/ *.egg-info

# 构建包
python -m build
```

这将在 `dist/` 目录生成：
- `octen-0.1.0.tar.gz` (源代码分发)
- `octen-0.1.0-py3-none-any.whl` (wheel 包)

### 3. 检查包

```bash
# 检查包的完整性
twine check dist/*
```

## 发布到 PyPI

### 测试环境 (TestPyPI)

```bash
# 上传到 TestPyPI
twine upload --repository testpypi dist/*

# 从 TestPyPI 安装测试
pip install --index-url https://test.pypi.org/simple/ octen
```

### 生产环境 (PyPI)

```bash
# 上传到 PyPI
twine upload dist/*

# 验证安装
pip install octen
```

### 使用 API Token

1. 在 PyPI 创建 API Token
2. 配置 `~/.pypirc`:

```ini
[pypi]
username = __token__
password = pypi-AgEIcHlwaS5vcmc...

[testpypi]
username = __token__
password = pypi-AgENdGVzdC5weXBpLm9yZw...
```

## 版本控制

遵循 [语义化版本](https://semver.org/lang/zh-CN/):

- **主版本号**: 不兼容的 API 修改
- **次版本号**: 向下兼容的功能性新增
- **修订号**: 向下兼容的问题修正

示例：
- `1.0.0` → `1.0.1` - Bug 修复
- `1.0.0` → `1.1.0` - 新功能
- `1.0.0` → `2.0.0` - 破坏性变更

## Git 标签

```bash
# 创建版本标签
git tag -a v0.1.0 -m "Release version 0.1.0"

# 推送标签
git push origin v0.1.0
```

## 持续集成

配置 GitHub Actions 进行自动化测试和发布（可选）。

创建 `.github/workflows/test.yml`:

```yaml
name: Test

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.8", "3.9", "3.10", "3.11", "3.12"]

    steps:
    - uses: actions/checkout@v3
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: ${{ matrix.python-version }}
    - name: Install dependencies
      run: |
        pip install -e ".[dev]"
    - name: Run tests
      run: |
        pytest tests/
```

## 发布检查清单

- [ ] 更新版本号 (`octen/version.py` 和 `pyproject.toml`)
- [ ] 更新 CHANGELOG.md
- [ ] 运行所有测试
- [ ] 代码格式化和 linting
- [ ] 构建包
- [ ] 检查包完整性
- [ ] 在 TestPyPI 测试
- [ ] 发布到 PyPI
- [ ] 创建 Git 标签
- [ ] 更新文档
