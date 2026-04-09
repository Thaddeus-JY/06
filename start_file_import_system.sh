#!/usr/bin/env bash

# 文件导入预览系统启动脚本

echo "==========================================="
echo "    文件导入预览系统启动脚本"
echo "==========================================="

# 检查Python是否已安装
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到Python3，请先安装Python3"
    exit 1
fi

# 检查必要的依赖
echo "检查必要依赖..."
REQUIRED_MODULES=("flask" "pymupdf" "python-pptx" "python-docx" "mammoth" "pillow")

for module in "${REQUIRED_MODULES[@]}"; do
    if python3 -c "import $module" &> /dev/null; then
        echo "✓ $module 已安装"
    else
        echo "✗ $module 未安装，正在安装..."
        pip3 install $module
        if [ $? -ne 0 ]; then
            echo "错误: 安装 $module 失败"
            exit 1
        fi
    fi
done

echo ""

# 创建必要的目录
echo "创建必要目录..."
mkdir -p uploads
mkdir -p cache

# 检查前端文件是否存在
if [ ! -f "file_import_preview.html" ]; then
    echo "错误: 未找到前端文件 file_import_preview.html"
    exit 1
fi

# 检查后端文件是否存在
if [ ! -f "file_import_backend.py" ]; then
    echo "错误: 未找到后端文件 file_import_backend.py"
    exit 1
fi

echo ""

# 启动后端服务
echo "启动后端服务..."
echo "系统将在 http://localhost:5000 上运行"
echo "按 Ctrl+C 停止服务"
echo ""

python3 integrated_optimizer_backend.py