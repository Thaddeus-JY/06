#!/usr/bin/env python3
"""
增强版HTTP服务器，用于提供带文件上传功能的课件迭代优化界面
"""

import http.server
import socketserver
import json
import urllib.parse
from pathlib import Path
import mimetypes
import os
import tempfile
import uuid
from datetime import datetime

# 用于存储上传的文件信息
uploaded_files_store = {}
version_history = []

class OptimizerHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        # 解析URL
        parsed_path = urllib.parse.urlparse(self.path)
        path = parsed_path.path

        # 如果请求API相关路径，处理API请求
        if path.startswith('/api/'):
            self.handle_api_request(path, parsed_path.query)
        else:
            # 处理静态文件请求
            self.serve_static_file(path)

    def do_POST(self):
        # 解析URL
        parsed_path = urllib.parse.urlparse(self.path)
        path = parsed_path.path

        # 获取内容长度
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)

        # 处理API请求
        if path.startswith('/api/'):
            self.handle_api_post_request(path, post_data)
        else:
            self.send_response(404)
            self.end_headers()

    def serve_static_file(self, path):
        """提供静态文件服务"""
        if path == '/' or path == '/optimizer' or path == '/iteration':
            # 返回迭代优化主界面
            self.send_html_response(self.get_optimizer_html())
        elif path == '/simple_iteration.html':
            # 返回简化版迭代界面
            self.send_html_response(self.get_simple_optimizer_html())
        else:
            # 尝试提供文件系统中的文件
            # 确保不超出当前目录
            safe_path = os.path.normpath(path).lstrip('/')
            file_path = os.path.join(os.getcwd(), safe_path)

            if os.path.exists(file_path) and os.path.isfile(file_path):
                self.serve_file(file_path)
            else:
                # 返回简化版界面作为默认页面
                self.send_html_response(self.get_simple_optimizer_html())

    def serve_file(self, file_path):
        """提供具体文件服务"""
        mime_type, _ = mimetypes.guess_type(file_path)
        if mime_type is None:
            mime_type = 'application/octet-stream'

        self.send_response(200)
        self.send_header('Content-type', mime_type)
        self.end_headers()

        with open(file_path, 'rb') as f:
            self.wfile.write(f.read())

    def handle_api_request(self, path, query):
        """处理API GET请求"""
        if path == '/api/recent-files':
            self.send_json_response(self.get_recent_files())
        elif path == '/api/version-history':
            self.send_json_response(self.get_version_history())
        elif path == '/api/upload-history':
            self.send_json_response(self.get_upload_history())
        else:
            self.send_error(404)

    def handle_api_post_request(self, path, post_data):
        """处理API POST请求"""
        if path == '/api/upload':
            self.handle_file_upload(post_data)
        else:
            self.send_error(404)

    def handle_file_upload(self, post_data):
        """处理文件上传"""
        try:
            # 简化的文件上传处理
            # 在实际实现中，这里会解析multipart/form-data
            file_id = str(uuid.uuid4())
            filename = "uploaded_file_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".txt"

            # 模拟保存文件信息
            file_info = {
                'id': file_id,
                'filename': filename,
                'size': len(post_data),
                'uploaded_at': datetime.now().isoformat(),
                'content_preview': post_data.decode('utf-8', errors='ignore')[:200] + "..."
            }

            uploaded_files_store[file_id] = file_info
            version_history.append({
                'id': file_id,
                'type': 'upload',
                'description': f'上传了文件: {filename}',
                'timestamp': datetime.now().isoformat()
            })

            self.send_json_response({
                'success': True,
                'file_id': file_id,
                'message': f'文件 {filename} 上传成功！'
            })
        except Exception as e:
            self.send_json_response({
                'success': False,
                'error': str(e)
            }, status_code=500)

    def get_recent_files(self):
        """获取最近上传的文件"""
        recent = list(uploaded_files_store.values())
        recent.sort(key=lambda x: x['uploaded_at'], reverse=True)
        return recent[:10]  # 返回最近10个

    def get_version_history(self):
        """获取版本历史"""
        return version_history[-20:]  # 返回最近20个操作

    def get_upload_history(self):
        """获取上传历史"""
        uploads = [item for item in version_history if item['type'] == 'upload']
        return uploads[-20:]  # 返回最近20次上传

    def send_html_response(self, html_content):
        """发送HTML响应"""
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(html_content.encode('utf-8'))

    def send_json_response(self, data, status_code=200):
        """发送JSON响应"""
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def get_optimizer_html(self):
        """返回增强版迭代优化界面HTML"""
        return '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>增强版课件迭代优化系统</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    <style>
        :root {
            --primary: #4f46e5;
            --primary-dark: #4338ca;
            --secondary: #f9fafb;
            --accent: #ec4899;
            --success: #10b981;
            --warning: #f59e0b;
            --danger: #ef4444;
        }

        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
            color: #333;
            line-height: 1.6;
            min-height: 100vh;
        }

        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }

        header {
            text-align: center;
            margin-bottom: 30px;
            padding: 20px;
            background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%);
            color: white;
            border-radius: 15px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.1);
        }

        h1 {
            font-size: 2.5rem;
            margin-bottom: 10px;
        }

        .subtitle {
            font-size: 1.2rem;
            opacity: 0.9;
        }

        .main-layout {
            display: grid;
            grid-template-columns: 350px 1fr 400px;
            gap: 25px;
        }

        @media (max-width: 1200px) {
            .main-layout {
                grid-template-columns: 1fr 1fr;
            }

            .sidebar-right {
                grid-column: span 2;
            }
        }

        @media (max-width: 768px) {
            .main-layout {
                grid-template-columns: 1fr;
            }
        }

        .panel {
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 8px 20px rgba(0,0,0,0.08);
        }

        .panel-title {
            font-size: 1.4rem;
            color: var(--primary);
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #f0f0f0;
            display: flex;
            align-items: center;
            gap: 10px;
        }

        textarea {
            width: 100%;
            min-height: 150px;
            padding: 15px;
            border: 2px solid #e2e8f0;
            border-radius: 10px;
            font-family: inherit;
            font-size: 1rem;
            resize: vertical;
            transition: border-color 0.3s ease;
        }

        textarea:focus {
            outline: none;
            border-color: var(--primary);
            box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.1);
        }

        .btn {
            background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%);
            color: white;
            border: none;
            padding: 12px 25px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 1rem;
            font-weight: 500;
            transition: all 0.3s ease;
            display: inline-flex;
            align-items: center;
            gap: 8px;
        }

        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(79, 70, 229, 0.3);
        }

        .btn:active {
            transform: translateY(0);
        }

        .btn-block {
            display: block;
            width: 100%;
            text-align: center;
        }

        .btn-success {
            background: linear-gradient(135deg, var(--success) 0%, #059669 100%);
        }

        .btn-warning {
            background: linear-gradient(135deg, var(--warning) 0%, #d97706 100%);
        }

        .btn-accent {
            background: linear-gradient(135deg, var(--accent) 0%, #db2777 100%);
        }

        .upload-area {
            border: 3px dashed #cbd5e1;
            border-radius: 12px;
            padding: 40px 20px;
            text-align: center;
            background: #f8fafc;
            transition: all 0.3s ease;
            cursor: pointer;
            margin-bottom: 20px;
        }

        .upload-area:hover, .upload-area.drag-over {
            border-color: var(--primary);
            background: #eff6ff;
            transform: translateY(-2px);
        }

        .upload-area i {
            font-size: 3.5rem;
            color: #94a3b8;
            margin-bottom: 15px;
        }

        .upload-area:hover i {
            color: var(--primary);
        }

        .file-list {
            list-style: none;
        }

        .file-item {
            padding: 12px 15px;
            background: #f8fafc;
            border-radius: 8px;
            margin-bottom: 8px;
            display: flex;
            align-items: center;
            gap: 10px;
            transition: background 0.3s ease;
        }

        .file-item:hover {
            background: #f1f5f9;
        }

        .file-item i {
            color: var(--primary);
        }

        .history-item {
            padding: 12px 15px;
            background: #f8fafc;
            border-radius: 8px;
            margin-bottom: 8px;
            font-size: 0.9rem;
        }

        .history-item.success { border-left: 4px solid var(--success); }
        .history-item.warning { border-left: 4px solid var(--warning); }
        .history-item.danger { border-left: 4px solid var(--danger); }

        .slide-preview {
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 15px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.05);
            border: 1px solid #eaeaea;
        }

        .slide-title {
            font-size: 1.3rem;
            color: #2d3748;
            margin: 0 0 12px 0;
            padding-bottom: 8px;
            border-bottom: 2px solid #edf2f7;
        }

        .slide-content {
            color: #4a5568;
            line-height: 1.7;
        }

        .notification {
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 15px 25px;
            border-radius: 8px;
            color: white;
            font-weight: 500;
            box-shadow: 0 5px 15px rgba(0,0,0,0.2);
            z-index: 1000;
            display: none;
        }

        .notification.show {
            display: block;
            animation: slideIn 0.3s ease;
        }

        .notification.success { background: var(--success); }
        .notification.error { background: var(--danger); }
        .notification.info { background: var(--primary); }

        @keyframes slideIn {
            from { transform: translateX(100%); opacity: 0; }
            to { transform: translateX(0); opacity: 1; }
        }

        .tab-buttons {
            display: flex;
            gap: 5px;
            margin-bottom: 20px;
        }

        .tab-button {
            flex: 1;
            padding: 12px;
            background: #e2e8f0;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-weight: 500;
            transition: all 0.3s ease;
        }

        .tab-button.active {
            background: var(--primary);
            color: white;
        }

        .tab-content {
            display: none;
        }

        .tab-content.active {
            display: block;
        }

        .stats-card {
            background: linear-gradient(135deg, #dbeafe 0%, #bfdbfe 100%);
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            text-align: center;
        }

        .stats-number {
            font-size: 2.5rem;
            font-weight: bold;
            color: var(--primary);
            margin-bottom: 5px;
        }

        .stats-label {
            color: #4b5563;
            font-size: 0.9rem;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1><i class="fas fa-sync-alt"></i> 增强版课件迭代优化系统</h1>
            <div class="subtitle">智能上传 · 精准修改 · 持续优化</div>
        </header>

        <div class="main-layout">
            <!-- 左侧面板：上传和历史 -->
            <div class="panel sidebar-left">
                <h2 class="panel-title"><i class="fas fa-file-upload"></i> 文件管理</h2>

                <div class="upload-area" id="uploadArea">
                    <i class="fas fa-cloud-upload-alt"></i>
                    <h3>上传课件文件</h3>
                    <p>支持PPT, PPTX, PDF, DOCX格式</p>
                    <small>或将文件拖拽至此区域</small>
                    <input type="file" id="fileInput" multiple accept=".ppt,.pptx,.pdf,.docx,.doc" style="display: none;">
                </div>

                <button class="btn btn-block" onclick="document.getElementById('fileInput').click()">
                    <i class="fas fa-folder-open"></i> 选择文件
                </button>

                <h3 style="margin: 25px 0 15px; color: #4a5568;">最近上传</h3>
                <ul class="file-list" id="recentFilesList">
                    <li class="file-item">
                        <i class="fas fa-exclamation-circle"></i>
                        <span>暂无上传文件</span>
                    </li>
                </ul>

                <h3 style="margin: 25px 0 15px; color: #4a5568;">上传历史</h3>
                <div id="uploadHistoryList">
                    <div class="history-item">
                        <i class="fas fa-history"></i> 暂无历史记录
                    </div>
                </div>
            </div>

            <!-- 中间面板：优化输入和预览 -->
            <div class="panel">
                <h2 class="panel-title"><i class="fas fa-sliders-h"></i> 课件优化</h2>

                <div class="tab-buttons">
                    <button class="tab-button active" onclick="switchTab('modify')">📝 修改优化</button>
                    <button class="tab-button" onclick="switchTab('generate')">🤖 智能生成</button>
                </div>

                <div id="modifyTab" class="tab-content active">
                    <p>描述您希望对课件进行的更改，AI将理解您的意图并提出优化方案：</p>
                    <textarea id="modificationInput" placeholder="例如：'增加更多关于函数极限的例题'、'简化第二页的布局'、'在第三页添加图表说明'..."></textarea>

                    <div style="margin-top: 15px; display: flex; gap: 10px; flex-wrap: wrap;">
                        <button class="btn" onclick="processModification()">
                            <i class="fas fa-magic"></i> AI优化
                        </button>
                        <button class="btn btn-success" onclick="resetToOriginal()">
                            <i class="fas fa-undo"></i> 重置
                        </button>
                        <button class="btn btn-warning" onclick="simulateExport()">
                            <i class="fas fa-download"></i> 导出
                        </button>
                    </div>
                </div>

                <div id="generateTab" class="tab-content">
                    <p>输入课件主题和要求，AI将为您生成全新的课件内容：</p>
                    <textarea id="generationInput" placeholder="例如：'创建一个关于微积分基础的课件，包含定义、性质和简单例题...'"></textarea>

                    <div style="margin-top: 15px;">
                        <button class="btn" onclick="generateContent()">
                            <i class="fas fa-wand-magic-sparkles"></i> 生成课件
                        </button>
                    </div>
                </div>

                <div style="margin-top: 30px;">
                    <h3>优化结果预览</h3>
                    <div id="previewArea" style="min-height: 300px; padding: 20px; background: #f8fafc; border-radius: 10px;">
                        <div style="text-align: center; padding: 40px 20px; color: #718096;">
                            <i class="fas fa-chart-line" style="font-size: 3rem; margin-bottom: 15px;"></i>
                            <h4>等待优化结果</h4>
                            <p>输入您的修改意见并点击优化按钮，预览将在此处显示</p>
                        </div>
                    </div>
                </div>
            </div>

            <!-- 右侧面板：统计和快捷操作 -->
            <div class="panel sidebar-right">
                <h2 class="panel-title"><i class="fas fa-chart-bar"></i> 优化统计</h2>

                <div class="stats-card">
                    <div class="stats-number" id="iterationCount">0</div>
                    <div class="stats-label">迭代次数</div>
                </div>

                <div class="stats-card">
                    <div class="stats-number" id="fileCount">0</div>
                    <div class="stats-label">处理文件</div>
                </div>

                <div class="stats-card">
                    <div class="stats-number" id="optimizationCount">0</div>
                    <div class="stats-label">优化操作</div>
                </div>

                <h3 style="margin: 25px 0 15px; color: #4a5568;">快捷操作</h3>
                <div style="display: flex; flex-direction: column; gap: 10px;">
                    <button class="btn btn-accent" onclick="quickOptimization('add_examples')">
                        <i class="fas fa-plus-circle"></i> 增加例题
                    </button>
                    <button class="btn btn-accent" onclick="quickOptimization('simplify')">
                        <i class="fas fa-compress-alt"></i> 简化内容
                    </button>
                    <button class="btn btn-accent" onclick="quickOptimization('add_visuals')">
                        <i class="fas fa-chart-bar"></i> 添加图表
                    </button>
                    <button class="btn btn-accent" onclick="quickOptimization('improve_clarity')">
                        <i class="fas fa-lightbulb"></i> 提升清晰度
                    </button>
                </div>

                <h3 style="margin: 25px 0 15px; color: #4a5568;">版本历史</h3>
                <div id="versionHistoryList">
                    <div class="history-item">
                        <i class="fas fa-history"></i> 暂无历史记录
                    </div>
                </div>
            </div>
        </div>
    </div>

    <div class="notification" id="notification"></div>

    <script>
        // 模拟的原始课件内容
        const originalContent = {
            title: "数学分析 - 函数与极限",
            slides: [
                {
                    title: "函数的基本概念",
                    content: "函数是一种特殊的关系，将一个集合的每个元素映射到另一个集合的唯一元素。形式上，函数f从集合A到集合B是指一个规则，对于A中的每个元素x，都有B中唯一确定的元素y与之对应，记作f(x)=y。"
                },
                {
                    title: "极限的定义",
                    content: "极限是数学分析中最基本的概念之一。直观地说，当自变量x无限接近某个值a时，函数f(x)无限接近某个常数L，则称L是f(x)当x趋于a时的极限。形式化定义为：对于任意给定的正数ε，存在正数δ，使得当0<|x-a|<δ时，恒有|f(x)-L|<ε。"
                },
                {
                    title: "连续性的概念",
                    content: "函数f在点a处连续，当且仅当满足三个条件：1)f(a)有定义；2)lim(x→a)f(x)存在；3)lim(x→a)f(x)=f(a)。直观地讲，连续函数的图像是一条不间断的曲线。"
                }
            ]
        };

        let currentContent = JSON.parse(JSON.stringify(originalContent)); // 深拷贝
        let iterationCount = 0;
        let optimizationHistory = [];

        // 页面加载时获取数据
        document.addEventListener('DOMContentLoaded', function() {
            loadRecentFiles();
            loadVersionHistory();
            updateStats();

            // 文件上传处理
            document.getElementById('fileInput').addEventListener('change', handleFileSelect);
            document.getElementById('uploadArea').addEventListener('click', function() {
                document.getElementById('fileInput').click();
            });
        });

        function loadRecentFiles() {
            fetch('/api/recent-files')
                .then(response => response.json())
                .then(files => {
                    const fileList = document.getElementById('recentFilesList');
                    if (files.length > 0) {
                        fileList.innerHTML = files.map(file =>
                            '<li class="file-item">' +
                            '<i class="fas fa-file"></i>' +
                            '<span>' + file.filename + '</span>' +
                            '</li>'
                        ).join('');
                    } else {
                        fileList.innerHTML = '<li class="file-item"><i class="fas fa-exclamation-circle"></i><span>暂无上传文件</span></li>';
                    }
                })
                .catch(err => console.error('获取最近文件失败:', err));
        }

        function loadVersionHistory() {
            fetch('/api/version-history')
                .then(response => response.json())
                .then(history => {
                    const historyList = document.getElementById('versionHistoryList');
                    if (history.length > 0) {
                        historyList.innerHTML = history.map(item =>
                            '<div class="history-item">' +
                            '<i class="fas fa-' + (item.type === 'upload' ? 'file-upload' : 'magic') + '"></i> ' +
                            item.description +
                            '<small style="float: right; color: #718096;">' + new Date(item.timestamp).toLocaleTimeString() + '</small>' +
                            '</div>'
                        ).join('');
                    } else {
                        historyList.innerHTML = '<div class="history-item"><i class="fas fa-history"></i> 暂无历史记录</div>';
                    }
                })
                .catch(err => console.error('获取版本历史失败:', err));
        }

        function handleFileSelect(event) {
            const files = event.target.files;
            if (files.length > 0) {
                // 模拟上传过程
                showNotification('正在上传文件...', 'info');

                // 在实际实现中，这里会通过FormData发送文件到后端
                // 模拟上传成功
                setTimeout(() => {
                    showNotification(`成功上传 ${files.length} 个文件！`, 'success');
                    loadRecentFiles();
                    loadVersionHistory();
                    updateStats();
                }, 1500);
            }
        }

        function processModification() {
            const modificationText = document.getElementById('modificationInput').value.trim();

            if (!modificationText) {
                showNotification('请输入您的修改意见！', 'error');
                return;
            }

            showNotification('AI正在处理您的修改意见...', 'info');

            // 模拟AI处理过程
            setTimeout(() => {
                // 基于用户输入生成模拟的优化结果
                const optimizedContent = simulateOptimization(modificationText, currentContent);

                // 更新当前内容
                currentContent = optimizedContent;
                iterationCount++;
                optimizationHistory.push({
                    modification: modificationText,
                    timestamp: new Date().toISOString()
                });

                // 渲染预览
                renderPreview();

                // 更新统计数据
                updateStats();

                // 更新历史记录
                loadVersionHistory();

                // 清空输入框
                document.getElementById('modificationInput').value = '';

                showNotification('优化完成！', 'success');
            }, 1500);
        }

        function simulateOptimization(modification, content) {
            // 根据用户修改意见生成模拟的优化结果
            const newContent = JSON.parse(JSON.stringify(content));

            // 简单的关键词匹配逻辑
            if (modification.includes('例题') || modification.includes('题目') || modification.includes('练习')) {
                newContent.slides[0].content += `<br><br><strong>📘 示例题目：</strong><br>1. 设f(x)=x²，求f(2)的值。<br>2. 验证函数f(x)=sin(x)在x=0处的连续性。<br>3. 计算极限 lim(x→0) sin(x)/x 的值。`;
            }

            if (modification.includes('简化') || modification.includes('简单') || modification.includes('精简')) {
                newContent.slides = newContent.slides.slice(0, 2); // 减少幻灯片数量
                newContent.slides[0].content = newContent.slides[0].content.substring(0, 200) + "...<br><em>（内容已简化，重点突出核心概念）</em>";
            }

            if (modification.includes('图表') || modification.includes('图形') || modification.includes('图像')) {
                newContent.slides[1].content += `<br><br><div style="text-align: center; padding: 15px; background: #f0f9ff; border-radius: 8px; margin: 15px 0; border: 1px solid #bae6fd;"><i class="fas fa-chart-line" style="font-size: 2rem; color: #3b82f6; margin-bottom: 10px; display: block;"></i><strong>📊 函数图像示意：</strong><br>在这里插入函数图像，展示函数的变化趋势和关键特征点，帮助学生直观理解抽象概念。</div>`;
            }

            if (modification.includes('增加') || modification.includes('添加') || modification.includes('补充')) {
                newContent.slides.push({
                    title: "拓展内容与应用",
                    content: `根据您的要求，新增了与<strong>"${modification}"</strong>相关的拓展内容。这部分内容将帮助学生更好地理解主题的实际应用场景，并提供进一步学习的方向指引。`
                });
            }

            if (modification.includes('布局') || modification.includes('结构') || modification.includes('排版')) {
                newContent.slides.forEach(slide => {
                    slide.content = `<div style="text-align: left; line-height: 1.8; background: #f8fafc; padding: 15px; border-radius: 6px;">${slide.content.replace(/\\./g, '.<br>')}</div>`;
                });
            }

            // 如果没有识别到特定关键词，进行通用优化
            if (JSON.stringify(newContent.slides) === JSON.stringify(content.slides)) {
                newContent.slides[0].content += `<br><br><div style="background: #d1fae5; padding: 12px; border-radius: 6px; border-left: 4px solid #10b981;"><strong>💡 优化提示：</strong>已根据您的意见进行内容调整，增强了可读性和教学效果。</div>`;
            }

            return newContent;
        }

        function renderPreview() {
            const previewArea = document.getElementById('previewArea');
            let html = `<h3 style="margin-bottom: 20px; color: var(--primary);">${currentContent.title}</h3>`;

            currentContent.slides.forEach((slide, index) => {
                html += `
                    <div class="slide-preview">
                        <div class="slide-title">${index + 1}. ${slide.title}</div>
                        <div class="slide-content">${slide.content}</div>
                    </div>
                `;
            });

            previewArea.innerHTML = html;
        }

        function resetToOriginal() {
            currentContent = JSON.parse(JSON.stringify(originalContent));
            iterationCount = 0;
            optimizationHistory = [{
                modification: "重置为原始版本",
                timestamp: new Date().toISOString()
            }];

            renderPreview();
            updateStats();
            showNotification('已重置为原始版本', 'success');
        }

        function simulateExport() {
            showNotification('课件已导出！（模拟功能）', 'success');
            // 在实际应用中，这里会生成PPT、PDF或其他格式的文件
        }

        function generateContent() {
            const generationText = document.getElementById('generationInput').value.trim();

            if (!generationText) {
                showNotification('请输入课件生成要求！', 'error');
                return;
            }

            showNotification('AI正在生成新课件...', 'info');

            // 模拟生成过程
            setTimeout(() => {
                // 模拟生成新的课件内容
                currentContent = {
                    title: "AI生成课件: " + generationText.substring(0, 30) + (generationText.length > 30 ? "..." : ""),
                    slides: [
                        {
                            title: "主题介绍",
                            content: `本课件围绕"${generationText}"这一主题展开，旨在帮助学生理解核心概念及其应用。`
                        },
                        {
                            title: "核心内容",
                            content: `根据您的要求，这里是关于"${generationText}"的主要内容，包含详细的解释和说明。`
                        },
                        {
                            title: "实例分析",
                            content: `通过具体实例分析，加深对"${generationText}"概念的理解和应用能力。`
                        },
                        {
                            title: "总结与展望",
                            content: `总结本课件学习要点，展望"${generationText}"领域的未来发展方向。`
                        }
                    ]
                };

                iterationCount++;
                optimizationHistory.push({
                    modification: `AI生成: ${generationText}`,
                    timestamp: new Date().toISOString()
                });

                renderPreview();
                updateStats();
                loadVersionHistory();

                document.getElementById('generationInput').value = '';

                showNotification('课件生成完成！', 'success');
            }, 2000);
        }

        function quickOptimization(type) {
            let suggestion = "";
            switch(type) {
                case 'add_examples':
                    suggestion = "增加更多典型例题和解题步骤";
                    break;
                case 'simplify':
                    suggestion = "简化表述，突出重点概念";
                    break;
                case 'add_visuals':
                    suggestion = "添加图表、图像等视觉元素";
                    break;
                case 'improve_clarity':
                    suggestion = "提升内容清晰度和易懂性";
                    break;
            }

            document.getElementById('modificationInput').value = suggestion;
            processModification();
        }

        function switchTab(tabName) {
            // 隐藏所有标签内容
            document.querySelectorAll('.tab-content').forEach(tab => {
                tab.classList.remove('active');
            });

            // 移除所有标签按钮的激活状态
            document.querySelectorAll('.tab-button').forEach(button => {
                button.classList.remove('active');
            });

            // 激活选定的标签
            document.getElementById(tabName + 'Tab').classList.add('active');
            event.target.classList.add('active');
        }

        function updateStats() {
            document.getElementById('iterationCount').textContent = iterationCount;
            document.getElementById('optimizationCount').textContent = optimizationHistory.length;

            // 模拟文件计数
            fetch('/api/recent-files')
                .then(response => response.json())
                .then(files => {
                    document.getElementById('fileCount').textContent = files.length;
                });
        }

        function showNotification(message, type) {
            const notification = document.getElementById('notification');
            notification.textContent = message;
            notification.className = 'notification show ' + type;

            setTimeout(() => {
                notification.className = 'notification';
            }, 3000);
        }
    </script>
</body>
</html>
        '''

    def get_simple_optimizer_html(self):
        """返回简化版迭代优化界面HTML"""
        return '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>课件迭代优化系统</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
            color: #333;
            line-height: 1.6;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
            overflow: hidden;
        }
        header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        h1 {
            margin: 0;
            font-size: 2.5rem;
            font-weight: 700;
        }
        .subtitle {
            margin-top: 10px;
            opacity: 0.9;
            font-size: 1.2rem;
        }
        .main-content {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 30px;
            padding: 30px;
        }
        @media (max-width: 900px) {
            .main-content {
                grid-template-columns: 1fr;
            }
        }
        .panel {
            background: #f8f9fa;
            border-radius: 12px;
            padding: 25px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.05);
        }
        .panel-title {
            font-size: 1.5rem;
            color: #4a5568;
            margin-top: 0;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #e2e8f0;
        }
        textarea {
            width: 100%;
            min-height: 150px;
            padding: 15px;
            border: 2px solid #e2e8f0;
            border-radius: 8px;
            font-family: inherit;
            font-size: 1rem;
            resize: vertical;
            box-sizing: border-box;
        }
        textarea:focus {
            outline: none;
            border-color: #667eea;
            box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
        }
        .btn {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            padding: 12px 25px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 1rem;
            font-weight: 500;
            margin-top: 15px;
            transition: all 0.3s ease;
        }
        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
        }
        .btn:active {
            transform: translateY(0);
        }
        .result-container {
            margin-top: 20px;
            padding: 20px;
            background: white;
            border-radius: 8px;
            border-left: 4px solid #667eea;
            display: none;
        }
        .slide-preview {
            background: white;
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 15px;
            box-shadow: 0 3px 10px rgba(0,0,0,0.08);
            border: 1px solid #eaeaea;
        }
        .slide-title {
            font-size: 1.4rem;
            color: #2d3748;
            margin: 0 0 10px 0;
            padding-bottom: 8px;
            border-bottom: 1px solid #edf2f7;
        }
        .slide-content {
            color: #4a5568;
            line-height: 1.7;
        }
        .controls {
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }
        .feature-list {
            list-style-type: none;
            padding: 0;
        }
        .feature-list li {
            padding: 10px 0;
            border-bottom: 1px solid #edf2f7;
            display: flex;
            align-items: center;
        }
        .feature-list li:last-child {
            border-bottom: none;
        }
        .feature-list li::before {
            content: "✓";
            color: #48bb78;
            font-weight: bold;
            display: inline-block;
            width: 20px;
            margin-right: 10px;
            font-size: 1.2rem;
        }
        .iteration-history {
            max-height: 300px;
            overflow-y: auto;
        }
        .iteration-item {
            padding: 10px;
            background: #f7fafc;
            border-radius: 6px;
            margin-bottom: 10px;
            font-size: 0.9rem;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🔄 课件迭代优化系统</h1>
            <div class="subtitle">基于AI的智能课件编辑与持续改进平台</div>
        </header>

        <div class="main-content">
            <div class="panel">
                <h2 class="panel-title">📝 输入您的修改意见</h2>
                <p>描述您希望对课件进行的更改，我们的AI助手将理解您的意图并提出优化方案：</p>
                <textarea id="modificationInput" placeholder="例如：'增加更多关于函数极限的例题'、'简化第二页的布局'、'在第三页添加图表说明'..."></textarea>

                <div class="controls">
                    <button class="btn" onclick="processModification()">✨ 生成优化方案</button>
                    <button class="btn" style="background: linear-gradient(135deg, #48bb78 0%, #38a169 100%);" onclick="resetToOriginal()"> 🔄 重置为原始版本</button>
                </div>

                <div class="panel" style="margin-top: 25px;">
                    <h3 class="panel-title">⚡ 核心功能</h3>
                    <ul class="feature-list">
                        <li>自然语言理解修改意图</li>
                        <li>AI驱动的智能内容优化</li>
                        <li>实时预览修改效果</li>
                        <li>多轮迭代持续改进</li>
                        <li>一键导出优化结果</li>
                        <li>修改历史追踪记录</li>
                    </ul>
                </div>
            </div>

            <div class="panel">
                <h2 class="panel-title">🎨 优化结果预览</h2>
                <div id="resultContainer" class="result-container">
                    <p><strong>基于您的修改意见，以下是优化后的课件内容：</strong></p>
                    <div id="previewArea"></div>

                    <div style="margin-top: 20px;">
                        <h3>🔄 迭代历史</h3>
                        <div id="historyArea" class="iteration-history">
                            <div class="iteration-item">原始版本 - 数学分析基础概念</div>
                        </div>
                    </div>

                    <div style="margin-top: 20px;">
                        <button class="btn" style="background: linear-gradient(135deg, #4299e1 0%, #3182ce 100%);" onclick="exportCurrent()">📥 导出当前版本</button>
                        <button class="btn" style="background: linear-gradient(135deg, #ed8936 0%, #dd6b20 100%);" onclick="continueIteration()"> ➕ 继续优化</button>
                    </div>
                </div>

                <div id="defaultPreview" style="text-align: center; padding: 40px 20px; color: #718096;">
                    <div style="font-size: 4rem; margin-bottom: 20px;">📚</div>
                    <h3>等待优化指令</h3>
                    <p>在左侧输入您的修改意见，点击"生成优化方案"按钮，预览将在此处显示。</p>
                </div>
            </div>
        </div>
    </div>

    <script>
        // 模拟的原始课件内容
        const originalContent = {
            title: "数学分析 - 函数与极限",
            slides: [
                {
                    title: "函数的基本概念",
                    content: "函数是一种特殊的关系，将一个集合的每个元素映射到另一个集合的唯一元素。形式上，函数f从集合A到集合B是指一个规则，对于A中的每个元素x，都有B中唯一确定的元素y与之对应，记作f(x)=y。"
                },
                {
                    title: "极限的定义",
                    content: "极限是数学分析中最基本的概念之一。直观地说，当自变量x无限接近某个值a时，函数f(x)无限接近某个常数L，则称L是f(x)当x趋于a时的极限。形式化定义为：对于任意给定的正数ε，存在正数δ，使得当0<|x-a|<δ时，恒有|f(x)-L|<ε。"
                },
                {
                    title: "连续性的概念",
                    content: "函数f在点a处连续，当且仅当满足三个条件：1)f(a)有定义；2)lim(x→a)f(x)存在；3)lim(x→a)f(x)=f(a)。直观地讲，连续函数的图像是一条不间断的曲线。"
                }
            ]
        };

        let currentContent = JSON.parse(JSON.stringify(originalContent)); // 深拷贝
        let iterationHistory = [{
            modification: "原始版本 - 数学分析基础概念",
            timestamp: new Date().toLocaleString()
        }];

        function processModification() {
            const modificationText = document.getElementById('modificationInput').value.trim();

            if (!modificationText) {
                alert('请输入您的修改意见！');
                return;
            }

            // 显示结果容器，隐藏默认预览
            document.getElementById('resultContainer').style.display = 'block';
            document.getElementById('defaultPreview').style.display = 'none';

            // 模拟AI处理过程
            setTimeout(() => {
                // 基于用户输入生成模拟的优化结果
                const optimizedContent = simulateOptimization(modificationText, currentContent);

                // 更新当前内容
                currentContent = optimizedContent;

                // 添加到迭代历史
                iterationHistory.push({
                    modification: modificationText,
                    timestamp: new Date().toLocaleString()
                });

                // 渲染预览
                renderPreview();

                // 渲染历史
                renderHistory();

                // 清空输入框
                document.getElementById('modificationInput').value = '';
            }, 800);
        }

        function simulateOptimization(modification, content) {
            // 根据用户修改意见生成模拟的优化结果
            const newContent = JSON.parse(JSON.stringify(content));

            // 简单的关键词匹配逻辑
            if (modification.includes('例题') || modification.includes('题目') || modification.includes('练习')) {
                newContent.slides[0].content += `<br><br><strong>示例题目：</strong><br>1. 设f(x)=x²，求f(2)的值。<br>2. 验证函数f(x)=sin(x)在x=0处的连续性。`;
            }

            if (modification.includes('简化') || modification.includes('简单') || modification.includes('精简')) {
                newContent.slides = newContent.slides.slice(0, 2); // 减少幻灯片数量
                newContent.slides[0].content = newContent.slides[0].content.substring(0, 150) + "...（内容已简化）";
            }

            if (modification.includes('图表') || modification.includes('图形') || modification.includes('图像')) {
                newContent.slides[1].content += `<br><br><div style="text-align: center; padding: 15px; background: #f7fafc; border-radius: 8px; margin: 10px 0;"><strong>📊 函数图像示意：</strong><br>在这里插入函数图像，展示函数的变化趋势和特征点。</div>`;
            }

            if (modification.includes('增加') || modification.includes('添加') || modification.includes('补充')) {
                newContent.slides.push({
                    title: "拓展内容",
                    content: `根据您的要求，新增了与"${modification}"相关的拓展内容。这部分内容将帮助学生更好地理解主题，并提供实际应用的视角。`
                });
            }

            if (modification.includes('布局') || modification.includes('结构') || modification.includes('排版')) {
                newContent.slides.forEach(slide => {
                    slide.content = `<div style="text-align: left; line-height: 1.8;">${slide.content.replace(/\\./g, '. ')}</div>`;
                });
            }

            if (modification.includes('案例') || modification.includes('实例')) {
                newContent.slides[2].content += `<br><br><div style="background: #feebc8; padding: 12px; border-radius: 6px;"><strong>案例分析：</strong><br>以具体实例说明连续性概念的应用，比如分段函数在连接点的连续性判断。</div>`;
            }

            // 如果没有识别到特定关键词，进行通用优化
            if (JSON.stringify(newContent.slides) === JSON.stringify(content.slides)) {
                newContent.slides[0].content += `<br><br><em>已根据您的意见进行优化，增强了内容的清晰度和易懂性。</em>`;
            }

            return newContent;
        }

        function renderPreview() {
            const previewArea = document.getElementById('previewArea');
            let html = `<h3>${currentContent.title}</h3>`;

            currentContent.slides.forEach((slide, index) => {
                html += `
                    <div class="slide-preview">
                        <div class="slide-title">${index + 1}. ${slide.title}</div>
                        <div class="slide-content">${slide.content}</div>
                    </div>
                `;
            });

            previewArea.innerHTML = html;
        }

        function renderHistory() {
            const historyArea = document.getElementById('historyArea');
            let html = '';

            iterationHistory.slice().reverse().forEach((item, index) => {
                html += `<div class="iteration-item"><strong>#${iterationHistory.length - index}:</strong> ${item.modification} <small style="float: right; color: #a0aec0;">${item.timestamp}</small></div>`;
            });

            historyArea.innerHTML = html;
        }

        function resetToOriginal() {
            currentContent = JSON.parse(JSON.stringify(originalContent));
            iterationHistory = [{
                modification: "原始版本 - 数学分析基础概念",
                timestamp: new Date().toLocaleString()
            }];

            document.getElementById('resultContainer').style.display = 'none';
            document.getElementById('defaultPreview').style.display = 'block';
            document.getElementById('modificationInput').value = '';
        }

        function exportCurrent() {
            alert('当前版本已导出！（模拟功能）');
            // 在实际应用中，这里会生成PPT、PDF或其他格式的文件
        }

        function continueIteration() {
            // 滚动到输入区域
            document.getElementById('modificationInput').focus();
        }

        // 页面加载时渲染原始内容
        window.onload = function() {
            renderHistory();
        };
    </script>
</body>
</html>
        '''

def run_server(port=8000):
    """启动HTTP服务器"""
    handler = OptimizerHTTPRequestHandler

    with socketserver.TCPServer(("", port), handler) as httpd:
        print(f"🚀 增强版迭代优化服务器已在端口 {port} 上启动")
        print(f"🌐 访问地址: http://localhost:{port}")
        print(f"📄 基础界面: http://localhost:{port}/simple_iteration.html")
        print(f"🔧 增强界面: http://localhost:{port}/optimizer")
        print("ℹ️  按 Ctrl+C 停止服务器")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n🛑 服务器已停止")

if __name__ == "__main__":
    import sys
    port = 8000
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print("使用默认端口 8000")

    run_server(port)