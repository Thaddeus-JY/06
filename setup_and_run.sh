#!/bin/bash

# 智能课件编辑器安装和启动脚本
# 请以sudo权限运行此脚本：sudo ./setup_and_run.sh

echo "开始安装智能课件编辑器依赖..."

# 检查是否以root权限运行
if [ "$EUID" -ne 0 ]; then
  echo "请以sudo权限运行此脚本: sudo ./setup_and_run.sh"
  exit 1
fi

# 更新包列表
apt update

# 安装Python虚拟环境支持
apt install -y python3-venv python3-pip

# 创建虚拟环境
echo "创建Python虚拟环境..."
python3 -m venv claude_env

# 激活虚拟环境
source claude_env/bin/activate

# 安装依赖包
echo "安装Python依赖包..."
pip install --break-system-packages -r requirements_alibaba.txt

# 检查安装是否成功
if [ $? -eq 0 ]; then
    echo "依赖安装成功！"

    # 启动应用
    echo "启动智能课件编辑器..."
    nohup python enhanced_editor.py > app.log 2>&1 &
    APP_PID=$!

    echo "应用程序已在后台启动 (PID: $APP_PID)"
    echo "请在浏览器中访问: http://127.0.0.1:5009"
    echo "要停止应用，请运行: kill $APP_PID"

    # 输出日志以便监控
    echo "应用日志:"
    tail -f app.log &

else
    echo "依赖安装失败，请检查错误信息"
    exit 1
fi