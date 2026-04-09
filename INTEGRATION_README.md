# 课件迭代优化系统 - 增强版

这是一个集成了文件导入功能的智能课件迭代优化系统，支持多种格式文件导入、数学公式渲染和AI驱动的内容优化。

## 功能特性

### 1. 文件导入功能
- 支持PPT、PPTX、DOCX、PDF格式文件
- 支持拖拽上传和点击上传
- 单文件大小限制50MB
- 实时上传进度显示
- 文件类型验证

### 2. 内容显示功能
- 在预览界面显示上传文件的实际内容
- 可编辑区域，支持直接修改内容
- 数学公式自动识别与渲染

### 3. AI智能优化
- 根据用户输入的修改意见进行智能优化
- 支持多种类型的修改指令（简化、增加内容、添加图表等）
- 多轮迭代持续改进

### 4. 技术实现
- 前端：HTML/CSS/JavaScript，支持响应式设计
- 后端：Python Flask框架
- 文件转换：使用PyMuPDF、python-pptx、mammoth等库
- 数学公式：使用MathJax引擎渲染

## 系统架构

```
┌─────────────────────────────────────┐
│            前端界面                  │
├─────────────────────────────────────┤
│  • 文件上传区 (拖拽/点击上传)         │
│  • 可编辑内容区                      │
│  • 修改意见输入区                     │
│  • 内容预览区                       │
└─────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────┐
│            后端服务                  │
├─────────────────────────────────────┤
│  • 文件上传处理 (/upload)           │
│  • 文件预览功能 (/preview/*)        │
│  • 内容优化API (/api/optimize)      │
│  • 缓存机制                        │
└─────────────────────────────────────┘
```

## API 接口

### 上传文件
```
POST /upload
Form Data: file (文件)
Response: {success, filename, unique_filename, file_size, file_type, preview_url, ...}
```

### 预览文件
```
GET /preview/<filename>
Response: HTML content of the converted file
```

### 优化内容
```
POST /api/optimize
Headers: Content-Type: application/json
Body: {content: "原始内容", modification: "修改意见"}
Response: {success, optimized_content, message}
```

## 启动服务

```bash
# 安装依赖
pip3 install --break-system-packages flask flask-cors pymupdf python-pptx python-docx mammoth pillow fpdf2

# 启动服务
python3 integrated_optimizer_backend.py
```

服务将运行在 http://localhost:5001

## 使用方法

1. 访问 http://localhost:5001
2. 上传PPT、PPTX、DOCX或PDF文件
3. 在预览区查看文件内容
4. 直接编辑内容或输入修改意见
5. 点击"生成优化方案"进行AI优化
6. 查看优化结果并继续迭代

## 文件处理流程

1. **上传**：前端将文件上传到后端
2. **转换**：后端使用相应库将文件转换为HTML
3. **缓存**：转换结果存储到缓存中避免重复转换
4. **预览**：返回转换后的HTML供前端显示
5. **编辑**：用户可以直接编辑内容
6. **优化**：用户输入修改意见，AI处理并返回优化结果

## 安全特性

- 文件类型白名单验证
- 文件大小限制
- XSS防护
- 文件路径遍历防护

## 注意事项

- 确保有足够的磁盘空间存储上传的文件和缓存
- 大文件处理可能需要较长时间
- 数学公式使用LaTeX语法