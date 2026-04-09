# 多模态AI互动式教学智能体 - 迭代优化与导出功能

## 项目概述
本模块实现了课件的迭代优化与导出功能，允许教师通过自然语言输入修改意见，系统理解意图后重新生成课件，并支持多种格式导出。

## 功能特性
- 课件预览界面：展示PPT页数/标题列表、教案内容、互动游戏（iframe预览）
- 修改意见理解：教师输入自然语言修改意见，调用大模型API理解意图，返回修改后的指令集
- 重新生成课件：将修改后的指令集发送给任务3的 `/api/generate` 接口，获取新课件
- 导出下载：支持下载 `.pptx`、`.docx`、`.html` 文件

## 技术栈
- 后端：Python + Flask
- 前端：HTML + CSS + JavaScript
- 大模型：OpenAI API（预留API Key配置）

## API接口
1. `GET /` - 返回预览页面
2. `POST /api/modify` - 接收修改意见，调用大模型，返回新指令集
   - 请求：`{"opinion": "修改意见", "current_instruction": {...}}`
   - 响应：`{"new_instruction": {...}}`
3. `GET /api/download/<file_id>` - 下载文件
4. `POST /api/regenerate` - 触发课件重新生成

## 配置说明
- `USE_MOCK`：在代码顶部设置为 `True` 时使用Mock数据，`False` 时调用真实任务3接口
- `TASK3_API_URL`：任务3的API地址，默认为 `http://localhost:5003/api/generate`
- `OPENAI_API_KEY`：OpenAI API密钥，通过环境变量配置

## 环境配置
1. 复制示例配置文件：
   ```bash
   cp .env.example .env
   ```
2. 编辑 `.env` 文件，填入您的实际配置：
   ```bash
   # 获取OpenAI API密钥：https://platform.openai.com/account/api-keys
   OPENAI_API_KEY=your_actual_openai_api_key_here
   # 开发测试时设为True，正式使用时设为False
   USE_MOCK=True
   # 任务3 API地址
   TASK3_API_URL=http://localhost:5003/api/generate
   ```

## 安全注意事项
- **切勿将真实的API密钥提交到代码仓库**
- 使用 `.env` 文件存储敏感信息，并确保 `.env` 在 `.gitignore` 中
- 在生产环境中，通过环境变量而非文件存储API密钥
- 定期轮换API密钥以保证安全性

## 启动方式
```bash
python optimization_app.py
```

访问 `http://localhost:5004` 查看应用。

## 文件结构
- `optimization_app.py` - 主应用文件
- `optimization_README.md` - 本说明文档
- `.env` - 环境配置文件
- `.env.example` - 环境配置示例文件