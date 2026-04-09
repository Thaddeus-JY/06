#!/bin/bash
# 启动PPT在线编辑器应用

echo "正在启动PPT在线编辑器..."

# 检查虚拟环境是否存在
if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境
source venv/bin/activate

# 安装依赖
echo "安装依赖..."
pip install -r requirements.txt

# 创建必要的目录
mkdir -p uploads
mkdir -p outputs

# 启动Flask应用
echo "启动Flask应用，访问 http://localhost:5002"
flask run --host=localhost --port=5002