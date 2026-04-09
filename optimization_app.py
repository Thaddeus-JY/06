from flask import Flask, request, jsonify, render_template_string, send_file
import os
import json
import requests
# 使用阿里云通义千问API适配器
try:
    from qwen_adapter import openai
except ImportError:
    print("警告：未安装适配器。如需使用AI功能，请检查qwen_adapter.py文件")
    openai = None
from dotenv import load_dotenv
import tempfile
import uuid
from datetime import datetime

# 加载环境变量
load_dotenv()

app = Flask(__name__)

# 配置变量 - 可以通过环境变量或直接修改这里来切换模式
USE_MOCK = os.getenv('USE_MOCK', 'True').lower() == 'true'
TASK3_API_URL = os.getenv('TASK3_API_URL', 'http://localhost:5003/api/generate')

# 设置OpenAI API密钥
openai.api_key = os.environ.get('OPENAI_API_KEY')

# 检查API密钥是否已配置
if not USE_MOCK and not openai.api_key:
    print("警告：未配置OpenAI API密钥！请在环境变量中设置OPENAI_API_KEY")
    print("提示：您可以设置USE_MOCK=True来使用模拟模式进行测试")

# Mock数据存储
mock_data_store = {}

# 主页路由 - 返回预览页面
@app.route('/')
def index():
    html_content = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Eduspark-X预览与修改</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <meta property="og:title" content="Eduspark-X预览与修改">
    <meta property="og:description" content="多模态AI互动式教学智能体 - 课件迭代优化与导出系统">
    <meta property="og:type" content="website">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="Eduspark-X预览与修改">
    <meta name="twitter:description" content="多模态AI互动式教学智能体 - 课件迭代优化与导出系统">
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f7fa;
            color: #333;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            overflow: hidden;
        }
        header {
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            padding: 20px;
            text-align: center;
        }
        h1 {
            transition: all 0.2s ease;
        }
        h1:hover {
            transform: translateY(-2px);
            color: #0052D9;
        }
        .main-content {
            display: flex;
            min-height: 600px;
        }
        .left-panel {
            flex: 1;
            padding: 20px;
            border-right: 1px solid #eee;
        }
        .right-panel {
            flex: 2;
            padding: 20px;
        }
        .input-section {
            margin-bottom: 30px;
        }
        .input-section textarea {
            width: 100%;
            height: 100px;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 5px;
            resize: vertical;
        }
        .btn {
            background: #667eea;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 5px;
            cursor: pointer;
            margin-top: 10px;
        }
        .btn:hover {
            background: #5a6fd8;
        }
        .btn-secondary {
            background: #6c757d;
        }
        .btn-secondary:hover {
            background: #5a6268;
        }
        .preview-container {
            border: 1px solid #ddd;
            border-radius: 5px;
            padding: 20px;
            min-height: 400px;
            background-color: #fafafa;
        }
        .slides-list {
            max-height: 300px;
            overflow-y: auto;
            border: 1px solid #eee;
            border-radius: 5px;
            padding: 10px;
            margin-bottom: 20px;
        }
        .slide-item {
            padding: 8px;
            border-bottom: 1px solid #eee;
            cursor: pointer;
        }
        .slide-item:hover {
            background-color: #f0f0f0;
        }
        .slide-item.active {
            background-color: #e3f2fd;
            font-weight: bold;
        }
        .download-section {
            margin-top: 20px;
            padding: 15px;
            background-color: #f8f9fa;
            border-radius: 5px;
        }
        .download-btn {
            display: inline-block;
            margin: 5px;
            padding: 8px 15px;
            background: #28a745;
            color: white;
            text-decoration: none;
            border-radius: 3px;
        }
        .download-btn:hover {
            background: #218838;
        }
        .status-indicator {
            padding: 10px;
            margin: 10px 0;
            border-radius: 5px;
            text-align: center;
        }
        .status-loading {
            background-color: #fff3cd;
            color: #856404;
        }
        .status-success {
            background-color: #d4edda;
            color: #155724;
        }
        .status-error {
            background-color: #f8d7da;
            color: #721c24;
        }
        .hidden {
            display: none;
        }
        .file-info {
            margin-top: 10px;
            padding: 10px;
            background-color: #e9ecef;
            border-radius: 5px;
            font-size: 0.9em;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>多模态AI互动式教学智能体 - 课件优化系统</h1>
            <p>迭代优化与导出功能</p>
        </header>
        
        <div class="main-content">
            <div class="left-panel">
                <div class="input-section">
                    <h3>修改意见</h3>
                    <textarea id="modificationInput" placeholder="请输入您的修改意见，例如：'增加更多例题'、'调整第二页的布局'等"></textarea>
                    <button class="btn" onclick="submitModification()">提交修改</button>
                    <button class="btn btn-secondary" onclick="resetToOriginal()">重置为原始版本</button>
                </div>
                
                <div class="slides-list">
                    <h3>课件大纲</h3>
                    <div id="slidesListContainer">
                        <!-- 幻灯片列表将在这里动态生成 -->
                    </div>
                </div>
                
                <div class="download-section">
                    <h3>导出选项</h3>
                    <a href="#" class="download-btn" id="pptxDownload" download disabled>下载PPTX</a>
                    <a href="#" class="download-btn" id="docxDownload" download disabled>下载DOCX</a>
                    <a href="#" class="download-btn" id="htmlDownload" download disabled>下载HTML</a>
                    <a href="#" class="download-btn" id="pdfDownload" download disabled>下载PDF</a>
                    
                    <div id="fileInfo" class="file-info hidden">
                        <p><strong>文件信息：</strong></p>
                        <p>上次生成时间: <span id="genTime"></span></p>
                        <p>当前模式: <span id="modeInfo">' + ('模拟模式' if USE_MOCK else '真实API模式') + '</span></p>
                    </div>
                </div>
            </div>
            
            <div class="right-panel">
                <h3>课件预览</h3>
                <div id="statusIndicator" class="status-indicator hidden"></div>
                <div id="previewContainer" class="preview-container">
                    <!-- 课件预览内容将在这里显示 -->
                    <p>正在加载课件预览...</p>
                </div>
            </div>
        </div>
    </div>

    <script>
        // 当前课件数据
        let currentContent = null;
        let currentInstruction = null;
        let currentFileIds = {};
        
        // 页面加载时获取初始课件
        window.onload = function() {
            loadInitialContent();
        };
        
        // 加载初始内容
        function loadInitialContent() {
            showStatus('loading', '正在加载初始课件...');
            
            // 从服务器获取初始内容
            fetch('/api/regenerate', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    instruction: {
                        subject: "数学分析",
                        topic: "函数与极限",
                        grade_level: "大学一年级",
                        content: "函数的基本概念、极限理论、连续性"
                    }
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    currentContent = data.content;
                    currentInstruction = {
                        subject: "数学分析",
                        topic: "函数与极限",
                        grade_level: "大学一年级",
                        content: "函数的基本概念、极限理论、连续性"
                    };
                    currentFileIds = data.file_ids;
                    
                    renderPreview(currentContent);
                    renderSlidesList(currentContent.slides);
                    updateDownloadLinks(currentFileIds);
                    hideStatus();
                    
                    // 显示文件信息
                    document.getElementById('genTime').textContent = new Date().toLocaleString();
                    document.getElementById('fileInfo').classList.remove('hidden');
                } else {
                    showStatus('error', '加载初始内容失败: ' + (data.error || '未知错误'));
                }
            })
            .catch(error => {
                showStatus('error', '网络错误: ' + error.message);
            });
        }
        
        // 提交修改意见
        function submitModification() {
            const opinion = document.getElementById('modificationInput').value.trim();
            if (!opinion) {
                alert('请输入修改意见');
                return;
            }
            
            showStatus('loading', '正在处理您的修改意见...');
            
            // 发送修改请求到后端
            fetch('/api/modify', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    opinion: opinion,
                    current_instruction: currentInstruction
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.new_instruction) {
                    // 使用新的指令重新生成课件
                    regenerateContent(data.new_instruction);
                } else {
                    showStatus('error', '处理修改意见时出错: ' + (data.error || '未知错误'));
                }
            })
            .catch(error => {
                showStatus('error', '网络错误: ' + error.message);
            });
        }
        
        // 重新生成内容
        function regenerateContent(newInstruction) {
            showStatus('loading', '正在根据新指令重新生成课件...');
            
            // 调用后端API重新生成内容
            fetch('/api/regenerate', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    instruction: newInstruction
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    // 更新当前指令和内容
                    currentInstruction = newInstruction;
                    currentContent = data.content;
                    currentFileIds = data.file_ids;
                    
                    renderPreview(currentContent);
                    renderSlidesList(currentContent.slides);
                    updateDownloadLinks(currentFileIds);
                    hideStatus();
                    
                    // 更新文件信息
                    document.getElementById('genTime').textContent = new Date().toLocaleString();
                    
                    // 清空修改意见输入框
                    document.getElementById('modificationInput').value = '';
                } else {
                    showStatus('error', '重新生成课件失败: ' + (data.error || '未知错误'));
                }
            })
            .catch(error => {
                showStatus('error', '网络错误: ' + error.message);
            });
        }
        
        // 更新下载链接
        function updateDownloadLinks(fileIds) {
            // 启用下载按钮并设置链接
            if (fileIds.pptx) {
                document.getElementById('pptxDownload').href = `/api/download/${fileIds.pptx}`;
                document.getElementById('pptxDownload').removeAttribute('disabled');
            }
            if (fileIds.docx) {
                document.getElementById('docxDownload').href = `/api/download/${fileIds.docx}`;
                document.getElementById('docxDownload').removeAttribute('disabled');
            }
            if (fileIds.html) {
                document.getElementById('htmlDownload').href = `/api/download/${fileIds.html}`;
                document.getElementById('htmlDownload').removeAttribute('disabled');
            }
            if (fileIds.pdf) {
                document.getElementById('pdfDownload').href = `/api/download/${fileIds.pdf}`;
                document.getElementById('pdfDownload').removeAttribute('disabled');
            }
        }
        
        // 重置为原始版本
        function resetToOriginal() {
            if (confirm('确定要重置为原始版本吗？')) {
                loadInitialContent();
            }
        }
        
        // 渲染预览
        function renderPreview(content) {
            const container = document.getElementById('previewContainer');
            let html = `<h2>${content.title}</h2>`;
            
            content.slides.forEach((slide, index) => {
                html += `
                    <div class="slide-preview" style="border: 1px solid #ddd; margin: 10px 0; padding: 15px; border-radius: 5px;">
                        <h4>${slide.title}</h4>
                        <p>${slide.content}</p>
                    </div>
                `;
            });
            
            html += `<h3>教案内容</h3><p>${content.lesson_plan}</p>`;
            html += `<h3>互动游戏</h3>${content.interactive_game}`;
            
            container.innerHTML = html;
        }
        
        // 渲染幻灯片列表
        function renderSlidesList(slides) {
            const container = document.getElementById('slidesListContainer');
            container.innerHTML = '';
            
            slides.forEach((slide, index) => {
                const slideItem = document.createElement('div');
                slideItem.className = 'slide-item';
                slideItem.textContent = `${index + 1}. ${slide.title}`;
                slideItem.onclick = () => highlightSlide(index);
                container.appendChild(slideItem);
            });
        }
        
        // 高亮选中的幻灯片
        function highlightSlide(index) {
            const items = document.querySelectorAll('.slide-item');
            items.forEach((item, idx) => {
                if (idx === index) {
                    item.classList.add('active');
                } else {
                    item.classList.remove('active');
                }
            });
        }
        
        // 显示状态信息
        function showStatus(type, message) {
            const indicator = document.getElementById('statusIndicator');
            indicator.textContent = message;
            indicator.className = `status-indicator status-${type}`;
            indicator.classList.remove('hidden');
        }
        
        // 隐藏状态信息
        function hideStatus() {
            const indicator = document.getElementById('statusIndicator');
            indicator.classList.add('hidden');
        }
    </script>
</body>
</html>
    '''
    return render_template_string(html_content)

# API接口：处理修改意见
@app.route('/api/modify', methods=['POST'])
def modify_opinion():
    try:
        data = request.json
        opinion = data.get('opinion', '')
        current_instruction = data.get('current_instruction', {})
        
        if not opinion:
            return jsonify({'error': '缺少修改意见'}), 400
        
        # 根据USE_MOCK配置决定是否使用模拟数据
        if USE_MOCK:
            # 模拟大模型处理修改意见的过程
            new_instruction = mock_modify_instruction(opinion, current_instruction)
        else:
            # 调用大模型API处理修改意见
            new_instruction = process_modify_opinion_with_ai(opinion, current_instruction)
        
        return jsonify({'new_instruction': new_instruction})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# 模拟修改指令函数
def mock_modify_instruction(opinion, current_instruction):
    """模拟大模型处理修改意见"""
    # 简单的规则匹配来模拟AI处理
    opinion_lower = opinion.lower()
    
    # 创建新指令副本
    new_instruction = current_instruction.copy()
    
    # 根据意见修改指令
    if '增加' in opinion or '添加' in opinion:
        if '例题' in opinion:
            new_instruction['content'] = new_instruction.get('content', '') + '，增加更多例题'
        elif '练习' in opinion:
            new_instruction['content'] = new_instruction.get('content', '') + '，增加练习环节'
    elif '减少' in opinion or '删除' in opinion:
        if '复杂' in opinion:
            new_instruction['content'] = new_instruction.get('content', '').replace('复杂', '简单')
    elif '调整' in opinion or '修改' in opinion:
        if '布局' in opinion:
            new_instruction['layout'] = 'grid'  # 假设有一个布局字段
    elif '详细' in opinion:
        new_instruction['detail_level'] = 'high'
    elif '简化' in opinion:
        new_instruction['detail_level'] = 'low'
    
    # 添加时间戳标识这是修改后的版本
    new_instruction['modified_at'] = datetime.now().isoformat()
    new_instruction['modification_note'] = opinion
    
    return new_instruction

# 使用AI处理修改意见
def process_modify_opinion_with_ai(opinion, current_instruction):
    """使用大模型API处理修改意见"""
    try:
        # 构建提示词
        prompt = f"""
        你是教育内容生成专家，专门负责根据教师的修改意见更新课件生成指令。
        
        当前的课件生成指令是：
        {json.dumps(current_instruction, ensure_ascii=False, indent=2)}
        
        教师提出的修改意见是：
        "{opinion}"
        
        请仔细分析教师的修改意见，理解其意图，并相应地更新课件生成指令。
        保持原有指令的结构不变，只对需要修改的部分进行调整。
        例如：
        - 如果教师要求"增加更多例题"，则在content字段中加入相关描述
        - 如果教师要求"简化内容"，则调整detail_level或complexity参数
        - 如果教师要求"调整布局"，则修改layout相关的参数
        
        请严格按照原有指令的JSON格式返回更新后的指令，不要添加任何解释文字。
        只返回有效的JSON数据。
        """
        
        # 调用OpenAI API
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "你是一个专业的教育内容生成助手，擅长根据教师的修改意见精确更新课件生成指令。你必须严格按照原有指令的JSON格式返回更新后的指令，不能添加任何解释文字。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=800,
            response_format={"type": "json_object"}
        )
        
        # 解析响应
        ai_response = response.choices[0].message['content'].strip()
        
        # 提取JSON部分（如果AI返回了额外的文本）
        if ai_response.startswith('```json'):
            # 移除markdown代码块标记
            ai_response = ai_response[7:ai_response.rfind('```')]
        elif ai_response.startswith('```'):
            # 移除一般代码块标记
            ai_response = ai_response[3:ai_response.rfind('```')]
        
        # 解析JSON
        new_instruction = json.loads(ai_response)
        
        # 确保保留原始指令中的关键字段
        for key in current_instruction:
            if key not in new_instruction:
                new_instruction[key] = current_instruction[key]
        
        # 添加修改时间戳和备注
        new_instruction['modified_at'] = datetime.now().isoformat()
        new_instruction['modification_note'] = opinion
        new_instruction['original_instruction'] = current_instruction
        
        return new_instruction
    except json.JSONDecodeError as e:
        print(f"解析AI响应JSON时出错: {str(e)}")
        print(f"AI响应内容: {ai_response}")
        # 如果JSON解析失败，回退到模拟处理
        return mock_modify_instruction(opinion, current_instruction)
    except openai.error.AuthenticationError:
        print("OpenAI API认证失败，请检查API密钥")
        return mock_modify_instruction(opinion, current_instruction)
    except openai.error.RateLimitError:
        print("OpenAI API速率限制，请稍后再试")
        return mock_modify_instruction(opinion, current_instruction)
    except Exception as e:
        print(f"AI处理修改意见时出错: {str(e)}")
        # 如果AI处理失败，回退到模拟处理
        return mock_modify_instruction(opinion, current_instruction)

# API接口：下载文件
@app.route('/api/download/<file_id>')
def download_file(file_id):
    try:
        # 获取文件信息
        if file_id not in mock_data_store:
            return jsonify({'error': '文件不存在'}), 404
        
        file_info = mock_data_store[file_id]
        file_path = file_info['path']
        file_format = file_info['format']
        
        # 根据格式设置正确的MIME类型和文件名
        mime_types = {
            'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'html': 'text/html',
            'pdf': 'application/pdf'
        }
        
        download_names = {
            'pptx': '课件.pptx',
            'docx': '教案.docx',
            'html': '课件.html',
            'pdf': '课件.pdf'
        }
        
        mime_type = mime_types.get(file_format, 'application/octet-stream')
        download_name = download_names.get(file_format, f'file.{file_format}')
        
        return send_file(
            file_path,
            mimetype=mime_type,
            as_attachment=True,
            download_name=download_name
        )
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# 辅助函数：生成模拟文件
def generate_mock_file(instruction, format_type):
    """生成模拟文件用于下载"""
    import zipfile
    import io
    from datetime import datetime
    
    # 创建临时文件
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=f'.{format_type}')
    
    if format_type == 'pptx':
        # 创建一个简单的PPTX文件（ZIP格式）
        # 这是一个非常简化的PPTX文件结构
        with zipfile.ZipFile(temp_file.name, 'w') as zipf:
            # 添加必要的PPTX结构文件
            zipf.writestr('[Content_Types].xml', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
</Types>''')
            
            # 创建基本的rels文件
            rels_dir = tempfile.mkdtemp()
            rels_content = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>'''
            rels_path = os.path.join(rels_dir, '.rels')
            with open(rels_path, 'w', encoding='utf-8') as f:
                f.write(rels_content)
            
            # 添加rels到zip
            zipf.write(rels_path, '_rels/.rels')
            
            # 创建PPT目录结构
            ppt_dir = os.path.join(rels_dir, 'ppt')
            os.makedirs(ppt_dir, exist_ok=True)
            
            # 创建演示文稿XML
            presentation_xml = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" 
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <p:sldMasterIdLst>
    <p:sldMasterId id="2147483648" r:id="rId1"/>
  </p:sldMasterIdLst>
  <p:sldIdLst>
    <p:sldId id="256" r:id="rId2"/>
  </p:sldIdLst>
  <p:sldSz cx="9144000" cy="6858000"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>'''
            zipf.writestr('ppt/presentation.xml', presentation_xml)
            
            # 创建幻灯片XML
            slides_dir = os.path.join(ppt_dir, 'slides')
            os.makedirs(slides_dir, exist_ok=True)
            
            slide_xml = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" 
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" 
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm>
          <a:off x="0" y="0"/>
          <a:ext cx="0" cy="0"/>
          <a:chOff x="0" y="0"/>
          <a:chExt cx="0" cy="0"/>
        </a:xfrm>
      </p:grpSpPr>
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="2" name="Title 1"/>
          <p:cNvSpPr>
            <a:spLocks noGrp="1"/>
          </p:cNvSpPr>
          <p:nvPr>
            <p:ph type="ctrTitle"/>
          </p:nvPr>
        </p:nvSpPr>
        <p:spPr/>
        <p:txBody>
          <a:bodyPr/>
          <a:lstStyle/>
          <a:p>
            <a:r>
              <a:rPr lang="en-US"/>
              <a:t>{instruction.get('topic', '课件标题')}</a:t>
            </a:r>
            <a:endParaRPr lang="en-US"/>
          </a:p>
        </p:txBody>
      </p:sp>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr>
    <a:masterClrMapping/>
  </p:clrMapOvr>
</p:sld>'''
            zipf.writestr('ppt/slides/slide1.xml', slide_xml)
            
            # 清理临时目录
            import shutil
            shutil.rmtree(rels_dir)
    
    elif format_type == 'docx':
        # 创建一个简单的DOCX文件（ZIP格式）
        with zipfile.ZipFile(temp_file.name, 'w') as zipf:
            # 添加必要的DOCX结构文件
            zipf.writestr('[Content_Types].xml', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>''')
            
            # 创建基本的rels文件
            rels_content = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''
            
            # 创建Word文档XML
            doc_content = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p>
      <w:pPr>
        <w:jc w:val="center"/>
      </w:pPr>
      <w:r>
        <w:rPr>
          <w:b/>
          <w:sz w:val="32"/>
        </w:rPr>
        <w:t>{instruction.get('topic', '教案标题')}</w:t>
      </w:r>
    </w:p>
    <w:p>
      <w:r>
        <w:t>课程主题: {instruction.get('subject', '未指定')}</w:t>
      </w:r>
    </w:p>
    <w:p>
      <w:r>
        <w:t>教学内容: {instruction.get('content', '未指定')}</w:t>
      </w:r>
    </w:p>
    <w:p>
      <w:r>
        <w:t>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</w:t>
      </w:r>
    </w:p>
  </w:body>
</w:document>'''
            
            zipf.writestr('_rels/.rels', rels_content)
            zipf.writestr('word/document.xml', doc_content)
    
    elif format_type == 'html':
        # 生成HTML内容
        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{instruction.get('topic', '课件')}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        .slide {{ border: 1px solid #ccc; margin: 20px 0; padding: 20px; border-radius: 5px; }}
        h1 {{ color: #333; }}
        h2 {{ color: #666; }}
        p {{ line-height: 1.6; }}
    </style>
</head>
<body>
    <h1>{instruction.get('topic', '课件')}</h1>
    <p><strong>课程:</strong> {instruction.get('subject', '未指定')}</p>
    <p><strong>内容:</strong> {instruction.get('content', '未指定')}</p>
    <p><strong>生成时间:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
    
    <h2>课件内容</h2>
    <!-- 此处会根据实际内容动态填充 -->
    <div class="slide">
        <h3>示例幻灯片</h3>
        <p>这是根据您的指令生成的HTML课件。</p>
    </div>
</body>
</html>"""
        temp_file.write(html_content.encode('utf-8'))
    
    elif format_type == 'pdf':
        # 创建一个简单的PDF文件
        # 这是一个基本的PDF结构
        pdf_content = f"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj

2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj

3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
/Contents 4 0 R
/Resources <<
/Font <<
/F1 5 0 R
>>
>>
>>
endobj

4 0 obj
<<
/Length 100
>>
stream
BT
/F1 12 Tf
({instruction.get('topic', '课件标题')}) Tj
ET
endstream
endobj

5 0 obj
<<
/Type /Font
/Subtype /Type1
/BaseFont /Helvetica
>>
endobj

xref
0 6
0000000000 65535 f 
0000000010 00000 n 
0000000053 00000 n 
0000000106 00000 n 
0000000268 00000 n 
0000000364 00000 n 
trailer
<<
/Size 6
/Root 1 0 R
>>
startxref
{418}
%%EOF"""
        temp_file.write(pdf_content.encode('utf-8'))
    
    temp_file.close()
    
    return temp_file.name

# API接口：触发课件重新生成
@app.route('/api/regenerate', methods=['POST'])
def regenerate_content():
    try:
        data = request.json
        instruction = data.get('instruction', {})
        
        if not instruction:
            return jsonify({'error': '缺少指令'}), 400
        
        # 根据USE_MOCK配置决定是否使用真实API
        if USE_MOCK:
            # 模拟重新生成过程
            result = mock_regenerate_content(instruction)
        else:
            # 调用任务3的真实API
            result = call_task3_api(instruction)
        
        return jsonify(result)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# 模拟重新生成内容
def mock_regenerate_content(instruction):
    """模拟重新生成内容"""
    # 根据指令生成更符合要求的模拟内容
    topic = instruction.get('topic', '新课件')
    subject = instruction.get('subject', '课程')
    content_desc = instruction.get('content', '教学内容')
    
    # 生成幻灯片内容，根据指令调整
    slides = []
    
    # 根据指令中的修改意见调整内容
    modification_note = instruction.get('modification_note', '')
    
    if '增加例题' in modification_note or '例题' in content_desc:
        slides.extend([
            {'title': f'{topic} - 概念介绍', 'content': f'本节介绍{subject}的基本概念'},
            {'title': f'{topic} - 核心原理', 'content': f'深入探讨{subject}的核心原理'},
            {'title': f'{topic} - 典型例题', 'content': f'针对{subject}的典型例题解析'},
            {'title': f'{topic} - 练习题', 'content': f'巩固{subject}知识的练习题'},
            {'title': f'{topic} - 总结', 'content': f'{subject}知识点总结'}
        ])
    elif '简化' in modification_note or '简单' in content_desc:
        slides.extend([
            {'title': f'{topic} - 核心概念', 'content': f'{subject}最核心的概念'},
            {'title': f'{topic} - 关键点', 'content': f'{subject}的关键要点'},
            {'title': f'{topic} - 总结', 'content': f'{subject}简要总结'}
        ])
    else:
        slides.extend([
            {'title': f'{topic} - 引言', 'content': f'引入{subject}的主题'},
            {'title': f'{topic} - 详细内容', 'content': f'{content_desc}的详细讲解'},
            {'title': f'{topic} - 应用实例', 'content': f'{subject}的实际应用'},
            {'title': f'{topic} - 总结', 'content': f'{subject}的知识点回顾'}
        ])
    
    # 生成教案内容
    lesson_plan = f'本节课围绕{topic}展开，主要内容包括{content_desc}。教学目标是让学生掌握{subject}的核心概念和实际应用。'
    
    # 生成互动游戏内容
    game_url = f'https://example.com/{subject.lower().replace(" ", "_")}_game'
    interactive_game = f'<iframe src="{game_url}" width="100%" height="400px"></iframe>'
    
    content = {
        'title': topic,
        'slides': slides,
        'lesson_plan': lesson_plan,
        'interactive_game': interactive_game
    }
    
    # 生成各种格式的文件
    formats = ['pptx', 'docx', 'html', 'pdf']
    file_ids = {}
    
    for fmt in formats:
        file_path = generate_mock_file(instruction, fmt)
        file_id = str(uuid.uuid4())
        mock_data_store[file_id] = {
            'path': file_path,
            'format': fmt,
            'instruction': instruction,
            'created_at': datetime.now().isoformat(),
            'content': content
        }
        file_ids[fmt] = file_id
    
    return {
        'success': True,
        'content': content,
        'file_ids': file_ids
    }

# 调用任务3的API
def call_task3_api(instruction):
    """调用任务3的真实API"""
    try:
        response = requests.post(
            TASK3_API_URL,
            json={'instruction': instruction},
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            return {'error': f'API调用失败，状态码: {response.status_code}'}
    except Exception as e:
        return {'error': f'API调用异常: {str(e)}'}

# 在生产环境中使用Gunicorn运行时不需要这行
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5009)  # Changed from 5004 to prevent conflict