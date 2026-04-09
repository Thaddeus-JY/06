# 项目依赖安装指南

## 环境配置

您的API密钥已经成功配置在 `.env` 文件中：

```
ALIBABA_API_KEY=sk-sp-09276aa92f944fe2a6b5adc7f5d45c66
QWEN_API_KEY=sk-sp-09276aa92f944fe2a6b5adc7f5d45c66
USE_MOCK=False
```

## 安装依赖

要安装项目依赖，您需要在有管理员权限的终端中运行以下命令之一：

### 方法一：使用sudo安装系统包 (推荐Ubuntu/Debian)

```bash
sudo apt update
sudo apt install python3-venv python3-pip
sudo apt install python3-flask python3-dotenv python3-requests python3-gunicorn python3-pptx python3-pil python3-lxml
```

### 方法二：使用虚拟环境 (推荐)

```bash
# 安装venv模块
sudo apt install python3-venv

# 创建虚拟环境
python3 -m venv claude_env

# 激活虚拟环境
source claude_env/bin/activate

# 安装依赖
pip install -r requirements_alibaba.txt

# 退出虚拟环境
deactivate
```

### 方法三：强制安装到用户目录

```bash
pip install --user --break-system-packages -r requirements_alibaba.txt
```

## 启动应用

安装依赖后，您可以通过以下方式启动应用：

```bash
# 激活虚拟环境（如果使用了虚拟环境）
source claude_env/bin/activate

# 启动应用
python enhanced_editor.py
```

或者使用：

```bash
python start_enhanced_editor.py
```

## 注意事项

1. 请确保您已经安装了 Python 3.8 或更高版本
2. API密钥已更新，请勿共享此文件
3. 如遇到权限问题，请联系系统管理员
4. 如果USE_MOCK设为False，请确保网络连接正常以便调用API