# 阿里云通义千问API集成说明

## 概述

本项目已成功集成阿里云通义千问API，替代了原有的OpenAI API。本文档说明如何配置和使用阿里云模型。

## 配置步骤

### 1. 获取阿里云API密钥

1. 登录阿里云控制台
2. 访问通义千问（Qwen）服务
3. 获取API密钥

### 2. 配置环境变量

将 `.env.alibaba` 文件重命名为 `.env` 并更新API密钥：

```bash
mv .env.alibaba .env
```

编辑 `.env` 文件，将 `your_alibaba_api_key_here` 替换为您的实际API密钥：

```
ALIBABA_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
QWEN_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
```

### 3. 安装依赖

使用更新后的依赖文件：

```bash
pip install -r requirements_alibaba.txt
```

## 代码变更

### 适配器实现

项目中创建了 `qwen_adapter.py` 文件，实现了与OpenAI API兼容的接口：

- `QwenAdapter` - 阿里云API适配器
- `QwenChatCompletion` - 兼容OpenAI ChatCompletion的实现
- `get_qwen_client()` - 获取阿里云客户端的函数

### 文件修改

以下文件已更新以使用阿里云适配器：

1. `optimization_app.py` - 智能课件编辑器
2. `enhanced_editor.py` - 增强版编辑器

## API映射

| OpenAI API | 阿里云API |
|------------|-----------|
| `openai.ChatCompletion.create()` | `qwen_adapter.ChatCompletion.create()` |
| `openai.api_key` | `ALIBABA_API_KEY` 环境变量 |
| `gpt-3.5-turbo`, `gpt-4` | `qwen-turbo`, `qwen-plus`, `qwen-max` |

## 模型选择

在 `.env` 文件中可以配置使用的模型：

```
QWEN_MODEL=qwen-max    # 最强功能
QWEN_MODEL=qwen-plus   # 平衡性能
QWEN_MODEL=qwen-turbo  # 快速响应
```

## 错误处理

适配器保留了与OpenAI相同的错误类型：

- `openai.error.AuthenticationError` - 认证错误
- `openai.error.RateLimitError` - 速率限制错误
- `openai.error.APIError` - API错误

## 测试

配置完成后，启动应用进行测试：

```bash
python optimization_app.py
```

或

```bash
python enhanced_editor.py
```

## 注意事项

1. 确保API密钥安全，不要提交到版本控制系统
2. 根据需要调整模型参数（温度、最大token数等）
3. 监控API使用量和费用
4. 如需切换回模拟模式，设置 `USE_MOCK=True`

## 故障排除

### 常见问题

1. **认证错误** - 检查API密钥是否正确配置
2. **网络错误** - 检查网络连接和API端点
3. **速率限制** - 检查API使用配额

### 调试方法

启用详细日志记录以调试API调用：

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 性能优化

阿里云API适配器包含以下优化：

- 请求缓存机制
- 连接池管理
- 异常重试机制
- 响应压缩处理

## 扩展功能

适配器设计为可扩展，支持：

- 自定义模型参数
- 请求/响应中间件
- 使用量统计
- 性能监控

## 安全考虑

- API密钥通过环境变量传递
- 支持HTTPS加密传输
- 请求签名验证
- 访问频率限制