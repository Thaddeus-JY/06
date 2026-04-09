# 多模态AI互动式教学智能体 - 部署指南

## 项目概述
这是一个用于迭代优化与导出功能的Flask应用，支持教师通过自然语言输入修改意见，系统理解意图后重新生成课件，并支持多种格式导出。

## 本地运行

### 环境要求
- Python 3.8+
- pip包管理器

### 本地安装步骤
1. 克隆或下载项目代码
2. 安装依赖：
   ```
   pip install -r requirements.txt
   ```
3. 配置环境变量：
   创建 `.env` 文件，内容如下：
   ```
   OPENAI_API_KEY=your_openai_api_key_here
   USE_MOCK=True
   TASK3_API_URL=http://localhost:5003/api/generate
   ```
4. 运行应用：
   ```
   python start_enhanced_editor.py
   ```
5. 访问 `http://localhost:5008`

## Replit 部署

### 步骤
1. 在 Replit 中创建新项目
2. 将所有文件上传到项目中
3. 确保 `replit.nix` 文件存在
4. 在 Secrets 中设置环境变量：
   - `OPENAI_API_KEY`
   - `USE_MOCK`
   - `TASK3_API_URL`
5. 运行应用：
   ```bash
   python start_enhanced_editor.py
   ```

### replit.nix 内容
```nix
{ pkgs }: {
  deps = [
    pkgs.python310
    pkgs.python310Packages.pip
    pkgs.python310Packages.flask
    pkgs.python310Packages.requests
    pkgs.python310Packages.python-dotenv
    pkgs.python310Packages.openai
    pkgs.replitPackages.jupyter
  ];
}
```

## Railway 部署

### 步骤
1. 在 Railway 中创建新项目
2. 连接你的 GitHub 仓库或直接上传代码
3. Railway 会自动检测到 `Dockerfile` 并使用它构建应用
4. 在 Variables 部分设置环境变量：
   - `OPENAI_API_KEY`
   - `USE_MOCK`
   - `TASK3_API_URL`
5. 部署完成后，应用将在提供的 URL 上运行

### Dockerfile 内容
```dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "start_enhanced_editor:app"]
```

## 环境变量说明

- `OPENAI_API_KEY`: OpenAI API 密钥（必需）
- `USE_MOCK`: 是否使用模拟数据 (True/False)，默认为 True
- `TASK3_API_URL`: 任务3 API 的 URL，默认为 http://localhost:5003/api/generate

## 安全配置重要提醒

### API密钥安全
1. **绝不在代码中硬编码API密钥**
2. **绝不在公共仓库中提交包含真实API密钥的文件**
3. **使用环境变量或安全的密钥管理系统**
4. **定期轮换API密钥**

### 推荐的安全实践
1. 使用 `.env` 文件存储密钥（已添加到 `.gitignore`）
2. 在生产环境中使用平台提供的密钥管理服务
3. 限制API密钥的权限范围
4. 监控API密钥的使用情况

### 配置步骤
1. 复制示例配置文件：
   ```bash
   cp .env.example .env
   ```
2. 编辑 `.env` 文件，填入您的实际API密钥：
   ```bash
   OPENAI_API_KEY=your_real_openai_api_key_here
   USE_MOCK=False  # 生产环境设为False
   ```

## 应用架构

- 主应用文件: `start_enhanced_editor.py` 和 `enhanced_editor.py`
- 依赖文件: `requirements.txt`
- 生产配置: `gunicorn_config.py`
- 部署配置: `Dockerfile`, `railway.json`, `replit.nix`

## API 接口

- `GET /` - 返回预览页面
- `POST /api/modify` - 处理修改意见
- `GET /api/download/<file_id>` - 下载文件
- `POST /api/regenerate` - 重新生成课件

## 注意事项

1. 在生产环境中，建议将 `USE_MOCK` 设置为 False 以使用真实的 AI 处理能力
2. 确保 OpenAI API 密钥安全，不要硬编码在代码中
3. 对于生产部署，建议使用反向代理（如 Nginx）来处理静态文件
4. 根据需要调整 Gunicorn 的 worker 数量以优化性能