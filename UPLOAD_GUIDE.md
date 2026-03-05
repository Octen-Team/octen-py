# Octen SDK 上传 PyPI 指南

## 📦 已生成的包文件

```bash
dist/
├── octen-0.1.1b1-py3-none-any.whl  # Wheel 包
└── octen-0.1.1b1.tar.gz            # 源码包
```

版本号：**0.1.1b1** (Beta 测试版)

---

## 🎯 推荐流程：先上传到 Test PyPI

### 步骤1：注册 Test PyPI 账号（如果没有）

访问：https://test.pypi.org/account/register/

### 步骤2：创建 API Token

1. 登录 Test PyPI: https://test.pypi.org/
2. 访问账户设置：https://test.pypi.org/manage/account/token/
3. 点击 "Add API token"
4. 命名为：`octen-upload`
5. Scope 选择：`Entire account` 或 `Project: octen`
6. 复制生成的 token（格式：`pypi-AgEIcHlwaS...`）

### 步骤3：配置 PyPI 凭证

创建或编辑 `~/.pypirc` 文件：

```bash
cat > ~/.pypirc << 'EOF'
[distutils]
index-servers =
    pypi
    testpypi

[testpypi]
repository = https://test.pypi.org/legacy/
username = __token__
password = pypi-你的Test-PyPI-Token

[pypi]
repository = https://upload.pypi.org/legacy/
username = __token__
password = pypi-你的正式PyPI-Token（暂时留空）
EOF

chmod 600 ~/.pypirc
```

### 步骤4：上传到 Test PyPI

```bash
# 方式1：使用 twine 上传（推荐）
twine upload --repository testpypi dist/*

# 方式2：指定配置文件
twine upload --repository testpypi --config-file ~/.pypirc dist/*
```

### 步骤5：验证 Test PyPI 上的包

访问：https://test.pypi.org/project/octen/

检查：
- ✅ 版本号显示为 `0.1.1b1`
- ✅ 描述、README 正确显示
- ✅ 依赖项正确（httpx, pydantic）

### 步骤6：测试安装

```bash
# 从 Test PyPI 安装
pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ octen==0.1.1b1

# 测试导入
python -c "from octen import Octen; print(Octen.__module__)"

# 查看版本
python -c "from octen import __version__; print(__version__)"
```

**注意**：`--extra-index-url` 是必需的，因为依赖包（httpx, pydantic）在正式 PyPI 上。

---

## 🚀 正式上传到 PyPI

### 步骤1：注册 PyPI 账号

访问：https://pypi.org/account/register/

### 步骤2：创建 API Token

1. 登录 PyPI: https://pypi.org/
2. 访问账户设置：https://pypi.org/manage/account/token/
3. 点击 "Add API token"
4. 命名为：`octen-upload`
5. Scope 选择：`Entire account`（首次上传）或 `Project: octen`
6. 复制生成的 token

### 步骤3：更新 ~/.pypirc

将正式 PyPI 的 token 填入 `~/.pypirc` 的 `[pypi]` 部分。

### 步骤4：上传到正式 PyPI

```bash
# 上传到正式 PyPI
twine upload dist/*

# 或明确指定 repository
twine upload --repository pypi dist/*
```

### 步骤5：验证正式 PyPI

访问：https://pypi.org/project/octen/

### 步骤6：测试安装

```bash
# 正式 PyPI 不需要指定 index-url
pip install octen==0.1.1b1

# 或者安装最新预发布版本
pip install --pre octen
```

---

## 📝 版本说明

### Beta 版本用户行为

```bash
# 默认安装 - 不会安装 beta 版本
pip install octen
# ❌ 不会安装 0.1.1b1

# 明确指定版本 - 会安装 beta 版本
pip install octen==0.1.1b1
# ✅ 安装 0.1.1b1

# 安装最新版本（包括预发布）
pip install --pre octen
# ✅ 安装 0.1.1b1
```

### 后续版本规划

```bash
0.1.1b1  → 第一个 beta 测试版（当前）
0.1.1b2  → 第二个 beta 测试版（如果有bug修复）
0.1.1rc1 → 候选发布版（接近正式版）
0.1.1    → 正式版（测试通过后）
```

---

## 🔧 快速命令

### 检查包信息
```bash
twine check dist/*
```

### 查看包内容
```bash
tar -tzf dist/octen-0.1.1b1.tar.gz | head -20
unzip -l dist/octen-0.1.1b1-py3-none-any.whl | head -20
```

### 删除旧版本（重新构建前）
```bash
rm -rf dist/ build/ *.egg-info
```

---

## ⚠️ 注意事项

1. **版本号不可覆盖**：一旦上传某个版本号到 PyPI，无法删除或重新上传相同版本号
2. **Token 安全**：
   - Token 具有上传权限，妥善保管
   - 不要提交到 Git 仓库
   - 可以随时在 PyPI 网站上撤销和重新生成
3. **Test PyPI 独立**：Test PyPI 和正式 PyPI 是独立的，需要分别注册和配置
4. **首次上传**：首次上传项目时，Token 的 Scope 必须选择 `Entire account`

---

## 📊 上传后验证清单

- [ ] PyPI 页面能正常访问
- [ ] 版本号正确（0.1.1b1）
- [ ] README 正确显示
- [ ] 依赖项正确列出
- [ ] pip install 能成功安装
- [ ] 导入 octen 包成功
- [ ] 示例代码能运行

---

## 🆘 常见问题

### 问题1：上传失败 "403 Forbidden"
**原因**：Token 权限不足或 Token 错误
**解决**：重新生成 Token，确保 Scope 正确

### 问题2：上传失败 "400 Bad Request"
**原因**：包信息有误（如版本号格式错误）
**解决**：运行 `twine check dist/*` 检查

### 问题3：Test PyPI 安装失败
**原因**：依赖包在 Test PyPI 上不存在
**解决**：必须添加 `--extra-index-url https://pypi.org/simple/`

### 问题4：版本已存在
**原因**：该版本号已经上传过
**解决**：修改版本号（如 0.1.1b2），重新构建和上传

---

## 📞 帮助资源

- **PyPI 文档**: https://packaging.python.org/
- **Twine 文档**: https://twine.readthedocs.io/
- **PEP 440 版本号规范**: https://peps.python.org/pep-0440/
