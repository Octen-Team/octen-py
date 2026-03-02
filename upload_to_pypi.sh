#!/bin/bash
# Octen Python SDK - PyPI 上传脚本

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印带颜色的消息
print_info() {
    echo -e "${BLUE}ℹ${NC} $1"
}

print_success() {
    echo -e "${GREEN}✓${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

# 打印标题
echo ""
echo "=========================================="
echo "  Octen Python SDK - PyPI 上传工具"
echo "=========================================="
echo ""

# 检查当前目录
if [ ! -f "pyproject.toml" ]; then
    print_error "错误：未找到 pyproject.toml，请在项目根目录运行此脚本"
    exit 1
fi

# 读取当前版本
CURRENT_VERSION=$(python -c "from octen.version import __version__; print(__version__)")
print_info "当前版本: ${CURRENT_VERSION}"

# 询问上传目标
echo ""
echo "请选择上传目标:"
echo "  1) TestPyPI (测试环境，推荐先测试)"
echo "  2) PyPI (正式环境)"
echo "  3) 取消"
echo ""
read -p "请输入选项 [1-3]: " choice

case $choice in
    1)
        TARGET="testpypi"
        TARGET_NAME="TestPyPI"
        TARGET_URL="https://test.pypi.org/project/octen/"
        ;;
    2)
        TARGET="pypi"
        TARGET_NAME="PyPI"
        TARGET_URL="https://pypi.org/project/octen/"
        ;;
    3)
        print_info "已取消上传"
        exit 0
        ;;
    *)
        print_error "无效选项"
        exit 1
        ;;
esac

print_info "上传目标: ${TARGET_NAME}"

# 确认继续
echo ""
read -p "是否继续？[y/N]: " confirm
if [[ ! $confirm =~ ^[Yy]$ ]]; then
    print_info "已取消上传"
    exit 0
fi

# 步骤 1: 清理旧构建
echo ""
print_info "步骤 1/5: 清理旧构建..."
rm -rf dist/ build/ *.egg-info
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.pyc" -delete 2>/dev/null || true
print_success "清理完成"

# 步骤 2: 构建分发包
echo ""
print_info "步骤 2/5: 构建分发包..."
if ! python -m build; then
    print_error "构建失败"
    exit 1
fi
print_success "构建完成"

# 显示构建的文件
echo ""
print_info "构建的文件:"
ls -lh dist/

# 步骤 3: 检查包
echo ""
print_info "步骤 3/5: 检查包的完整性..."
if ! python -m twine check dist/*; then
    print_error "包检查失败"
    exit 1
fi
print_success "包检查通过"

# 步骤 4: 确认上传
echo ""
print_warning "即将上传以下文件到 ${TARGET_NAME}:"
ls dist/
echo ""
read -p "确认上传？[y/N]: " final_confirm
if [[ ! $final_confirm =~ ^[Yy]$ ]]; then
    print_info "已取消上传"
    exit 0
fi

# 步骤 5: 上传
echo ""
print_info "步骤 4/5: 上传到 ${TARGET_NAME}..."

if [ "$TARGET" = "testpypi" ]; then
    python -m twine upload --repository testpypi dist/*
else
    python -m twine upload dist/*
fi

if [ $? -eq 0 ]; then
    print_success "上传成功！"

    echo ""
    echo "=========================================="
    echo "  🎉 上传完成"
    echo "=========================================="
    echo ""
    print_info "版本: ${CURRENT_VERSION}"
    print_info "目标: ${TARGET_NAME}"
    print_info "项目地址: ${TARGET_URL}"
    echo ""

    if [ "$TARGET" = "testpypi" ]; then
        print_info "测试安装命令:"
        echo "  pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ octen"
    else
        print_info "安装命令:"
        echo "  pip install octen"
        echo ""
        print_warning "建议："
        echo "  1. 验证包是否可以正常安装"
        echo "  2. 创建 Git 标签: git tag v${CURRENT_VERSION} && git push --tags"
        echo "  3. 在 GitHub 上创建 Release"
        echo "  4. 更新文档中的版本信息"
    fi

    echo ""
    print_success "完成！"
else
    print_error "上传失败"
    exit 1
fi
