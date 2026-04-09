@echo off
REM 启动PPT在线编辑器应用

echo 正在启动PPT在线编辑器...

REM 检查虚拟环境是否存在
if not exist "venv" (
    echo 创建虚拟环境...
    python -m venv venv
)

REM 激活虚拟环境
call venv\Scripts\activate.bat

REM 安装依赖
echo 安装依赖...
pip install -r requirements.txt

REM 创建必要的目录
if not exist "uploads" mkdir uploads
if not exist "outputs" mkdir outputs

REM 启动Flask应用
echo 启动Flask应用，访问 http://localhost:5002
set FLASK_APP=app.py
flask run --host=localhost --port=5002

pause