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
import base64
from io import BytesIO

# 加载环境变量
load_dotenv()

from concurrent.futures import ThreadPoolExecutor
import threading

app = Flask(__name__)

# 配置文件上传限制
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max file size

# 创建线程池用于异步处理文件
executor = ThreadPoolExecutor(max_workers=10)

# 并发控制锁
upload_lock = threading.Lock()

# 配置变量 - 可以通过环境变量或直接修改这里来切换模式
USE_MOCK = os.getenv('USE_MOCK', 'True').lower() == 'true'
TASK3_API_URL = os.getenv('TASK3_API_URL', 'http://localhost:5003/api/generate')

# 导入API健康监控
try:
    from api_health_monitor import get_api_monitor, diagnose_connection_issues
    api_monitor = get_api_monitor(TASK3_API_URL)
    API_MONITORING_ENABLED = True
    print("API健康监控已启用")
except ImportError:
    API_MONITORING_ENABLED = False
    print("API健康监控模块不可用，将跳过监控功能")
    api_monitor = None

# 设置OpenAI API密钥
openai.api_key = os.environ.get('OPENAI_API_KEY')

# 检查API密钥是否已配置
if not USE_MOCK and not openai.api_key:
    print("警告：未配置OpenAI API密钥！请在环境变量中设置OPENAI_API_KEY")
    print("提示：您可以设置USE_MOCK=True来使用模拟模式进行测试")

# Mock数据存储
mock_data_store = {}
uploaded_files_store = {}
version_history = {}  # 版本历史记录
current_edits = {}    # 当前编辑内容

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
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.0/dist/katex.min.css">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/quill@2.0.0/dist/quill.snow.css">
    <script src="assets/icons/icon_system.js"></script>
    <meta property="og:title" content="Eduspark-X预览与修改">
    <meta property="og:description" content="多模态AI互动式教学智能体 - 智能课件编辑器">
    <meta property="og:type" content="website">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="Eduspark-X预览与修改">
    <meta name="twitter:description" content="多模态AI互动式教学智能体 - 智能课件编辑器">
    <style>
        :root {
            --primary-color: #4361ee;
            --secondary-color: #3a0ca3;
            --accent-color: #4cc9f0;
            --light-bg: #f8f9fa;
            --dark-bg: #212529;
            --success-color: #2ecc71;
            --warning-color: #f39c12;
            --danger-color: #e74c3c;
            --sidebar-width: 320px;
            --header-height: 70px;
            --transition-speed: 0.3s;
        }
        
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            font-family: 'Inter', 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }
        
        body {
            background: linear-gradient(135deg, #f5f7fa 0%, #e4edf5 50%, #d1e0f0 100%);
            color: #333;
            height: 100vh;
            margin: 0;
            padding: 0;
            overflow: hidden;  /* 禁止所有滚动 */
            background-attachment: fixed;
            box-sizing: border-box;
        }
        
        .container {
            display: flex;
            flex-direction: column;
            height: 100vh;
            width: 100vw;
            max-width: 100vw;
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        /* Header */
        header {
            background: linear-gradient(135deg, var(--primary-color), var(--secondary-color));
            color: white;
            padding: 0 30px;
            height: var(--header-height);
            display: flex;
            align-items: center;
            justify-content: space-between;
            box-shadow: 0 4px 20px rgba(0,0,0,0.1);
            z-index: 1000;
            backdrop-filter: blur(10px);
            position: sticky;
            top: 0;
        }
        
        .logo {
            display: flex;
            align-items: center;
            gap: 15px;
        }
        
        .logo i {
            font-size: 2.2rem;
            animation: logoPulse 2s infinite;
        }
        
        @keyframes logoPulse {
            0% { transform: scale(1); }
            50% { transform: scale(1.1); }
            100% { transform: scale(1); }
        }
        
        .logo h1 {
            font-size: 1.6rem;
            font-weight: 700;
            letter-spacing: 0.5px;
            transition: all 0.2s ease;
        }
        
        .logo h1:hover {
            transform: translateY(-2px);
            color: #4cc9f0;
        }
        
        .header-actions {
            display: flex;
            gap: 15px;
        }
        
        .btn {
            padding: 10px 20px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-weight: 500;
            transition: all var(--transition-speed) cubic-bezier(0.25, 0.8, 0.25, 1);
            display: inline-flex;
            align-items: center;
            gap: 8px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
        }
        
        .btn-primary {
            background: var(--accent-color);
            color: white;
        }
        
        .btn-outline {
            background: rgba(255, 255, 255, 0.2);
            border: 1px solid rgba(255, 255, 255, 0.3);
            color: white;
            backdrop-filter: blur(5px);
        }
        
        .btn:hover {
            transform: translateY(-3px);
            box-shadow: 0 6px 15px rgba(0,0,0,0.2);
        }
        
        .btn:active {
            transform: translateY(-1px);
        }
        
        /* Main Layout */
        .main-content {
            display: flex;
            flex: 1;
            width: 100%;
            height: calc(100vh - var(--header-height));
            overflow: hidden;  /* 确保不出现滚动 */
            background: var(--light-bg);
            box-sizing: border-box;
        }
        
        /* Sidebar */
        .sidebar {
            width: var(--sidebar-width);
            background: white;
            border-right: 1px solid #eef2f7;
            display: flex;
            flex-direction: column;
            overflow: hidden;  /* 确保不出现滚动 */
            transition: all var(--transition-speed) ease;
            box-shadow: 5px 0 15px rgba(0,0,0,0.05);
        }
        
        .sidebar-header {
            padding: 25px 20px;
            border-bottom: 1px solid #eef2f7;
            background: linear-gradient(to right, #f8fafc, #ffffff);
        }
        
        .sidebar-header h3 {
            font-weight: 600;
            color: var(--secondary-color);
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .sidebar-tabs {
            display: flex;
            border-bottom: 1px solid #eef2f7;
            background: #f8fafc;
        }
        
        .tab-btn {
            flex: 1;
            padding: 15px;
            text-align: center;
            background: none;
            border: none;
            cursor: pointer;
            font-weight: 500;
            color: #64748b;
            border-bottom: 3px solid transparent;
            transition: all var(--transition-speed) ease;
            position: relative;
        }
        
        .tab-btn:hover {
            color: var(--primary-color);
            background: rgba(67, 97, 238, 0.05);
        }
        
        .tab-btn.active {
            color: var(--primary-color);
            border-bottom: 3px solid var(--primary-color);
            background: rgba(67, 97, 238, 0.08);
        }
        
        .tab-content {
            display: none;
            padding: 20px;
            overflow-y: hidden;  /* 禁止滚动 */
            flex: 1;
            animation: fadeIn 0.4s ease;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        .tab-content.active {
            display: block;
        }
        
        /* Upload Section */
        .upload-area {
            border: 2px dashed #cbd5e1;
            border-radius: 12px;
            padding: 30px 20px;
            text-align: center;
            margin-bottom: 25px;
            cursor: pointer;
            transition: all var(--transition-speed) ease;
            background: #f8fafc;
            position: relative;
            overflow: hidden;
        }
        
        .upload-area::before {
            content: '';
            position: absolute;
            top: 0;
            left: -100%;
            width: 100%;
            height: 100%;
            background: linear-gradient(90deg, transparent, rgba(67, 97, 238, 0.1), transparent);
            transition: 0.5s;
        }
        
        .upload-area:hover::before {
            left: 100%;
        }
        
        .upload-area:hover {
            border-color: var(--primary-color);
            background: #edf2ff;
            transform: translateY(-2px);
        }
        
        .upload-area i {
            font-size: 3.5rem;
            color: #a0aec0;
            margin-bottom: 15px;
            transition: all var(--transition-speed) ease;
        }
        
        .upload-area:hover i {
            color: var(--primary-color);
            transform: scale(1.1);
        }
        
        .upload-area h4 {
            color: #4a5568;
            margin-bottom: 8px;
        }
        
        .upload-area p {
            color: #718096;
            margin-bottom: 5px;
            font-size: 0.9rem;
        }
        
        .upload-area small {
            color: #a0aec0;
            font-size: 0.8rem;
        }
        
        .upload-area.drag-over {
            border-color: var(--primary-color);
            background: #e6f0ff;
            transform: scale(1.02);
        }
        
        /* Slides List */
        .slides-container {
            max-height: 350px;
            overflow-y: hidden;  /* 禁止滚动 */
            margin-bottom: 20px;
            padding-right: 5px;
        }
        
        .slides-container::-webkit-scrollbar {
            width: 6px;
        }
        
        .slides-container::-webkit-scrollbar-track {
            background: #f1f1f1;
            border-radius: 10px;
        }
        
        .slides-container::-webkit-scrollbar-thumb {
            background: #c5c5c5;
            border-radius: 10px;
        }
        
        .slides-container::-webkit-scrollbar-thumb:hover {
            background: #a8a8a8;
        }
        
        .slide-item {
            padding: 15px;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            margin-bottom: 12px;
            cursor: pointer;
            transition: all var(--transition-speed) cubic-bezier(0.25, 0.8, 0.25, 1);
            display: flex;
            align-items: center;
            gap: 12px;
            background: #ffffff;
            box-shadow: 0 2px 5px rgba(0,0,0,0.03);
        }
        
        .slide-item:hover {
            border-color: var(--primary-color);
            background: #f8fafc;
            transform: translateX(5px);
            box-shadow: 0 4px 10px rgba(67, 97, 238, 0.1);
        }
        
        .slide-item.active {
            border-color: var(--primary-color);
            background: #edf2ff;
            transform: translateX(5px);
            box-shadow: 0 4px 15px rgba(67, 97, 238, 0.15);
        }
        
        .slide-item i {
            color: var(--primary-color);
            font-size: 1.1rem;
        }
        
        .slide-item div {
            flex: 1;
        }
        
        .slide-item div div:first-child {
            font-weight: 500;
            color: #2d3748;
            margin-bottom: 3px;
        }
        
        .slide-item small {
            color: #718096;
            font-size: 0.8rem;
        }
        
        /* Editor Area */
        .editor-area {
            flex: 1;
            display: flex;
            flex-direction: column;
            overflow: hidden;
            background: #f0f4f8;
            margin: 15px;
            border-radius: 12px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.08);
            transition: all var(--transition-speed) ease;
        }
        
        .editor-toolbar {
            padding: 18px 20px;
            border-bottom: 1px solid #e2e8f0;
            background: white;
            display: flex;
            gap: 12px;
            flex-wrap: wrap;
            box-shadow: 0 2px 5px rgba(0,0,0,0.05);
        }
        
        .toolbar-group {
            display: flex;
            gap: 6px;
            border-right: 1px solid #e2e8f0;
            padding-right: 18px;
            margin-right: 18px;
        }
        
        .toolbar-group:last-child {
            border-right: none;
        }
        
        .tool-btn {
            width: 40px;
            height: 40px;
            border: 1px solid #e2e8f0;
            background: white;
            border-radius: 8px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s ease;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        
        .tool-btn:hover {
            border-color: var(--primary-color);
            color: var(--primary-color);
            background: #f8fafc;
            transform: translateY(-2px);
        }
        
        .tool-btn.active {
            background: var(--primary-color);
            color: white;
            border-color: var(--primary-color);
            box-shadow: 0 4px 8px rgba(67, 97, 238, 0.3);
        }
        
        .editor-canvas {
            flex: 1;
            overflow: hidden;  /* 禁止滚动 */
            padding: 30px;
            background: linear-gradient(135deg, #f0f4f8 0%, #e2e8f0 100%);
            display: flex;
            justify-content: center;
            align-items: flex-start;
        }
        
        .slide-preview {
            background: white;
            border-radius: 16px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.12);
            width: 100%;
            height: 100%;
            max-width: 100%;
            max-height: 100%;
            aspect-ratio: 4 / 3;  /* 明确指定宽高比 */
            padding: clamp(15px, 2vmin, 30px);  /* 减少内边距以节省空间 */
            position: relative;
            cursor: pointer;
            transition: all var(--transition-speed) ease;
            border: 1px solid #e2e8f0;
            overflow: hidden;  /* 禁止滚动，确保内容适应 */
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            object-fit: contain;  /* 确保内容适应容器 */
        }
        
        /* 16:9 宽高比选项 */
        .slide-preview.widescreen {
            aspect-ratio: 16 / 9;
        }
        
        /* 确保内容适应容器 */
        .slide-content,
        .slide-title {
            max-width: 100%;
            word-wrap: break-word;
            overflow-wrap: break-word;
        }
        
        /* 动态缩放容器 */
        .scaled-content {
            width: 100%;
            height: 100%;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
        }
        
        .slide-preview:hover {
            box-shadow: 0 15px 40px rgba(0,0,0,0.15);
            transform: translateY(-5px);
        }
        
        .slide-preview.edit-mode {
            outline: 3px solid var(--primary-color);
            outline-offset: 3px;
            box-shadow: 0 15px 40px rgba(67, 97, 238, 0.2);
        }
        
        .slide-title {
            font-size: 2.2rem;
            color: #1a202c;
            margin-bottom: 25px;
            padding-bottom: 15px;
            border-bottom: 3px solid #edf2f7;
            font-weight: 700;
            line-height: 1.3;
        }
        
        .slide-content {
            font-size: 1.15rem;
            line-height: 1.9;
            color: #2d3748;
            font-weight: 450;
        }

        /* Document Viewer Styles */
        .document-viewer {
            width: 100%;
            height: 100%;
            padding: 30px;
            overflow-y: auto;
            background: white;
            border-radius: 16px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.12);
            display: flex;
            flex-direction: column;
        }

        .document-title {
            color: #1a202c;
            border-bottom: 2px solid #edf2f7;
            padding-bottom: 15px;
            margin-bottom: 20px;
            font-size: 1.8rem;
        }

        .document-info {
            background: #f8fafc;
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 20px;
            border-left: 4px solid var(--primary-color);
        }

        .document-info p {
            margin: 5px 0;
            color: #4a5568;
        }

        .document-content {
            flex: 1;
            overflow-y: auto;
            line-height: 1.8;
            color: #2d3748;
        }

        .document-content p {
            margin: 10px 0;
        }

        .document-content hr {
            border: 0;
            border-top: 1px dashed #cbd5e0;
            margin: 20px 0;
        }

        .math-formula {
            display: inline-block;
            padding: 5px 10px;
            background-color: #f8fafc;
            border-radius: 4px;
            border: 1px solid #e2e8f0;
            margin: 5px 0;
        }

        .math-equation {
            display: block;
            text-align: center;
            padding: 15px;
            margin: 10px 0;
            background-color: #f7fafc;
            border-radius: 8px;
            border: 1px solid #e6fffa;
        }

        /* Modification Popup */
        .modification-popup {
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.7);
            display: none;
            align-items: center;
            justify-content: center;
            z-index: 2000;
            backdrop-filter: blur(5px);
            animation: modalAppear 0.3s ease;
        }
        
        @keyframes modalAppear {
            from { opacity: 0; }
            to { opacity: 1; }
        }
        
        .popup-content {
            background: white;
            border-radius: 16px;
            width: 90%;
            max-width: 650px;
            max-height: 85vh;
            overflow-y: hidden;  /* 禁止滚动 */
            box-shadow: 0 20px 50px rgba(0,0,0,0.2);
            transform: scale(0.9);
            animation: modalScale 0.3s ease forwards;
        }
        
        @keyframes modalScale {
            to { transform: scale(1); }
        }
        
        .popup-header {
            padding: 25px;
            border-bottom: 1px solid #e2e8f0;
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: linear-gradient(to right, #f8fafc, #ffffff);
            border-radius: 16px 16px 0 0;
        }
        
        .popup-header h3 {
            color: var(--secondary-color);
            font-weight: 600;
        }
        
        .popup-body {
            padding: 25px;
        }
        
        .popup-footer {
            padding: 20px 25px;
            border-top: 1px solid #e2e8f0;
            display: flex;
            justify-content: flex-end;
            gap: 12px;
            background: #f8fafc;
            border-radius: 0 0 16px 16px;
        }
        
        .input-group {
            margin-bottom: 20px;
        }
        
        .input-group label {
            display: block;
            margin-bottom: 8px;
            font-weight: 500;
            color: #2d3748;
            font-size: 1rem;
        }
        
        textarea, input[type="text"] {
            width: 100%;
            padding: 14px;
            border: 2px solid #e2e8f0;
            border-radius: 10px;
            font-family: inherit;
            font-size: 1rem;
            transition: all 0.2s ease;
        }
        
        textarea:focus, input[type="text"]:focus {
            outline: none;
            border-color: var(--primary-color);
            box-shadow: 0 0 0 3px rgba(67, 97, 238, 0.1);
        }
        
        textarea {
            min-height: 120px;
            resize: vertical;
        }
        
        /* Voice/Sketch Input */
        .voice-input {
            display: flex;
            align-items: center;
            gap: 15px;
            margin-top: 15px;
            padding: 15px;
            background: #f8fafc;
            border-radius: 10px;
        }
        
        .voice-btn {
            width: 50px;
            height: 50px;
            border-radius: 50%;
            background: linear-gradient(135deg, #ff6b6b, #ff8e8e);
            color: white;
            border: none;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.3s ease;
            box-shadow: 0 4px 10px rgba(255, 107, 107, 0.3);
        }
        
        .voice-btn:hover {
            transform: scale(1.1);
            box-shadow: 0 6px 15px rgba(255, 107, 107, 0.4);
        }
        
        .voice-btn.recording {
            animation: pulse 1.5s infinite;
            background: linear-gradient(135deg, #ff4757, #ff6b7a);
        }
        
        @keyframes pulse {
            0% { box-shadow: 0 0 0 0 rgba(255, 107, 107, 0.7); }
            70% { box-shadow: 0 0 0 15px rgba(255, 107, 107, 0); }
            100% { box-shadow: 0 0 0 0 rgba(255, 107, 107, 0); }
        }
        
        .sketch-pad {
            border: 2px solid #e2e8f0;
            border-radius: 10px;
            margin-top: 15px;
            overflow: hidden;
            box-shadow: 0 4px 10px rgba(0,0,0,0.05);
        }
        
        .sketch-canvas {
            width: 100%;
            height: 220px;
            background: #ffffff;
        }
        
        .sketch-tools {
            padding: 15px;
            background: #f8fafc;
            display: flex;
            gap: 12px;
            align-items: center;
        }
        
        /* Status Indicator */
        .status-indicator {
            position: fixed;
            bottom: 30px;
            right: 30px;
            padding: 18px 25px;
            border-radius: 12px;
            color: white;
            font-weight: 500;
            box-shadow: 0 8px 25px rgba(0,0,0,0.15);
            z-index: 1000;
            display: none;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255,255,255,0.2);
            animation: toastAppear 0.3s ease;
        }
        
        @keyframes toastAppear {
            from { transform: translateY(20px); opacity: 0; }
            to { transform: translateY(0); opacity: 1; }
        }
        
        .status-success {
            background: linear-gradient(135deg, var(--success-color), #27ae60);
        }
        
        .status-warning {
            background: linear-gradient(135deg, var(--warning-color), #f1c40f);
            color: #2c3e50;
        }
        
        .status-error {
            background: linear-gradient(135deg, var(--danger-color), #c0392b);
        }
        
        .status-loading {
            background: linear-gradient(135deg, var(--primary-color), var(--secondary-color));
        }
        
        /* Slide Controls */
        .slide-controls {
            padding: 15px;
            border-top: 1px solid #eef2f7;
            background: #f8fafc;
        }
        
        /* Responsive */
        @media (max-width: 1200px) {
            .sidebar {
                width: 280px;
            }
            
            .slide-preview {
                width: 100%;
                height: 100%;
                max-width: 100%;
                max-height: 100%;
                padding: clamp(10px, 1.5vmin, 20px);  /* 减小内边距 */
            }
        }
        
        @media (max-width: 992px) {
            .sidebar {
                width: 250px;
            }
            
            .slide-preview {
                width: 100%;
                height: 100%;
                max-width: 100%;
                max-height: 100%;
                padding: clamp(8px, 1.2vmin, 18px);  /* 减小内边距 */
            }
        }
        
        @media (max-width: 768px) {
            .main-content {
                flex-direction: column;
            }
            
            .sidebar {
                width: 100%;
                height: 45vh;
                position: relative;
            }
            
            .slide-preview {
                width: calc(min(85vmin, 85vw));
                max-width: 90vw;
                max-height: 70vh;
                padding: clamp(10px, 2vmin, 25px);
            }
            
            header {
                padding: 0 20px;
            }
            
            .logo h1 {
                font-size: 1.3rem;
            }
            
            .btn {
                padding: 8px 16px;
                font-size: 0.9rem;
            }
        }
        
        @media (max-width: 480px) {
            .slide-preview {
                width: 100%;
                height: 100%;
                max-width: 100%;
                max-height: 100%;
                padding: clamp(4px, 0.8vmin, 12px);  /* 减小内边距 */
                margin: 0;
            }
            
            .editor-canvas {
                padding: 15px;
            }
            
            .popup-content {
                width: 95%;
                margin: 0 2.5%;
            }
            
            .toolbar-group {
                border-right: none;
                padding-right: 0;
                margin-right: 10px;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div class="logo">
                <i class="fas fa-chalkboard-teacher"></i>
                <h1>智能课件编辑器</h1>
            </div>
            <div class="header-actions">
                <button class="btn btn-outline" onclick="saveCurrentChanges()">
                    <i class="fas fa-save"></i> 保存
                </button>
                <button class="btn btn-primary" onclick="exportCurrentSlide()">
                    <i class="fas fa-file-export"></i> 导出
                </button>
            </div>
        </header>
        
        <div class="main-content">
            <div class="sidebar">
                <div class="sidebar-header">
                    <h3><i class="fas fa-sliders-h"></i> 编辑面板</h3>
                </div>
                
                <div class="sidebar-tabs">
                    <button class="tab-btn active" data-tab="upload">上传</button>
                    <button class="tab-btn" data-tab="slides">幻灯片</button>
                    <button class="tab-btn" data-tab="history">历史</button>
                </div>
                
                <div id="upload-tab" class="tab-content active">
                    <div class="upload-area" onclick="document.getElementById('fileInput').click()">
                        <i class="fas fa-cloud-upload-alt"></i>
                        <h4>点击上传文件</h4>
                        <p>支持PPT, PPTX, PDF, DOCX格式</p>
                        <small>或将文件拖拽至此区域</small>
                    </div>
                    <input type="file" id="fileInput" multiple accept=".ppt,.pptx,.pdf,.docx,.doc" style="display: none;" onchange="handleFileUpload(event)">
                    
                    <div class="recent-files">
                        <h4>最近上传</h4>
                        <div id="recentFilesList">
                            <!-- Recent files will be populated here -->
                        </div>
                    </div>
                </div>
                
                <div id="slides-tab" class="tab-content">
                    <div class="slides-container">
                        <h4>幻灯片列表</h4>
                        <div id="slidesListContainer">
                            <!-- Slides will be populated here -->
                        </div>
                    </div>
                    
                    <div class="slide-controls">
                        <button class="btn btn-outline" style="width: 100%; margin-top: 10px;" onclick="addNewSlide()">
                            <i class="fas fa-plus"></i> 添加幻灯片
                        </button>
                    </div>
                </div>
                
                <div id="history-tab" class="tab-content">
                    <h4>修改历史</h4>
                    <div id="historyList">
                        <!-- History will be populated here -->
                    </div>
                </div>
            </div>
            
            <div class="editor-area">
                <div class="editor-toolbar">
                    <div class="toolbar-group">
                        <button class="tool-btn active" title="选择工具" onclick="onToolButtonClick('select')"><i class="fas fa-mouse-pointer"></i></button>
                        <button class="tool-btn" title="文本工具" onclick="onToolButtonClick('text')"><i class="fas fa-font"></i></button>
                        <button class="tool-btn" title="图片工具" onclick="onToolButtonClick('image')"><i class="fas fa-image"></i></button>
                    </div>
                    <div class="toolbar-group">
                        <button class="tool-btn" title="撤销" onclick="onToolButtonClick('undo')"><i class="fas fa-undo"></i></button>
                        <button class="tool-btn" title="重做" onclick="onToolButtonClick('redo')"><i class="fas fa-redo"></i></button>
                    </div>
                    <div class="toolbar-group">
                        <button class="tool-btn" title="放大" onclick="onToolButtonClick('zoom-in')"><i class="fas fa-search-plus"></i></button>
                        <button class="tool-btn" title="缩小" onclick="onToolButtonClick('zoom-out')"><i class="fas fa-search-minus"></i></button>
                    </div>
                </div>
                
                <div class="editor-canvas">
                    <div class="slide-preview" id="currentSlide">
                        <h2 class="slide-title" id="slideTitle" contenteditable="true">欢迎使用智能课件编辑器</h2>
                        <div class="slide-content" id="slideContent" contenteditable="true">
                            <p>这是一个强大的课件编辑工具，支持可视化编辑和AI辅助修改。</p>
                            <p>点击页面任意位置即可快速定位并修改内容。</p>
                            <p>您可以通过侧边栏上传现有文件，或创建新的幻灯片。</p>
                        </div>
                        <!-- Quill编辑器将在这里动态显示 -->
                        <div id="quill-editor" style="display:none; height: 300px; margin-top: 20px;"></div>
                    </div>
                    
                    <!-- 幻灯片导航控件 -->
                    <div class="slide-navigation" style="position: absolute; bottom: 30px; left: 50%; transform: translateX(-50%); display: flex; gap: 10px; z-index: 100;">
                        <button class="btn btn-outline" id="prevSlideBtn" title="上一张幻灯片" onclick="navigateSlide(-1)" style="border-radius: 50%; width: 40px; height: 40px; display: flex; align-items: center; justify-content: center;">
                            <i class="fas fa-chevron-left"></i>
                        </button>
                        <span id="slideCounter" style="padding: 8px 15px; background: white; border-radius: 20px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); display: flex; align-items: center;">
                            <span id="currentSlideNum">1</span> / <span id="totalSlides">1</span>
                        </span>
                        <button class="btn btn-outline" id="nextSlideBtn" title="下一张幻灯片" onclick="navigateSlide(1)" style="border-radius: 50%; width: 40px; height: 40px; display: flex; align-items: center; justify-content: center;">
                            <i class="fas fa-chevron-right"></i>
                        </button>
                        <button class="btn btn-outline" id="aspectRatioBtn" title="切换幻灯片宽高比" onclick="toggleAspectRatio()" style="border-radius: 20px; padding: 8px 12px; display: flex; align-items: center; gap: 5px;">
                            <i class="fas fa-expand-alt"></i> 切换至16:9
                        </button>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <!-- Modification Popup -->
    <div class="modification-popup" id="modificationPopup">
        <div class="popup-content">
            <div class="popup-header">
                <h3>修改内容</h3>
                <button class="btn" onclick="closeModificationPopup()">&times;</button>
            </div>
            <div class="popup-body">
                <div class="input-group">
                    <label for="modificationText">修改意见</label>
                    <textarea id="modificationText" placeholder="请输入您的修改意见..."></textarea>
                </div>
                
                <div class="input-group">
                    <label>输入方式</label>
                    <div style="display: flex; gap: 10px; margin-top: 5px;">
                        <button class="btn btn-outline" onclick="switchInputMethod('text')" style="flex: 1;">文字</button>
                        <button class="btn btn-outline" onclick="switchInputMethod('voice')" style="flex: 1;">语音</button>
                        <button class="btn btn-outline" onclick="switchInputMethod('sketch')" style="flex: 1;">手写</button>
                    </div>
                </div>
                
                <div id="voiceInputSection" class="voice-input" style="display: none;">
                    <button class="voice-btn" id="voiceRecordBtn" onclick="toggleVoiceRecording()">
                        <i class="fas fa-microphone"></i>
                    </button>
                    <span id="voiceStatus">点击录制语音</span>
                </div>
                
                <div id="sketchInputSection" class="sketch-pad" style="display: none;">
                    <canvas id="sketchCanvas" class="sketch-canvas"></canvas>
                    <div class="sketch-tools">
                        <input type="color" id="sketchColor" value="#000000">
                        <input type="range" id="sketchSize" min="1" max="10" value="3">
                        <button class="btn btn-outline" onclick="clearSketch()">清空</button>
                    </div>
                </div>
            </div>
            <div class="popup-footer">
                <button class="btn btn-outline" onclick="closeModificationPopup()">取消</button>
                <button class="btn btn-primary" onclick="submitModification()">提交修改</button>
            </div>
        </div>
    </div>
    
    <!-- Status Indicator -->
    <div class="status-indicator" id="statusIndicator"></div>
    
    <script src="https://cdn.jsdelivr.net/npm/katex@0.16.0/dist/katex.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/quill@2.0.0/dist/quill.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/camanjs@4.1.1/dist/caman.full.min.js"></script>
    <script>
        // 全局变量
        let currentContent = null;
        let currentInstruction = null;
        let currentFileIds = {};
        let selectedElement = null;
        let isRecording = false;
        let sketchContext = null;
        let isSketching = false;
        let inputMethod = 'text'; // 'text', 'voice', 'sketch'
        let quillEditor = null; // Quill编辑器实例
        let undoStack = []; // 撤销栈
        let redoStack = []; // 重做栈
        const MAX_STACK_SIZE = 50; // 最大栈大小
        
        // 初始化Quill编辑器
        function initQuillEditor() {
            if (quillEditor) return; // 避免重复初始化
            
            quillEditor = new Quill('#quill-editor', {
                theme: 'snow',
                modules: {
                    toolbar: [
                        [{'header': [1, 2, 3, 4, 5, 6, false]}],
                        ['bold', 'italic', 'underline', 'strike'],
                        [{'list': 'ordered'}, {'list': 'bullet'}],
                        [{'align': []}],
                        ['link', 'image', 'formula'],
                        ['clean']
                    ]
                },
                placeholder: '在这里编辑内容...'
            });
            
            // 监听内容变化
            quillEditor.on('text-change', function(delta, oldDelta, source) {
                if (source === 'user') {
                    // 用户手动编辑，更新到当前选中元素
                    updateSelectedElementContent();
                }
            });
        }
        
        // 更新选中元素的内容
        function updateSelectedElementContent() {
            if (!selectedElement || !quillEditor) return;
            
            const htmlContent = quillEditor.root.innerHTML;
            selectedElement.innerHTML = htmlContent;
            
            // 渲染数学公式
            renderMathInElement(selectedElement);
            
            // 自动保存到后端
            autoSaveContent();
        }
        
        // 自动保存内容到后端
        function autoSaveContent() {
            if (!currentContent || !currentContent.slides) return;
            
            // 获取当前幻灯片索引
            const currentIndex = getCurrentSlideIndex();
            if (currentIndex >= 0 && currentIndex < currentContent.slides.length) {
                const title = document.getElementById('slideTitle').textContent;
                const content = document.getElementById('slideContent').innerHTML;
                
                // 保存到撤销栈
                saveStateToUndoStack();
                
                // 发送到后端保存
                const saveData = {
                    slide_index: currentIndex,
                    title: title,
                    content: content
                };
                
                fetch('/api/save-ppt-content', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(saveData)
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        console.log('内容已自动保存');
                    } else {
                        console.error('自动保存失败:', data.error);
                    }
                })
                .catch(error => {
                    console.error('自动保存错误:', error);
                });
            }
        }
        
        // 渲染数学公式
        function renderMathInElement(element) {
            // 查找并渲染LaTeX数学表达式
            const mathElements = element.querySelectorAll('.ql-formula');
            mathElements.forEach(mathEl => {
                const latex = mathEl.getAttribute('data-value');
                if (latex) {
                    try {
                        katex.render(latex, mathEl, {
                            throwOnError: false,
                            displayMode: false
                        });
                    } catch (e) {
                        console.warn('LaTeX rendering error:', e);
                    }
                }
            });
        }
        
        // 切换编辑模式
        function toggleEditMode(element) {
            selectedElement = element;
            
            // 显示Quill编辑器
            const editorContainer = document.getElementById('quill-editor');
            editorContainer.style.display = 'block';
            
            // 初始化编辑器并设置内容
            initQuillEditor();
            quillEditor.root.innerHTML = element.innerHTML;
            
            // 添加保存按钮
            if (!document.getElementById('save-edit-btn')) {
                const saveBtn = document.createElement('button');
                saveBtn.id = 'save-edit-btn';
                saveBtn.className = 'btn btn-primary';
                saveBtn.innerHTML = '<i class="fas fa-save"></i> 保存修改';
                saveBtn.style.marginTop = '10px';
                saveBtn.onclick = saveCurrentEdit;
                editorContainer.appendChild(saveBtn);
            }
        }
        
        // 保存当前编辑
        function saveCurrentEdit() {
            if (!selectedElement || !quillEditor) return;
            
            const htmlContent = quillEditor.root.innerHTML;
            selectedElement.innerHTML = htmlContent;
            
            // 隐藏编辑器
            document.getElementById('quill-editor').style.display = 'none';
            
            // 更新当前内容对象
            updateCurrentContent();
            
            showStatus('success', '修改已保存');
        }
        
        // 更新当前内容对象
        function updateCurrentContent() {
            if (!currentContent || !currentContent.slides) return;
            
            // 获取当前幻灯片索引
            const currentIndex = getCurrentSlideIndex();
            if (currentIndex >= 0 && currentIndex < currentContent.slides.length) {
                // 更新当前幻灯片的标题和内容
                currentContent.slides[currentIndex].title = document.getElementById('slideTitle').textContent;
                currentContent.slides[currentIndex].content = document.getElementById('slideContent').innerHTML;
            }
        }
        
        // 保存当前状态到撤销栈
        function saveStateToUndoStack() {
            // 保存当前幻灯片的状态
            const currentState = {
                title: document.getElementById('slideTitle').innerHTML,
                content: document.getElementById('slideContent').innerHTML,
                timestamp: new Date().toISOString()
            };
            
            // 添加到撤销栈
            undoStack.push(currentState);
            
            // 限制栈大小
            if (undoStack.length > MAX_STACK_SIZE) {
                undoStack.shift(); // 移除最早的记录
            }
            
            // 清空重做栈，因为新的操作使重做历史无效
            redoStack = [];
        }
        
        // 撤销操作
        function undoAction() {
            if (undoStack.length === 0) {
                showStatus('warning', '没有可撤销的操作');
                return;
            }
            
            // 将当前状态保存到重做栈
            const currentState = {
                title: document.getElementById('slideTitle').innerHTML,
                content: document.getElementById('slideContent').innerHTML,
                timestamp: new Date().toISOString()
            };
            redoStack.push(currentState);
            
            // 从撤销栈恢复状态
            const prevState = undoStack.pop();
            document.getElementById('slideTitle').innerHTML = prevState.title;
            document.getElementById('slideContent').innerHTML = prevState.content;
            
            // 更新当前内容对象
            updateCurrentContent();
            
            showStatus('success', '已撤销上一步操作');
        }
        
        // 重做操作
        function redoAction() {
            if (redoStack.length === 0) {
                showStatus('warning', '没有可重做的操作');
                return;
            }
            
            // 将当前状态保存到撤销栈
            const currentState = {
                title: document.getElementById('slideTitle').innerHTML,
                content: document.getElementById('slideContent').innerHTML,
                timestamp: new Date().toISOString()
            };
            undoStack.push(currentState);
            
            // 从重做栈恢复状态
            const nextState = redoStack.pop();
            document.getElementById('slideTitle').innerHTML = nextState.title;
            document.getElementById('slideContent').innerHTML = nextState.content;
            
            // 更新当前内容对象
            updateCurrentContent();
            
            showStatus('success', '已重做上一步操作');
        }
        
        // 修复：确保撤销栈正确初始化
        function initializeUndoRedo() {
            if (!window.undoStack) {
                window.undoStack = [];
            }
            if (!window.redoStack) {
                window.redoStack = [];
            }
            if (!window.MAX_STACK_SIZE) {
                window.MAX_STACK_SIZE = 50;
            }
        }
        
        // 页面加载完成后初始化
        document.addEventListener('DOMContentLoaded', function() {
            initializeUndoRedo();
        });
        
        // 工具栏按钮点击事件
        function onToolButtonClick(toolType) {
            // 更新按钮激活状态
            updateToolbarButtonStates(toolType);
            
            switch(toolType) {
                case 'select':
                    activateSelectTool();
                    break;
                case 'text':
                    activateTextTool();
                    break;
                case 'image':
                    activateImageTool();
                    break;
                case 'undo':
                    undoAction();
                    break;
                case 'redo':
                    redoAction();
                    break;
                case 'zoom-in':
                    zoomSlide(0.1);
                    break;
                case 'zoom-out':
                    zoomSlide(-0.1);
                    break;
                default:
                    console.log('Unknown tool:', toolType);
            }
        }
        
        // 更新工具栏按钮状态
        function updateToolbarButtonStates(activeTool) {
            const buttons = document.querySelectorAll('.tool-btn');
            buttons.forEach(button => {
                // 移除所有激活状态
                button.classList.remove('active');
                
                // 检查按钮的title属性是否与激活工具匹配
                if (button.title.toLowerCase().includes(activeTool.toLowerCase())) {
                    button.classList.add('active');
                }
            });
        }
        
        // 激活选择工具
        function activateSelectTool() {
            // 选择工具模式：点击任意元素可直接编辑
            document.getElementById('currentSlide').style.cursor = 'pointer';
            
            // 添加点击事件监听器到幻灯片内容区域
            const slideContent = document.getElementById('slideContent');
            slideContent.onclick = function(event) {
                event.stopPropagation();
                // 激活指中即改功能
                enableInlineEditing(event.target);
            };
            
            // 添加悬停高亮效果
            slideContent.addEventListener('mouseover', highlightElementOnHover);
            
            showStatus('info', '选择工具已激活：点击元素可直接编辑');
        }
        
        // 激活文本工具
        function activateTextTool() {
            document.getElementById('currentSlide').style.cursor = 'text';
            
            // 移除之前的事件监听器
            const slideContent = document.getElementById('slideContent');
            slideContent.onclick = null;
            slideContent.removeEventListener('mouseover', highlightElementOnHover);
            
            // 添加文本编辑功能
            slideContent.onclick = function(event) {
                event.stopPropagation();
                if (event.target.tagName !== 'INPUT' && event.target.tagName !== 'TEXTAREA') {
                    // 对于非输入元素，启用文本编辑
                    if (event.target.tagName === 'P' || event.target.tagName === 'DIV' || event.target.tagName === 'SPAN' || 
                        event.target.tagName === 'H1' || event.target.tagName === 'H2' || event.target.tagName === 'H3' ||
                        event.target.tagName === 'H4' || event.target.tagName === 'H5' || event.target.tagName === 'H6') {
                        // 显示字体编辑面板
                        showFontPanel(event.target);
                    }
                }
            };
            
            showStatus('info', '文本工具已激活：点击文本可编辑');
        }
        
        // 显示字体编辑面板
        function showFontPanel(element) {
            // 隐藏之前的面板
            const existingPanel = document.getElementById('font-panel');
            if (existingPanel) {
                existingPanel.remove();
            }
            
            // 创建字体编辑面板
            const panel = document.createElement('div');
            panel.id = 'font-panel';
            panel.className = 'font-panel';
            panel.style.position = 'absolute';
            panel.style.left = (element.offsetLeft + element.offsetWidth + 10) + 'px';
            panel.style.top = element.offsetTop + 'px';
            panel.style.backgroundColor = 'white';
            panel.style.border = '1px solid #ccc';
            panel.style.padding = '15px';
            panel.style.boxShadow = '0 4px 12px rgba(0,0,0,0.15)';
            panel.style.zIndex = '1000';
            panel.style.borderRadius = '8px';
            panel.style.width = '300px';
            panel.style.fontFamily = 'Arial, sans-serif';
            
            // 获取当前元素的样式
            const computedStyle = window.getComputedStyle(element);
            const currentFontFamily = computedStyle.fontFamily;
            const currentFontSize = parseInt(computedStyle.fontSize);
            const currentFontWeight = computedStyle.fontWeight;
            const currentColor = computedStyle.color;
            const currentLineHeight = parseFloat(computedStyle.lineHeight) || 1.2;
            
            // Web安全字体列表
            const webSafeFonts = [
                'Arial, Helvetica, sans-serif',
                'Times New Roman, Times, serif',
                'Courier New, Courier, monospace',
                'Georgia, serif',
                'Verdana, sans-serif',
                'Comic Sans MS, cursive',
                'Trebuchet MS, Helvetica, sans-serif',
                'Arial Black, Arial, Black, sans-serif',
                'Impact, Charcoal, sans-serif',
                'Lucida Console, Monaco, monospace',
                'Palatino Linotype, Book Antiqua, Palatino, serif',
                'Tahoma, Geneva, sans-serif',
                'Geneva, Tahoma, Verdana, sans-serif',
                'MS Serif, New York, serif'
            ];
            
            panel.innerHTML = `
                <div style="margin-bottom: 12px; font-weight: bold; color: #333;">字体设置</div>
                
                <div style="margin-bottom: 10px;">
                    <label style="display: block; margin-bottom: 5px; font-size: 13px;">字体族:</label>
                    <select id="font-family-select" style="width: 100%; padding: 5px; border: 1px solid #ccc; border-radius: 4px;">
                        ${webSafeFonts.map(font => 
                            `<option value="${font}" ${currentFontFamily.includes(font.split(',')[0]) ? 'selected' : ''}>${font.split(',')[0]}</option>`
                        ).join('')}
                    </select>
                </div>
                
                <div style="display: flex; gap: 10px; margin-bottom: 10px;">
                    <div style="flex: 1;">
                        <label style="display: block; margin-bottom: 5px; font-size: 13px;">字号:</label>
                        <input type="range" id="font-size-slider" min="8" max="72" value="${currentFontSize}" style="width: 100%;">
                        <span id="font-size-value" style="display: block; text-align: center; font-size: 12px; color: #666;">${currentFontSize}px</span>
                    </div>
                    
                    <div style="flex: 1;">
                        <label style="display: block; margin-bottom: 5px; font-size: 13px;">字重:</label>
                        <select id="font-weight-select" style="width: 100%; padding: 5px; border: 1px solid #ccc; border-radius: 4px;">
                            <option value="normal" ${currentFontWeight === 'normal' || currentFontWeight === '400' ? 'selected' : ''}>普通</option>
                            <option value="bold" ${currentFontWeight === 'bold' || currentFontWeight === '700' ? 'selected' : ''}>粗体</option>
                            <option value="100" ${currentFontWeight === '100' ? 'selected' : ''}>100</option>
                            <option value="200" ${currentFontWeight === '200' ? 'selected' : ''}>200</option>
                            <option value="300" ${currentFontWeight === '300' ? 'selected' : ''}>300</option>
                            <option value="500" ${currentFontWeight === '500' ? 'selected' : ''}>500</option>
                            <option value="600" ${currentFontWeight === '600' ? 'selected' : ''}>600</option>
                            <option value="800" ${currentFontWeight === '800' ? 'selected' : ''}>800</option>
                            <option value="900" ${currentFontWeight === '900' ? 'selected' : ''}>900</option>
                        </select>
                    </div>
                </div>
                
                <div style="margin-bottom: 10px;">
                    <label style="display: block; margin-bottom: 5px; font-size: 13px;">颜色:</label>
                    <input type="color" id="font-color-picker" value="${rgbToHex(currentColor)}" style="width: 100%; height: 30px; border: 1px solid #ccc; border-radius: 4px;">
                </div>
                
                <div style="margin-bottom: 15px;">
                    <label style="display: block; margin-bottom: 5px; font-size: 13px;">行高:</label>
                    <input type="range" id="line-height-slider" min="1" max="3" step="0.1" value="${currentLineHeight.toFixed(1)}" style="width: 100%;">
                    <span id="line-height-value" style="display: block; text-align: center; font-size: 12px; color: #666;">${currentLineHeight.toFixed(1)}</span>
                </div>
                
                <div style="display: flex; gap: 8px;">
                    <button id="apply-font-btn" class="btn btn-primary" style="flex: 1; padding: 8px;">应用</button>
                    <button id="cancel-font-btn" class="btn btn-outline" style="flex: 1; padding: 8px;">取消</button>
                </div>
            `;
            
            document.body.appendChild(panel);
            
            // 绑定事件
            document.getElementById('font-size-slider').addEventListener('input', function() {
                document.getElementById('font-size-value').textContent = this.value + 'px';
                // 实时预览
                element.style.fontSize = this.value + 'px';
            });
            
            document.getElementById('line-height-slider').addEventListener('input', function() {
                document.getElementById('line-height-value').textContent = this.value;
                // 实时预览
                element.style.lineHeight = this.value;
            });
            
            document.getElementById('font-family-select').addEventListener('change', function() {
                // 实时预览
                element.style.fontFamily = this.value;
            });
            
            document.getElementById('font-weight-select').addEventListener('change', function() {
                // 实时预览
                element.style.fontWeight = this.value;
            });
            
            document.getElementById('font-color-picker').addEventListener('input', function() {
                // 实时预览
                element.style.color = this.value;
            });
            
            document.getElementById('apply-font-btn').addEventListener('click', function() {
                // 应用字体设置
                const fontFamily = document.getElementById('font-family-select').value;
                const fontSize = document.getElementById('font-size-slider').value + 'px';
                const fontWeight = document.getElementById('font-weight-select').value;
                const color = document.getElementById('font-color-picker').value;
                const lineHeight = document.getElementById('line-height-slider').value;
                
                element.style.fontFamily = fontFamily;
                element.style.fontSize = fontSize;
                element.style.fontWeight = fontWeight;
                element.style.color = color;
                element.style.lineHeight = lineHeight;
                
                // 保存到本地存储
                saveFontSettingsToLocalStorage(element, {
                    fontFamily: fontFamily,
                    fontSize: fontSize,
                    fontWeight: fontWeight,
                    color: color,
                    lineHeight: lineHeight
                });
                
                // 保存到后端
                autoSaveContent();
                
                panel.remove();
                showStatus('success', '字体设置已应用');
            });
            
            document.getElementById('cancel-font-btn').addEventListener('click', function() {
                // 恢复原始样式
                element.style.fontFamily = currentFontFamily;
                element.style.fontSize = currentFontSize + 'px';
                element.style.fontWeight = currentFontWeight;
                element.style.color = currentColor;
                element.style.lineHeight = currentLineHeight;
                
                panel.remove();
            });
            
            // 点击其他地方关闭面板
            const closePanel = function(e) {
                if (!panel.contains(e.target) && e.target !== element) {
                    // 恢复原始样式
                    element.style.fontFamily = currentFontFamily;
                    element.style.fontSize = currentFontSize + 'px';
                    element.style.fontWeight = currentFontWeight;
                    element.style.color = currentColor;
                    element.style.lineHeight = currentLineHeight;
                    
                    panel.remove();
                    document.removeEventListener('click', closePanel);
                }
            };
            
            setTimeout(() => {
                document.addEventListener('click', closePanel);
            }, 100);
        }
        
        // RGB转HEX颜色
        function rgbToHex(rgb) {
            if (rgb.startsWith('#')) return rgb; // 已经是十六进制
            
            // 提取RGB值
            const match = rgb.match(/^rgb\\((\\d+),\\s*(\\d+),\\s*(\\d+)\\)$/);
            if (!match) return '#000000'; // 默认黑色
            
            const r = parseInt(match[1]).toString(16).padStart(2, '0');
            const g = parseInt(match[2]).toString(16).padStart(2, '0');
            const b = parseInt(match[3]).toString(16).padStart(2, '0');
            
            return '#' + r + g + b;
        }
        
        // 保存字体设置到本地存储
        function saveFontSettingsToLocalStorage(element, settings) {
            const elementId = element.id || element.tagName + '_' + Math.random().toString(36).substr(2, 9);
            const savedSettings = JSON.parse(localStorage.getItem('fontSettings') || '{}');
            savedSettings[elementId] = {
                ...settings,
                selector: getElementSelector(element)
            };
            localStorage.setItem('fontSettings', JSON.stringify(savedSettings));
        }
        
        // 获取元素的选择器
        function getElementSelector(element) {
            if (element.id) {
                return '#' + element.id;
            } else if (element.className) {
                return element.tagName.toLowerCase() + '.' + element.className.split(' ')[0];
            } else {
                return element.tagName.toLowerCase();
            }
        }
        
        // 激活图片工具
        function activateImageTool() {
            document.getElementById('currentSlide').style.cursor = 'copy';
            
            // 移除之前的事件监听器
            const slideContent = document.getElementById('slideContent');
            slideContent.onclick = null;
            slideContent.removeEventListener('mouseover', highlightElementOnHover);
            
            // 显示图片上传面板
            showImageUploadPanel();
            
            showStatus('info', '图片工具已激活：请选择上传方式');
        }
        
        // 显示图片上传面板
        function showImageUploadPanel() {
            // 隐藏之前的面板
            const existingPanel = document.getElementById('image-upload-panel');
            if (existingPanel) {
                existingPanel.remove();
            }
            
            // 创建图片上传面板
            const panel = document.createElement('div');
            panel.id = 'image-upload-panel';
            panel.className = 'image-upload-panel';
            panel.style.position = 'fixed';
            panel.style.left = '50%';
            panel.style.top = '50%';
            panel.style.transform = 'translate(-50%, -50%)';
            panel.style.backgroundColor = 'white';
            panel.style.border = '1px solid #ccc';
            panel.style.padding = '20px';
            panel.style.boxShadow = '0 8px 24px rgba(0,0,0,0.2)';
            panel.style.zIndex = '10000';
            panel.style.borderRadius = '8px';
            panel.style.width = '400px';
            panel.style.fontFamily = 'Arial, sans-serif';
            
            panel.innerHTML = `
                <div style="margin-bottom: 15px; font-weight: bold; color: #333; text-align: center;">图片上传</div>
                
                <div style="margin-bottom: 15px; text-align: center; padding: 15px; border: 2px dashed #ccc; border-radius: 8px; position: relative;" id="drop-zone">
                    <div style="margin-bottom: 10px;">
                        <i class="fas fa-cloud-upload-alt" style="font-size: 48px; color: #4cc9f0;"></i>
                    </div>
                    <div>拖拽图片到此处</div>
                    <div style="font-size: 12px; color: #666; margin-top: 5px;">支持 JPG, PNG, GIF, WEBP 格式，单张不超过5MB</div>
                    <input type="file" id="file-input" accept="image/jpg,image/jpeg,image/png,image/gif,image/webp" style="position: absolute; left: 0; top: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer;">
                </div>
                
                <div style="display: flex; gap: 10px; margin-bottom: 15px;">
                    <button id="browse-btn" class="btn btn-primary" style="flex: 1;"><i class="fas fa-folder-open"></i> 浏览文件</button>
                    <button id="paste-btn" class="btn btn-outline" style="flex: 1;"><i class="fas fa-clipboard"></i> 粘贴上传</button>
                </div>
                
                <div style="display: flex; gap: 8px;">
                    <button id="upload-cancel-btn" class="btn btn-outline" style="flex: 1;"><i class="fas fa-times"></i> 取消</button>
                </div>
            `;
            
            document.body.appendChild(panel);
            
            // 获取相关元素
            const dropZone = document.getElementById('drop-zone');
            const fileInput = document.getElementById('file-input');
            const browseBtn = document.getElementById('browse-btn');
            const pasteBtn = document.getElementById('paste-btn');
            const cancelBtn = document.getElementById('upload-cancel-btn');
            
            // 点击浏览按钮
            browseBtn.addEventListener('click', function() {
                fileInput.click();
            });
            
            // 文件输入改变事件
            fileInput.addEventListener('change', function(e) {
                if (e.target.files.length > 0) {
                    handleImageFiles(e.target.files);
                    panel.remove();
                }
            });
            
            // 粘贴上传功能
            pasteBtn.addEventListener('click', function() {
                showPasteInstructions();
            });
            
            // 拖拽上传功能 - 已禁用拖动功能
            // dropZone.addEventListener('dragover', function(e) {
            //     e.preventDefault();
            //     dropZone.style.borderColor = '#4cc9f0';
            //     dropZone.style.backgroundColor = '#f8f9ff';
            // });
            // 
            // dropZone.addEventListener('dragleave', function(e) {
            //     e.preventDefault();
            //     dropZone.style.borderColor = '#ccc';
            //     dropZone.style.backgroundColor = 'transparent';
            // });
            // 
            // dropZone.addEventListener('drop', function(e) {
            //     e.preventDefault();
            //     dropZone.style.borderColor = '#ccc';
            //     dropZone.style.backgroundColor = 'transparent';
            //     
            //     if (e.dataTransfer.files.length > 0) {
            //         handleImageFiles(e.dataTransfer.files);
            //         panel.remove();
            //     }
            // });
            
            // 取消按钮
            cancelBtn.addEventListener('click', function() {
                panel.remove();
            });
        }
        
        // 处理图片文件
        function handleImageFiles(files) {
            for (let i = 0; i < files.length; i++) {
                const file = files[i];
                
                // 验证文件类型
                if (!file.type.match('image.*')) {
                    showStatus('error', '请选择有效的图片文件');
                    continue;
                }
                
                // 验证文件大小（5MB限制）
                if (file.size > 5 * 1024 * 1024) {
                    showStatus('error', '文件大小超过5MB限制');
                    continue;
                }
                
                // 读取并处理图片
                const reader = new FileReader();
                reader.onload = function(e) {
                    // 创建缩略图并插入到画布
                    createAndInsertImage(e.target.result, file.name);
                };
                reader.readAsDataURL(file);
            }
        }
        
        // 显示粘贴上传说明
        function showPasteInstructions() {
            showStatus('info', '请按 Ctrl+V 粘贴图片');
            
            // 监听粘贴事件
            document.addEventListener('paste', handlePasteEvent, { once: true });
        }
        
        // 处理粘贴事件
        function handlePasteEvent(e) {
            const items = (e.clipboardData || e.originalEvent.clipboardData).items;
            
            for (let i = 0; i < items.length; i++) {
                if (items[i].type.indexOf('image') !== -1) {
                    const blob = items[i].getAsFile();
                    
                    // 验证文件大小
                    if (blob.size > 5 * 1024 * 1024) {
                        showStatus('error', '粘贴的图片超过5MB限制');
                        return;
                    }
                    
                    const reader = new FileReader();
                    reader.onload = function(e) {
                        // 创建缩略图并插入到画布
                        createAndInsertImage(e.target.result, 'pasted_image.png');
                    };
                    reader.readAsDataURL(blob);
                    
                    return; // 只处理第一个图片
                }
            }
            
            showStatus('warning', '剪贴板中没有发现图片');
        }
        
        // 创建并插入图片到画布
        function createAndInsertImage(src, fileName) {
            // 创建图片元素
            const img = document.createElement('img');
            img.src = src;
            img.alt = fileName;
            img.style.maxWidth = '100%';
            img.style.height = 'auto';
            img.style.margin = '10px 0';
            img.classList.add('editable-image');
            
            // 添加右键菜单用于图像美化
            img.oncontextmenu = function(e) {
                e.preventDefault();
                showImageEnhancementMenu(e, img);
            };
            
            // 添加点击选中效果
            img.onclick = function(e) {
                e.stopPropagation();
                // 移除其他选中状态
                document.querySelectorAll('.image-selected').forEach(el => {
                    el.classList.remove('image-selected');
                    el.style.outline = '';
                });
                
                // 添加选中状态
                this.classList.add('image-selected');
                this.style.outline = '2px solid #4cc9f0';
            };
            
            // 插入到当前光标位置或内容末尾
            const slideContent = document.getElementById('slideContent');
            slideContent.appendChild(img);
            
            // 保存到后端
            autoSaveContent();
            
            showStatus('success', '图片已插入');
        }
        
        // 高亮悬停元素
        function highlightElementOnHover(event) {
            // 移除之前高亮的元素
            const previouslyHighlighted = document.querySelector('.highlighted-element');
            if (previouslyHighlighted) {
                previouslyHighlighted.classList.remove('highlighted-element');
            }
            
            // 高亮当前悬停的元素
            event.target.classList.add('highlighted-element');
            
            // 添加临时样式
            event.target.style.outline = '2px solid #4cc9f0';
            event.target.style.outlineOffset = '2px';
            
            // 鼠标离开时移除高亮
            event.target.onmouseleave = function() {
                event.target.style.outline = '';
                event.target.style.outlineOffset = '';
                event.target.classList.remove('highlighted-element');
            };
        }
        
        // 启用内联编辑（指中即改）
        function enableInlineEditing(element) {
            // 移除之前的高亮样式
            element.style.outline = '';
            element.style.outlineOffset = '';
            
            // 如果元素本身不是可编辑的，创建一个编辑器
            if (!element.hasAttribute('contenteditable') || element.getAttribute('contenteditable') !== 'true') {
                element.setAttribute('contenteditable', 'true');
                element.focus();
                
                // 设置编辑样式
                element.style.backgroundColor = '#fff9c4'; // 柠檬黄色背景表示可编辑
                element.style.outline = '2px solid #4cc9f0';
                element.style.padding = '5px';
                
                // 监听编辑完成事件
                element.addEventListener('blur', function() {
                    finishInlineEditing(element);
                });
                
                // 监听Enter键完成编辑
                element.addEventListener('keydown', function(e) {
                    if (e.key === 'Enter') {
                        e.preventDefault();
                        finishInlineEditing(element);
                    }
                });
            }
            
            // 保存当前状态到撤销栈
            saveStateToUndoStack();
        }
        
        // 完成内联编辑
        function finishInlineEditing(element) {
            // 移除编辑样式
            element.style.backgroundColor = '';
            element.style.outline = '';
            element.style.padding = '';
            element.removeAttribute('contenteditable');
            
            // 保存修改到后端
            autoSaveContent();
            
            showStatus('success', '内容已保存');
        }
        
        // 启用文本编辑
        function enableTextEditing(element) {
            // 保存当前状态
            saveStateToUndoStack();
            
            // 启用内联编辑
            enableInlineEditing(element);
        }
        
        // 缩放幻灯片
        function zoomSlide(factor) {
            const slide = document.getElementById('currentSlide');
            const currentTransform = slide.style.transform || 'scale(1)';
            const currentScale = parseFloat(currentTransform.replace('scale(', '').replace(')', '')) || 1;
            const newScale = Math.max(0.5, Math.min(2, currentScale + factor)); // 限制缩放在0.5到2之间
            slide.style.transform = `scale(${newScale})`;
        }
        
        // 插入图片
        function insertImage() {
            // 创建文件输入元素
            const fileInput = document.createElement('input');
            fileInput.type = 'file';
            fileInput.accept = 'image/*';
            fileInput.onchange = function(event) {
                const file = event.target.files[0];
                if (file) {
                    const reader = new FileReader();
                    reader.onload = function(e) {
                        // 在当前光标位置插入图片（如果在编辑器中）
                        if (quillEditor) {
                            const range = quillEditor.getSelection();
                            if (range) {
                                quillEditor.insertEmbed(range.index, 'image', e.target.result);
                            } else {
                                quillEditor.insertEmbed(0, 'image', e.target.result);
                            }
                        } else {
                            // 如果不在编辑器中，直接添加到内容区
                            const img = document.createElement('img');
                            img.src = e.target.result;
                            img.style.maxWidth = '100%';
                            img.style.height = 'auto';
                            img.classList.add('editable-image'); // 添加可编辑类
                            
                            // 添加右键菜单用于图像美化
                            img.oncontextmenu = function(e) {
                                e.preventDefault();
                                showImageEnhancementMenu(e, img);
                            };
                            
                            document.getElementById('slideContent').appendChild(img);
                        }
                    };
                    reader.readAsDataURL(file);
                }
            };
            fileInput.click();
        }
        
        // 显示图像美化菜单
        function showImageEnhancementMenu(event, imgElement) {
            // 隐藏之前的菜单
            const existingMenu = document.getElementById('image-enhancement-menu');
            if (existingMenu) {
                existingMenu.remove();
            }
            
            // 创建美化菜单
            const menu = document.createElement('div');
            menu.id = 'image-enhancement-menu';
            menu.className = 'enhancement-menu';
            menu.style.position = 'fixed';
            menu.style.left = event.pageX + 'px';
            menu.style.top = event.pageY + 'px';
            menu.style.backgroundColor = 'white';
            menu.style.border = '1px solid #ccc';
            menu.style.padding = '10px';
            menu.style.boxShadow = '0 4px 8px rgba(0,0,0,0.2)';
            menu.style.zIndex = '10000';
            menu.style.borderRadius = '4px';
            menu.innerHTML = `
                <div style="margin-bottom: 8px;"><strong>图像美化</strong></div>
                <button class="btn btn-sm" onclick="applyImageEffect('${imgElement.src}', 'brightness', '${imgElement.outerHTML.replace(/"/g, '&quot;')}')" style="display:block; width:100%; margin-bottom: 5px;">亮度增强</button>
                <button class="btn btn-sm" onclick="applyImageEffect('${imgElement.src}', 'contrast', '${imgElement.outerHTML.replace(/"/g, '&quot;')}')" style="display:block; width:100%; margin-bottom: 5px;">对比度增强</button>
                <button class="btn btn-sm" onclick="applyImageEffect('${imgElement.src}', 'saturation', '${imgElement.outerHTML.replace(/"/g, '&quot;')}')" style="display:block; width:100%; margin-bottom: 5px;">饱和度增强</button>
                <button class="btn btn-sm" onclick="applyImageEffect('${imgElement.src}', 'vintage', '${imgElement.outerHTML.replace(/"/g, '&quot;')}')" style="display:block; width:100%; margin-bottom: 5px;">复古效果</button>
                <button class="btn btn-sm" onclick="applyImageEffect('${imgElement.src}', 'clarity', '${imgElement.outerHTML.replace(/"/g, '&quot;')}')" style="display:block; width:100%;">清晰化</button>
            `;
            
            document.body.appendChild(menu);
            
            // 点击其他地方关闭菜单
            const closeMenu = function() {
                if (document.getElementById('image-enhancement-menu')) {
                    document.getElementById('image-enhancement-menu').remove();
                }
                document.removeEventListener('click', closeMenu);
            };
            setTimeout(() => {
                document.addEventListener('click', closeMenu);
            }, 100);
        }
        
        // 应用图像效果
        function applyImageEffect(imageSrc, effectType, originalHtml) {
            // 隐藏菜单
            const menu = document.getElementById('image-enhancement-menu');
            if (menu) menu.remove();
            
            // 使用CamanJS处理图像
            if (typeof Caman !== 'undefined') {
                // 创建一个临时canvas来处理图像
                const tempCanvas = document.createElement('canvas');
                const ctx = tempCanvas.getContext('2d');
                const img = new Image();
                img.crossOrigin = 'Anonymous';
                img.src = imageSrc;
                
                img.onload = function() {
                    tempCanvas.width = img.width;
                    tempCanvas.height = img.height;
                    ctx.drawImage(img, 0, 0);
                    
                    // 应用效果
                    Caman(tempCanvas, function() {
                        switch(effectType) {
                            case 'brightness':
                                this.brightness(15);
                                break;
                            case 'contrast':
                                this.contrast(10);
                                break;
                            case 'saturation':
                                this.saturation(20);
                                break;
                            case 'vintage':
                                this.vintage();
                                break;
                            case 'clarity':
                                this.clarity();
                                break;
                        }
                        
                        this.render(function() {
                            // 替换原图像
                            const allImages = document.querySelectorAll('.editable-image');
                            allImages.forEach(imgEl => {
                                if (imgEl.src === imageSrc) {
                                    imgEl.src = tempCanvas.toDataURL('image/png');
                                }
                            });
                            
                            showStatus('success', '图像效果已应用');
                        });
                    });
                };
            } else {
                // 如果CamanJS未加载，使用CSS滤镜作为替代
                const allImages = document.querySelectorAll('.editable-image');
                allImages.forEach(imgEl => {
                    if (imgEl.src === imageSrc) {
                        switch(effectType) {
                            case 'brightness':
                                imgEl.style.filter = 'brightness(1.15)';
                                break;
                            case 'contrast':
                                imgEl.style.filter = 'contrast(1.1)';
                                break;
                            case 'saturation':
                                imgEl.style.filter = 'saturate(1.2)';
                                break;
                            case 'vintage':
                                imgEl.style.filter = 'sepia(0.3) saturate(1.5) contrast(0.9)';
                                break;
                            case 'clarity':
                                imgEl.style.filter = 'contrast(1.2) saturate(1.1)';
                                break;
                        }
                        
                        showStatus('success', '图像效果已应用（CSS滤镜）');
                    }
                });
            }
        }
        
        // 初始化画板
        function initSketchPad() {
            const canvas = document.getElementById('sketchCanvas');
            if (canvas) {
                canvas.width = canvas.offsetWidth;
                canvas.height = canvas.offsetHeight;
                sketchContext = canvas.getContext('2d');
                sketchContext.lineWidth = 3;
                sketchContext.lineCap = 'round';
                sketchContext.strokeStyle = '#000000';
                
                // 事件监听 - 已禁用拖动功能
                // canvas.addEventListener('mousedown', startSketch);
                // canvas.addEventListener('mousemove', drawSketch);
                // canvas.addEventListener('mouseup', stopSketch);
                // canvas.addEventListener('mouseout', stopSketch);
                // 
                // // 触摸事件支持
                // canvas.addEventListener('touchstart', handleTouch);
                // canvas.addEventListener('touchmove', handleTouch);
                // canvas.addEventListener('touchend', stopSketch);
            }
        }
        
        // 画板功能
        function startSketch(e) {
            isSketching = true;
            const rect = e.target.getBoundingClientRect();
            sketchContext.beginPath();
            sketchContext.moveTo(e.clientX - rect.left, e.clientY - rect.top);
        }
        
        function drawSketch(e) {
            if (!isSketching) return;
            const rect = e.target.getBoundingClientRect();
            sketchContext.lineTo(e.clientX - rect.left, e.clientY - rect.top);
            sketchContext.stroke();
        }
        
        function stopSketch() {
            if (isSketching) {
                isSketching = false;
                sketchContext.beginPath();
            }
        }
        
        function handleTouch(e) {
            e.preventDefault();
            const touch = e.touches[0];
            const mouseEvent = new MouseEvent(e.type === 'touchstart' ? 'mousedown' : 'mousemove', {
                clientX: touch.clientX,
                clientY: touch.clientY
            });
            e.target.dispatchEvent(mouseEvent);
        }
        
        function clearSketch() {
            const canvas = document.getElementById('sketchCanvas');
            if (canvas && sketchContext) {
                sketchContext.clearRect(0, 0, canvas.width, canvas.height);
            }
        }
        
        // 输入方式切换
        function switchInputMethod(method) {
            inputMethod = method;
            
            // 更新按钮状态
            document.querySelectorAll('.btn-outline').forEach(btn => {
                if (btn.onclick && btn.innerHTML.includes(method.charAt(0).toUpperCase())) {
                    btn.style.backgroundColor = '#4361ee';
                    btn.style.color = 'white';
                } else {
                    btn.style.backgroundColor = '';
                    btn.style.color = '';
                }
            });
            
            // 显示对应输入区域
            document.getElementById('voiceInputSection').style.display = method === 'voice' ? 'flex' : 'none';
            document.getElementById('sketchInputSection').style.display = method === 'sketch' ? 'block' : 'none';
        }
        
        // 语音录制功能
        function toggleVoiceRecording() {
            const btn = document.getElementById('voiceRecordBtn');
            const status = document.getElementById('voiceStatus');
            
            if (!isRecording) {
                // 开始录音
                btn.classList.add('recording');
                status.textContent = '正在录音... 点击停止';
                isRecording = true;
                
                // 这里应该集成实际的语音识别API
                // 暂时模拟录音效果
                setTimeout(() => {
                    if (isRecording) {
                        toggleVoiceRecording(); // 自动停止
                        document.getElementById('modificationText').value = '这是通过语音输入的修改意见示例';
                    }
                }, 5000);
            } else {
                // 停止录音
                btn.classList.remove('recording');
                status.textContent = '录音已停止';
                isRecording = false;
            }
        }
        
        // 页面加载初始化
        document.addEventListener('DOMContentLoaded', function() {
            initSketchPad();
            loadInitialContent();
            updateVersionHistory(); // 加载版本历史
            
            // Tab切换功能
            document.querySelectorAll('.tab-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    const tabId = this.getAttribute('data-tab');
                    
                    // 更新按钮状态
                    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
                    this.classList.add('active');
                    
                    // 显示对应内容
                    document.querySelectorAll('.tab-content').forEach(content => {
                        content.classList.remove('active');
                    });
                    document.getElementById(`${tabId}-tab`).classList.add('active');
                    
                    // 如果切换到历史标签页，更新上传历史记录
                    if (tabId === 'history') {
                        updateUploadHistory();
                    } else if (tabId === 'upload') {
                        // 如果切换到上传标签页，更新最近文件列表
                        updateRecentFiles();
                    }
                });
            });
            
            // 文件拖拽上传 - 已禁用拖动功能
            // const uploadArea = document.querySelector('.upload-area');       
            // uploadArea.addEventListener('dragover', function(e) {
            //     e.preventDefault();
            //     this.classList.add('drag-over');
            // });
            //
            // uploadArea.addEventListener('dragleave', function(e) {
            //     e.preventDefault();
            //     this.classList.remove('drag-over');
            // });
            //
            // uploadArea.addEventListener('drop', function(e) {
            //     e.preventDefault();
            //     this.classList.remove('drag-over');
            //     const files = e.dataTransfer.files;
            //     handleMultipleFiles(files);
            // });
            
            // 初始调整幻灯片缩放
            setTimeout(adjustSlideScale, 500);
        });
        
        // 监听窗口大小变化，动态调整缩放
        window.addEventListener('resize', function() {
            adjustSlideScale();
        });

        // 加载初始内容
        function loadInitialContent() {
            showStatus('loading', '正在加载初始内容...');
            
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
                    
                    renderSlidesList(currentContent.slides);
                    renderCurrentSlide(currentContent.slides[0]);
                    updateRecentFiles();
                    hideStatus();
                } else {
                    showStatus('error', '加载初始内容失败: ' + (data.error || '未知错误'));
                }
            })
            .catch(error => {
                showStatus('error', '网络错误: ' + error.message);
            });
        }
        
        // 渲染幻灯片列表
        function renderSlidesList(slides) {
            const container = document.getElementById('slidesListContainer');
            container.innerHTML = '';
            
            slides.forEach((slide, index) => {
                const slideItem = document.createElement('div');
                slideItem.className = 'slide-item';
                slideItem.innerHTML = `
                    <i class="fas fa-file-alt"></i>
                    <div>
                        <div>${slide.title}</div>
                        <small>幻灯片 ${index + 1}</small>
                    </div>
                `;
                slideItem.onclick = () => selectSlide(index);
                container.appendChild(slideItem);
            });
        }
        
        // 选择幻灯片
        function selectSlide(index) {
            goToSlide(index);
        }
        
        // 渲染当前幻灯片
        function renderCurrentSlide(slide) {
            if (!slide) return;
            
            document.getElementById('slideTitle').textContent = slide.title;
            document.getElementById('slideContent').innerHTML = slide.content.replace(/\\n/g, '<br>');
            
            // 更新幻灯片计数器
            updateSlideCounter();
        }
        
        // 当前幻灯片索引
        let currentSlideIndex = 0;

        // 显示当前幻灯片或文档
        function renderCurrentSlide(slide) {
            if (!slide) return;

            document.getElementById('slideTitle').textContent = slide.title;
            document.getElementById('slideContent').innerHTML = slide.content.replace(/\\n/g, '<br>');

            // 渲染数学公式
            renderMathInSlide(document.getElementById('slideContent'));

            // 更新幻灯片计数器
            updateSlideCounter();
        }

        // 渲染幻灯片中的数学公式
        function renderMathInSlide(container) {
            if (typeof katex !== 'undefined') {
                // 查找所有包含LaTeX的元素
                const mathElements = container.querySelectorAll('.math-equation, .math-formula');
                mathElements.forEach(el => {
                    let latex = el.textContent || el.innerText;
                    // 检查是否已经是LaTeX格式
                    if (latex.includes('$') || latex.includes('\\(') || latex.includes('\\[')) {
                        // 已经是LaTeX格式，直接渲染
                        try {
                            katex.render(latex, el, {
                                throwOnError: false,
                                displayMode: latex.includes('\\[') || latex.includes('$$') || latex.startsWith('$') && latex.endsWith('$') && (latex.match(/\$/g) || []).length > 2
                            });
                        } catch (e) {
                            console.warn('LaTeX rendering error:', e);
                            el.innerHTML = latex; // 回退到原始文本
                        }
                    } else {
                        // 简单包装为LaTeX格式
                        const displayMode = latex.length > 30; // 长公式使用display模式
                        try {
                            katex.render(latex, el, {
                                throwOnError: false,
                                displayMode: displayMode
                            });
                        } catch (e) {
                            console.warn('LaTeX rendering error:', e);
                            el.innerHTML = latex; // 回退到原始文本
                        }
                    }
                });
            }
        }

        // 切换视图模式（幻灯片/文档）
        function switchViewMode(mode) {
            const navigationControls = document.querySelector('.slide-navigation');
            const aspectRatioBtn = document.getElementById('aspectRatioBtn');

            if (mode === 'document') {
                // 隐藏幻灯片导航
                if (navigationControls) {
                    navigationControls.style.display = 'none';
                }
                if (aspectRatioBtn) {
                    aspectRatioBtn.style.display = 'none';
                }
            } else {
                // 显示幻灯片导航
                if (navigationControls) {
                    navigationControls.style.display = 'flex';
                }
                if (aspectRatioBtn) {
                    aspectRatioBtn.style.display = 'inline-flex';
                }
            }
        }
        function handleSlideClick(event) {
            // 如果当前处于编辑模式，忽略点击
            if (document.getElementById('modificationPopup').style.display === 'flex') {
                return;
            }
            
            // 检查是否点击的是可编辑元素
            const target = event.target;
            if (target.classList.contains('slide-title') || target.classList.contains('slide-content')) {
                // 直接进入内联编辑模式
                toggleEditMode(target);
            } else {
                // 记录点击的元素
                selectedElement = target;
                
                // 显示修改弹窗
                openModificationPopup();
            }
        }
        
        // 幻灯片导航功能
        function navigateSlide(direction) {
            if (!currentContent || !currentContent.slides || currentContent.slides.length === 0) {
                return;
            }
            
            const totalSlides = currentContent.slides.length;
            let newIndex = currentSlideIndex + direction;
            
            // 循环导航：如果超出范围则回到开头或结尾
            if (newIndex < 0) {
                newIndex = totalSlides - 1;
            } else if (newIndex >= totalSlides) {
                newIndex = 0;
            }
            
            goToSlide(newIndex);
        }
        
        // 跳转到指定幻灯片
        function goToSlide(index) {
            if (!currentContent || !currentContent.slides || index < 0 || index >= currentContent.slides.length) {
                return;
            }
            
            currentSlideIndex = index;
            
            // 更新选中状态
            document.querySelectorAll('.slide-item').forEach((item, i) => {
                if (i === index) {
                    item.classList.add('active');
                } else {
                    item.classList.remove('active');
                }
            });
            
            // 渲染选中的幻灯片
            renderCurrentSlide(currentContent.slides[index]);
            
            // 更新幻灯片计数器
            updateSlideCounter();
        }
        
        // 更新幻灯片计数器显示
        function updateSlideCounter() {
            const currentNumElement = document.getElementById('currentSlideNum');
            const totalElement = document.getElementById('totalSlides');
            const counterElement = document.getElementById('slideCounter');
            
            if (currentNumElement && totalElement) {
                currentNumElement.textContent = currentSlideIndex + 1;
                totalElement.textContent = currentContent?.slides?.length || 1;
            }
            
            // 如果只有1张幻灯片，隐藏导航按钮
            if (currentContent?.slides?.length <= 1) {
                document.getElementById('prevSlideBtn').style.display = 'none';
                document.getElementById('nextSlideBtn').style.display = 'none';
                counterElement.style.background = '#f8f9fa';
            } else {
                document.getElementById('prevSlideBtn').style.display = 'flex';
                document.getElementById('nextSlideBtn').style.display = 'flex';
                counterElement.style.background = 'white';
            }
        }
        
        // 打开修改弹窗
        function openModificationPopup() {
            document.getElementById('modificationPopup').style.display = 'flex';
            document.getElementById('modificationText').focus();
        }
        
        // 关闭修改弹窗
        function closeModificationPopup() {
            document.getElementById('modificationPopup').style.display = 'none';
            document.getElementById('modificationText').value = '';
        }
        
        // 提交修改
        function submitModification() {
            const modificationText = document.getElementById('modificationText').value.trim();
            if (!modificationText) {
                showStatus('warning', '请输入修改意见');
                return;
            }
            
            showStatus('loading', '正在处理修改...');
            
            // 准备修改数据
            const modificationData = {
                opinion: modificationText,
                current_instruction: currentInstruction,
                target_element: selectedElement ? selectedElement.tagName + '.' + selectedElement.className : 'slide',
                input_method: inputMethod
            };
            
            // 如果是手写输入，添加手绘数据
            if (inputMethod === 'sketch' && sketchContext) {
                modificationData.sketch_data = document.getElementById('sketchCanvas').toDataURL();
            }
            
            // 发送到后端处理
            fetch('/api/modify', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(modificationData)
            })
            .then(response => response.json())
            .then(data => {
                if (data.new_instruction) {
                    // 更新指令并重新生成内容
                    currentInstruction = data.new_instruction;
                    
                    // 重新生成内容
                    regenerateContent(currentInstruction);
                } else {
                    showStatus('error', '处理修改时出错: ' + (data.error || '未知错误'));
                }
            })
            .catch(error => {
                showStatus('error', '网络错误: ' + error.message);
            });
            
            closeModificationPopup();
        }
        
        // 重新生成内容
        function regenerateContent(newInstruction) {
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
                    currentContent = data.content;
                    currentInstruction = newInstruction;
                    currentFileIds = data.file_ids;
                    
                    renderSlidesList(currentContent.slides);
                    renderCurrentSlide(currentContent.slides[0]); // 显示第一张幻灯片
                    
                    showStatus('success', '内容已更新');
                } else {
                    showStatus('error', '重新生成内容失败: ' + (data.error || '未知错误'));
                }
            })
            .catch(error => {
                showStatus('error', '网络错误: ' + error.message);
            });
        }
        
        // 文件上传处理
        function handleFileUpload(event) {
            const files = event.target.files;
            handleMultipleFiles(files);
        }
        
        function handleMultipleFiles(files) {
            for (let i = 0; i < files.length; i++) {
                const file = files[i];
                uploadFile(file);
            }
        }
        
        function uploadFile(file) {
            showStatus('loading', `正在上传 ${file.name}...`);
            
            const formData = new FormData();
            formData.append('file', file);
            
            fetch('/api/upload', {
                method: 'POST',
                body: formData
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    showStatus('success', `文件 ${file.name} 上传成功`);
                    updateRecentFiles();
                } else {
                    showStatus('error', `上传失败: ${data.error}`);
                }
            })
            .catch(error => {
                showStatus('error', `上传错误: ${error.message}`);
            });
        }
        
        // 更新最近文件列表
        function updateRecentFiles() {
            fetch('/api/recent-files')
                .then(response => response.json())
                .then(files => {
                    const container = document.getElementById('recentFilesList');
                    container.innerHTML = '';
                    
                    files.slice(0, 5).forEach(file => {
                        const fileItem = document.createElement('div');
                        fileItem.className = 'slide-item';
                        fileItem.innerHTML = `
                            <i class="fas fa-file"></i>
                            <div>
                                <div>${file.name}</div>
                                <small>${new Date(file.uploaded_at).toLocaleString()}</small>
                            </div>
                        `;
                        fileItem.onclick = () => loadUploadedFile(file.id);
                        container.appendChild(fileItem);
                    });
                });
        }
        
        // 更新版本历史列表
        function updateVersionHistory() {
            // 检查当前激活的标签页，如果是history-tab则显示上传历史，否则显示修改历史
            const activeTab = document.querySelector('.tab-btn.active').getAttribute('data-tab');
            
            if (activeTab === 'history') {
                // 显示上传历史记录
                updateUploadHistory();
            } else {
                // 显示修改历史记录
                fetch('/api/version-history')
                    .then(response => response.json())
                    .then(history => {
                        const container = document.getElementById('historyList');
                        container.innerHTML = '';
                        
                        history.forEach(record => {
                            const historyItem = document.createElement('div');
                            historyItem.className = 'slide-item';
                            historyItem.innerHTML = `
                                <i class="fas fa-history"></i>
                                <div>
                                    <div>修改: ${record.opinion.substring(0, 30)}${record.opinion.length > 30 ? '...' : ''}</div>
                                    <small>${new Date(record.timestamp).toLocaleString()}</small>
                                </div>
                            `;
                            container.appendChild(historyItem);
                        });
                        
                        if (history.length === 0) {
                            container.innerHTML = '<p style="padding: 10px; color: #999; text-align: center;">暂无修改历史</p>';
                        }
                    });
            }
        }
        
        // 更新上传历史记录
        function updateUploadHistory() {
            fetch('/api/upload-history')
                .then(response => response.json())
                .then(history => {
                    const container = document.getElementById('historyList');
                    container.innerHTML = '';
                    
                    history.forEach(record => {
                        const historyItem = document.createElement('div');
                        historyItem.className = 'slide-item';
                        historyItem.innerHTML = `
                            <i class="fas fa-file-${record.file_type || 'upload'}"></i>
                            <div>
                                <div>${record.filename}</div>
                                <small>${record.file_size_display} • ${new Date(record.upload_time).toLocaleString()}</small>
                            </div>
                        `;
                        container.appendChild(historyItem);
                    });
                    
                    if (history.length === 0) {
                        container.innerHTML = '<p style="padding: 10px; color: #999; text-align: center;">暂无上传历史</p>';
                    }
                })
                .catch(error => {
                    console.error('获取上传历史失败:', error);
                    const container = document.getElementById('historyList');
                    container.innerHTML = '<p style="padding: 10px; color: #999; text-align: center;">获取历史记录失败</p>';
                });
        }
        
        // 保存当前编辑
        function saveCurrentChanges() {
            if (!currentContent) {
                showStatus('warning', '没有内容可保存');
                return;
            }
            
            fetch('/api/save-edits', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    content: currentContent,
                    instruction: currentInstruction
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    showStatus('success', '更改已保存');
                    updateVersionHistory(); // 更新历史记录显示
                } else {
                    showStatus('error', '保存失败: ' + data.error);
                }
            })
            .catch(error => {
                showStatus('error', '保存错误: ' + error.message);
            });
        }
        
        // 加载上传的文件
        function loadUploadedFile(fileId) {
            fetch(`/api/load-file/${fileId}`)
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        currentContent = data.content;

                        // 根据文件类型采用不同的显示方式
                        if (currentContent.type === 'document') {
                            // 显示文档格式
                            renderDocumentView(currentContent);
                        } else {
                            // 显示幻灯片格式（原有的逻辑）
                            renderSlidesList(currentContent.slides);

                            // 重置当前幻灯片索引并显示第一张幻灯片
                            currentSlideIndex = 0;
                            renderCurrentSlide(currentContent.slides[0]);

                            // 更新幻灯片计数器
                            updateSlideCounter();
                        }

                        showStatus('success', '文件加载成功');
                    } else {
                        showStatus('error', '加载文件失败: ' + data.error);
                    }
                });
        }

        // 渲染文档视图（类似Office）
        function renderDocumentView(content) {
            // 切换到文档视图模式
            switchViewMode('document');

            // 获取文档内容
            let documentHtml = '';
            if (content.document_type === 'pdf') {
                // PDF文档
                documentHtml = `
                    <div class="document-viewer">
                        <h2 class="document-title">${content.title}</h2>
                        <div class="document-info">
                            <p><strong>总页数:</strong> ${content.total_pages}</p>
                            <p><strong>字符数:</strong> ${content.char_count}</p>
                        </div>
                        <div class="document-content">
                            ${content.content.replace(/\n/g, '<br>').replace(/---PAGE BREAK---/g, '<hr><p style="text-align: center; font-style: italic;">[页分隔符]</p>')}
                        </div>
                    </div>
                `;
            } else if (content.document_type === 'word') {
                // Word文档
                const paragraphs = content.paragraphs || [];
                documentHtml = `
                    <div class="document-viewer">
                        <h2 class="document-title">${content.title}</h2>
                        <div class="document-info">
                            <p><strong>段落数:</strong> ${paragraphs.length}</p>
                            <p><strong>字符数:</strong> ${content.char_count}</p>
                        </div>
                        <div class="document-content">
                            ${paragraphs.map(p => `<p>${p}</p>`).join('')}
                        </div>
                    </div>
                `;
            } else {
                // 通用文档格式
                documentHtml = `
                    <div class="document-viewer">
                        <h2 class="document-title">${content.title}</h2>
                        <div class="document-content">
                            ${content.content.replace(/\n/g, '<br>')}
                        </div>
                    </div>
                `;
            }

            // 更新当前幻灯片区域
            const slidePreview = document.getElementById('currentSlide');
            if (slidePreview) {
                slidePreview.innerHTML = documentHtml;
                // 添加内容可编辑属性（如果需要的话）
                slidePreview.setAttribute('contenteditable', 'false'); // 文档视图不允许直接编辑

                // 渲染文档中的数学公式
                renderMathInSlide(slidePreview);
            }
        }
        
        // 添加新幻灯片
        function addNewSlide() {
            if (!currentContent || !currentContent.slides) {
                showStatus('error', '当前内容为空，无法添加幻灯片');
                return;
            }
            
            const newSlide = {
                title: `新幻灯片 ${currentContent.slides.length + 1}`,
                content: '在此处添加幻灯片内容...'
            };
            
            currentContent.slides.push(newSlide);
            renderSlidesList(currentContent.slides);
            selectSlide(currentContent.slides.length - 1);
            
            // 更新幻灯片计数器
            updateSlideCounter();
            
            showStatus('success', '新幻灯片已添加');
        }
        
        // 保存当前更改
        function saveCurrentChanges() {
            if (!currentContent) {
                showStatus('warning', '没有内容可保存');
                return;
            }
            
            // 这里应该实现保存逻辑
            showStatus('success', '更改已保存');
        }
        
        // 导出当前幻灯片
        function exportCurrentSlide() {
            // 显示导出格式选择对话框
            showExportDialog();
        }
        
        // 显示导出对话框
        function showExportDialog() {
            // 创建导出对话框
            const dialog = document.createElement('div');
            dialog.className = 'modification-popup';
            dialog.id = 'exportDialog';
            dialog.style.display = 'flex';
            dialog.innerHTML = `
                <div class="popup-content">
                    <div class="popup-header">
                        <h3>导出课件</h3>
                        <button class="btn" onclick="closeExportDialog()">&times;</button>
                    </div>
                    <div class="popup-body">
                        <div class="input-group">
                            <label>选择导出格式</label>
                            <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 10px;">
                                <button class="btn btn-outline" onclick="performExport('pdf')">PDF</button>
                                <button class="btn btn-outline" onclick="performExport('pptx')">PPTX</button>
                                <button class="btn btn-outline" onclick="performExport('docx')">DOCX</button>
                                <button class="btn btn-outline" onclick="performExport('png')">PNG</button>
                                <button class="btn btn-outline" onclick="performExport('jpg')">JPG</button>
                                <button class="btn btn-outline" onclick="performExport('html')">HTML</button>
                                <button class="btn btn-outline" onclick="performExport('mp4')">MP4</button>
                                <button class="btn btn-outline" onclick="performExport('gif')">GIF</button>
                                <button class="btn btn-outline" onclick="performExport('svg')">SVG</button>
                            </div>
                        </div>
                        <div class="input-group">
                            <label>
                                <input type="checkbox" id="exportCurrentOnly"> 仅导出当前幻灯片
                            </label>
                        </div>
                    </div>
                    <div class="popup-footer">
                        <button class="btn btn-outline" onclick="closeExportDialog()">取消</button>
                    </div>
                </div>
            `;
            document.body.appendChild(dialog);
        }
        
        // 执行导出
        function performExport(format) {
            const exportCurrentOnly = document.getElementById('exportCurrentOnly').checked;
            const slideIndex = exportCurrentOnly ? getCurrentSlideIndex() : null;
            
            showStatus('loading', `正在导出为${format}格式...`);
            
            fetch('/api/export', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    content: currentContent,
                    format: format,
                    slide_index: slideIndex
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    // 下载文件
                    window.open(`/api/download/${data.file_id}`, '_blank');
                    showStatus('success', `已导出为${format}格式`);
                } else {
                    showStatus('error', `导出失败: ${data.error}`);
                }
                closeExportDialog();
            })
            .catch(error => {
                showStatus('error', `导出错误: ${error.message}`);
                closeExportDialog();
            });
        }
        
        // 获取当前幻灯片索引
        function getCurrentSlideIndex() {
            const activeSlide = document.querySelector('.slide-item.active');
            if (activeSlide) {
                const slides = document.querySelectorAll('.slide-item');
                return Array.from(slides).indexOf(activeSlide);
            }
            // 如果没有活动的幻灯片，尝试通过其他方式确定当前幻灯片
            // 这里可以根据当前显示的内容匹配来确定索引
            if (currentContent && currentContent.slides) {
                const currentTitle = document.getElementById('slideTitle').textContent;
                for (let i = 0; i < currentContent.slides.length; i++) {
                    if (currentContent.slides[i].title === currentTitle) {
                        return i;
                    }
                }
            }
            return 0; // 默认返回第一张
        }
        
        // 关闭导出对话框
        function closeExportDialog() {
            const dialog = document.getElementById('exportDialog');
            if (dialog) {
                dialog.remove();
            }
        }
        
        // 显示状态信息
        function showStatus(type, message) {
            const indicator = document.getElementById('statusIndicator');
            indicator.textContent = message;
            indicator.className = `status-indicator status-${type}`;
            indicator.style.display = 'block';
            
            // 3秒后自动隐藏
            setTimeout(hideStatus, 3000);
        }
        
        // 自动调整幻灯片缩放以适应容器
        function adjustSlideScale() {
            const slideContainer = document.getElementById('currentSlide');
            if (!slideContainer) return;
            
            // 获取容器的实际可用尺寸
            const containerRect = slideContainer.parentElement.getBoundingClientRect();
            const containerWidth = containerRect.width;
            const containerHeight = containerRect.height;
            
            // 获取幻灯片的固有宽高比
            const isWidescreen = slideContainer.classList.contains('widescreen');
            const aspectRatio = isWidescreen ? 16/9 : 4/3;
            
            // 计算适合容器的最大尺寸（考虑一些内边距）
            const padding = 20; // 内边距
            const availableWidth = containerWidth - padding;
            const availableHeight = containerHeight - padding;
            
            // 根据容器尺寸和幻灯片宽高比计算最佳缩放
            let scaledWidth = availableWidth;
            let scaledHeight = scaledWidth / aspectRatio;
            
            // 如果高度超出容器，则基于高度重新计算
            if (scaledHeight > availableHeight) {
                scaledHeight = availableHeight;
                scaledWidth = scaledHeight * aspectRatio;
            }
            
            // 计算缩放比例
            const scale = Math.min(
                scaledWidth / slideContainer.offsetWidth,
                scaledHeight / slideContainer.offsetHeight
            );
            
            // 应用缩放，同时保持居中
            slideContainer.style.transform = `scale(${scale})`;
            slideContainer.style.transformOrigin = 'center';
            slideContainer.style.margin = 'auto';
        }
        
        // 切换幻灯片宽高比
        function toggleAspectRatio() {
            const slidePreview = document.getElementById('currentSlide');
            if (slidePreview) {
                // 切换 widescreen 类
                slidePreview.classList.toggle('widescreen');
                
                // 更新按钮文本
                const aspectRatioBtn = document.getElementById('aspectRatioBtn');
                if (aspectRatioBtn) {
                    if (slidePreview.classList.contains('widescreen')) {
                        aspectRatioBtn.innerHTML = '<i class="fas fa-compress-alt"></i> 切换至4:3';
                    } else {
                        aspectRatioBtn.innerHTML = '<i class="fas fa-expand-alt"></i> 切换至16:9';
                    }
                }
                
                // 调整缩放以适应新宽高比
                setTimeout(adjustSlideScale, 100);
            }
        }
        
        // 隐藏状态信息
        function hideStatus() {
            document.getElementById('statusIndicator').style.display = 'none';
        }
    </script>
</body>
</html>
    '''
    return render_template_string(html_content)

# 新增API接口：文件上传
@app.route('/api/upload', methods=['POST'])
def upload_file():
    try:
        if 'file' not in request.files:
            return jsonify({'error': '没有文件'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': '没有选择文件'}), 400
        
        # 检查文件大小
        import os  # 在使用前导入
        file.seek(0, os.SEEK_END)  # 移动到文件末尾
        file_length = file.tell()  # 获取文件大小
        file.seek(0)  # 重置文件指针到开头
        
        # 限制单个文件最大50MB
        max_size = 50 * 1024 * 1024  # 50MB
        if file_length > max_size:
            return jsonify({'error': f'文件过大，最大支持50MB，当前文件大小: {file_length / (1024*1024):.2f}MB'}), 400
        
        # 获取文件扩展名
        _, ext = os.path.splitext(file.filename)
        ext = ext.lower()
        
        # 验证文件类型
        allowed_extensions = ['.txt', '.pdf', '.docx', '.doc', '.pptx', '.ppt', '.jpg', '.jpeg', '.png', '.gif', '.webp']
        if ext not in allowed_extensions:
            return jsonify({'error': f'不支持的文件类型: {ext}，支持的类型: {allowed_extensions}'}), 400
        
        # 生成唯一ID
        file_id = str(uuid.uuid4())
        
        # 保存上传的文件到临时位置
        temp_filename = os.path.join(tempfile.gettempdir(), f"{file_id}{ext}")
        file.save(temp_filename)
        
        # 解析文件内容
        content = parse_file_content(temp_filename, ext)
        
        # 保存文件信息
        uploaded_files_store[file_id] = {
            'id': file_id,
            'name': file.filename,
            'size': file_length,
            'uploaded_at': datetime.now().isoformat(),
            'extension': ext,
            'content': content,
            'temp_path': temp_filename
        }
        
        # 添加到上传历史记录
        try:
            from upload_history import add_upload_record
            add_upload_record(file.filename, temp_filename, file_length, ext.lstrip('.'))
        except ImportError:
            # 如果历史记录模块不可用，不影响主要功能
            pass
        
        # 清理旧文件，防止磁盘空间耗尽
        cleanup_old_temp_files()
        
        return jsonify({
            'success': True, 
            'file_id': file_id, 
            'content': content,
            'file_info': {
                'name': file.filename,
                'size': file_length,
                'extension': ext
            }
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def parse_file_content(filepath, ext):
    """解析不同格式的文件内容"""
    # 首先验证文件格式
    from file_import_diagnostics import validate_file_format, log_file_import_error
    is_valid, validation_msg = validate_file_format(filepath, ext)
    if not is_valid:
        log_file_import_error(filepath, ext, ValueError(f"Invalid file format: {validation_msg}"))
        return {
            'type': ext.replace('.', ''),
            'error': f'文件格式无效: {validation_msg}',
            'content': '',
            'char_count': 0
        }
    
    if ext in ['.pptx', '.ppt']:
        return parse_pptx_file(filepath)
    elif ext in ['.pdf']:
        return parse_pdf_file(filepath)
    elif ext in ['.docx', '.doc']:
        return parse_docx_file(filepath)
    elif ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
        # 处理图片文件
        try:
            import base64
            with open(filepath, 'rb') as img_file:
                img_data = img_file.read()
                img_base64 = base64.b64encode(img_data).decode('utf-8')
                
                # 获取图片尺寸信息
                from PIL import Image
                img = Image.open(filepath)
                width, height = img.size
                
                return {
                    'type': 'image',
                    'format': ext[1:],  # 去掉点号
                    'base64_data': img_base64,
                    'width': width,
                    'height': height,
                    'size_bytes': len(img_data),
                    'content': f'data:image/{ext[1:]};base64,{img_base64}'
                }
        except Exception as e:
            log_file_import_error(filepath, ext, e)
            return {
                'type': 'image',
                'error': f'无法解析图片文件: {str(e)}',
                'content': ''
            }
    else:
        # 默认作为文本文件处理，读取完整内容
        encodings = ['utf-8', 'gbk', 'gb2312', 'latin1', 'cp1252', 'utf-16']
        
        for encoding in encodings:
            try:
                with open(filepath, 'r', encoding=encoding, errors='ignore') as f:
                    content = f.read()
                    return {
                        'type': 'text',
                        'content': content,
                        'char_count': len(content),
                        'line_count': len(content.splitlines()),
                        'encoding_used': encoding
                    }
            except Exception as e:
                continue  # 尝试下一个编码
        
        # 如果所有编码都失败，尝试二进制模式
        try:
            with open(filepath, 'rb') as f:
                binary_content = f.read()
                # 尝试解码为字符串
                try:
                    content = binary_content.decode('utf-8', errors='ignore')
                except:
                    content = binary_content.decode('latin1', errors='ignore')  # latin1可以解码任何字节
                
                return {
                    'type': 'text',
                    'content': content,
                    'char_count': len(content),
                    'line_count': len(content.splitlines()),
                    'encoding_used': 'binary_fallback'
                }
        except Exception as e:
            log_file_import_error(filepath, ext, e)
            return {
                'type': 'text',
                'error': f'无法读取文件，所有编码尝试均失败: {str(e)}',
                'content': '',
                'char_count': 0
            }

def parse_pptx_file(filepath):
    """解析PPTX文件内容 - 使用增强渲染器和回退策略，包含文件验证和修复"""
    from file_import_diagnostics import log_file_import_error
    import os
    import tempfile
    import base64
    
    # 首先验证和修复PPTX文件
    try:
        from ppt_validator import diagnose_ppt_file, repair_pptx_file
        from pptx_repair_tool import comprehensive_pptx_repair
        from relationship_path_fixer import fix_relationship_paths
        from enhanced_image_handler import enhanced_pptx_parser_with_recovery
        
        diagnosis = diagnose_ppt_file(filepath)
        
        if not diagnosis.get('file_exists', False):
            return {'type': 'powerpoint', 'error': '文件不存在', 'content': '文件不存在'}
        
        # 检查文件结构是否有效
        if not diagnosis.get('structure_validation', {}).get('valid', False) or diagnosis.get('issues', []):
            print("检测到PPTX文件存在问题，开始修复...")
            
            # 尝试综合修复
            repair_result = comprehensive_pptx_repair(filepath)
            if repair_result.get('overall_success', False):
                print(f"PPTX文件修复成功: {repair_result.get('message', '未知')}")
            else:
                # 如果综合修复失败，尝试基本修复
                success, repair_msg = repair_pptx_file(filepath, backup=True)
                if success:
                    print(f"基本修复成功: {repair_msg}")
                else:
                    print(f"文件修复失败: {repair_msg}")
            
            # 再次尝试修复关系路径
            path_fix_success, path_fix_msg = fix_relationship_paths(filepath)
            if path_fix_success:
                print(f"关系路径修复成功: {path_fix_msg}")
            else:
                print(f"关系路径修复失败: {path_fix_msg}")
    
    except ImportError as e:
        # 如果验证模块不可用，跳过验证步骤
        print(f"警告: 修复模块不可用，跳过文件验证步骤: {e}")
    
    # 首先尝试使用增强的图片处理解析器
    try:
        result = enhanced_pptx_parser_with_recovery(filepath)
        # 如果解析成功且有内容，返回结果
        if result.get('type') == 'powerpoint' and (result.get('slides') or result.get('error')):
            if not result.get('error'):
                return result
            else:
                print(f"增强解析器遇到问题: {result.get('error')}，尝试其他方法...")
    except Exception as e:
        print(f"增强解析器失败: {e}，尝试其他方法...")
    
    # 导入性能和回退管理器
    try:
        from performance_fallback_manager import create_default_fallback_manager
        fallback_manager = create_default_fallback_manager()
        
        # 定义主解析函数
        def primary_parse_func(filepath, ext=None):
            from ppt_renderer import parse_pptx_with_enhanced_rendering
            return parse_pptx_with_enhanced_rendering(filepath)
        
        # 执行带回退的解析
        return fallback_manager.execute_with_fallback(
            primary_parse_func,
            'basic_ppt_parse',
            filepath=filepath
        )
    except ImportError:
        # 如果回退管理器不可用，使用之前的逻辑
        try:
            # 导入增强的PPTX渲染器
            from ppt_renderer import parse_pptx_with_enhanced_rendering
            return parse_pptx_with_enhanced_rendering(filepath)
        except ImportError:
            # 如果增强渲染器不可用，回退到原始解析方法
            try:
                from pptx import Presentation
                from pptx.enum.shapes import MSO_SHAPE_TYPE
                from pptx.enum.dml import MSO_THEME_COLOR
                
                # 额外的安全检查：验证文件是否真的可以被python-pptx处理
                try:
                    prs = Presentation(filepath)
                except Exception as e:
                    # 如果文件无法被Presentation打开，尝试修复
                    try:
                        from ppt_validator import repair_pptx_file
                        success, repair_msg = repair_pptx_file(filepath, backup=True)
                        if success:
                            print(f"修复成功，重新尝试解析: {repair_msg}")
                            prs = Presentation(filepath)  # 重新尝试
                        else:
                            print(f"修复失败，使用备用方法: {repair_msg}")
                            # 尝试使用更宽松的方法
                            raise e
                    except ImportError:
                        print("验证模块不可用，无法修复文件")
                        raise e
                
                slides = []
                full_content = ""
                skipped_slides = []
                
                for i, slide in enumerate(prs.slides):
                    try:
                        slide_content = {
                            'slide_number': i + 1,
                            'title': '',
                            'content': [],
                            'images': [],  # 存储图片信息
                            'full_text': ''  # 包含所有文本的字段
                        }
                        
                        slide_texts = []
                        
                        for shape in slide.shapes:
                            try:
                                # 处理文本内容
                                if hasattr(shape, "text") and shape.text:
                                    text = shape.text.strip()
                                    if text:
                                        if not slide_content['title']:
                                            slide_content['title'] = text
                                        else:
                                            slide_content['content'].append(text)
                                        slide_texts.append(text)
                                
                                # 处理图片内容 - 使用更安全的图片提取方法
                                elif getattr(shape, 'shape_type', None) == MSO_SHAPE_TYPE.PICTURE:
                                    try:
                                        if hasattr(shape, "image") and shape.image:
                                            # 获取图片数据
                                            image_blob = shape.image.blob
                                            image_ext = shape.image.ext or 'jpg'
                                            
                                            # 转换为base64
                                            image_base64 = base64.b64encode(image_blob).decode('utf-8')
                                            
                                            # 添加图片信息到幻灯片
                                            slide_content['images'].append({
                                                'type': 'embedded_image',
                                                'format': image_ext,
                                                'base64_data': image_base64,
                                                'width': getattr(shape, 'width', None),
                                                'height': getattr(shape, 'height', None),
                                                'left': getattr(shape, 'left', None),
                                                'top': getattr(shape, 'top', None)
                                            })
                                            
                                            # 将图片作为HTML标签添加到内容中
                                            slide_content['content'].append(
                                                f'<img src="data:image/{image_ext};base64,{image_base64}" '
                                                f'style="max-width:100%; height:auto;" '
                                                f'alt="Embedded Image"/>'
                                            )
                                    except Exception as img_error:
                                        print(f"处理图片时出错: {img_error}")
                                        # 添加图片占位符而不是跳过
                                        slide_content['content'].append('[图片占位符]')
                                
                                # 处理其他可能的媒体形状
                                elif getattr(shape, 'shape_type', None) in [6, 12, 14]:  # OLE_OBJECT, MEDIA, VIDEO 等
                                    # 对于OLE对象等，添加占位符信息
                                    slide_content['content'].append(f'[嵌入对象: 类型 {getattr(shape, "shape_type", "unknown")}]')
                                    
                            except Exception as shape_error:
                                # 跳过有问题的形状，但记录错误
                                print(f"处理形状时出错 (幻灯片 {i+1}): {shape_error}")
                                continue
                        
                        # 合并此幻灯片的所有文本
                        slide_content['full_text'] = '\n'.join(slide_texts)
                        full_content += slide_content['full_text'] + '\n'
                        
                        if slide_content['title'] or slide_content['content'] or slide_content['images']:
                            slides.append(slide_content)
                    except Exception as slide_error:
                        # 记录跳过的幻灯片
                        skipped_slides.append(i+1)
                        print(f"跳过幻灯片 {i+1}: {slide_error}")
                        continue
                
                result = {
                    'type': 'powerpoint',
                    'slides': slides,
                    'total_slides': len(slides),
                    'content': full_content,  # 完整内容
                    'char_count': len(full_content)
                }
                
                if skipped_slides:
                    result['warning'] = f"第{','.join(map(str, skipped_slides))}张幻灯片因损坏已跳过"
                
                return result
            except Exception as e:
                # 如果常规方法失败，尝试从文件直接提取图片
                try:
                    from enhanced_image_handler import enhanced_pptx_parser_with_recovery
                    result = enhanced_pptx_parser_with_recovery(filepath)
                    return result
                except Exception as final_e:
                    log_file_import_error(filepath, '.pptx', final_e)
                    return {'type': 'powerpoint', 'error': str(final_e), 'content': f'无法解析PPT文件: {str(final_e)}'}

def parse_pdf_file(filepath):
    """解析PDF文件内容"""
    from file_import_diagnostics import log_file_import_error
    
    try:
        import PyPDF2
        with open(filepath, 'rb') as pdf_file:
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            total_pages = len(pdf_reader.pages)
            
            # 提取所有页面的内容
            content = ""
            skipped_pages = []
            
            for i in range(total_pages):
                try:
                    page = pdf_reader.pages[i]
                    page_text = page.extract_text()
                    content += page_text + "\n---PAGE BREAK---\n"
                except Exception as page_error:
                    # 记录跳过的页面
                    skipped_pages.append(i+1)
                    content += f"[第{i+1}页因损坏已跳过: {str(page_error)}]\n---PAGE BREAK---\n"
                    continue
            
            result = {
                'type': 'pdf',
                'total_pages': total_pages,
                'content': content,
                'char_count': len(content),
                'has_content': total_pages > 0
            }
            
            if skipped_pages:
                result['warning'] = f"第{','.join(map(str, skipped_pages))}页因损坏已跳过"
            
            return result
    except Exception as e:
        log_file_import_error(filepath, '.pdf', e)
        return {'type': 'pdf', 'error': str(e), 'content': f'无法解析PDF文件: {str(e)}'}

def parse_docx_file(filepath):
    """解析DOCX文件内容"""
    from file_import_diagnostics import log_file_import_error
    
    try:
        from docx import Document
        doc = Document(filepath)
        
        paragraphs = []
        skipped_paragraphs = []
        
        for i, para in enumerate(doc.paragraphs):
            try:
                if para.text.strip():
                    paragraphs.append(para.text.strip())
            except Exception as para_error:
                # 记录跳过的段落
                skipped_paragraphs.append(i+1)
                continue
        
        # 提取表格内容
        tables_content = []
        skipped_tables = []
        
        for j, table in enumerate(doc.tables):
            try:
                table_data = []
                for row in table.rows:
                    row_data = []
                    for cell in row.cells:
                        try:
                            row_data.append(cell.text.strip())
                        except Exception as cell_error:
                            row_data.append("")  # 空白单元格
                    table_data.append(row_data)
                if table_data:
                    tables_content.append(table_data)
            except Exception as table_error:
                # 记录跳过的表格
                skipped_tables.append(j+1)
                continue
        
        # 合并所有内容
        full_content = '\n'.join(paragraphs)
        
        result = {
            'type': 'word',
            'paragraphs': paragraphs,  # 不再限制数量
            'tables_count': len(tables_content),
            'total_chars': sum(len(p) for p in paragraphs),
            'content': full_content,  # 完整内容
            'char_count': len(full_content)
        }
        
        warnings = []
        if skipped_paragraphs:
            warnings.append(f"第{','.join(map(str, skipped_paragraphs))}段因损坏已跳过")
        if skipped_tables:
            warnings.append(f"第{','.join(map(str, skipped_tables))}个表格因损坏已跳过")
        
        if warnings:
            result['warning'] = "，".join(warnings)
        
        return result
    except Exception as e:
        log_file_import_error(filepath, '.docx', e)
        return {'type': 'word', 'error': str(e), 'content': f'无法解析Word文件: {str(e)}'}

# 新增API接口：获取最近上传的文件
@app.route('/api/recent-files')
def get_recent_files():
    all_files = []

    # 添加当前会话中的上传文件
    session_files = list(uploaded_files_store.values())
    all_files.extend(session_files)

    try:
        # 从上传历史记录模块加载历史文件
        from upload_history import get_recent_uploads
        history_files = get_recent_uploads(50)  # 获取最多50条历史记录

        # 转换历史记录格式以匹配uploaded_files_store格式
        for hist_file in history_files:
            # 为避免重复，检查是否已存在于当前会话文件中
            hist_filename = hist_file.get('filename', '')
            hist_upload_time = hist_file.get('upload_time', '')

            # 检查是否已存在于当前会话文件中（基于文件名和上传时间）
            exists_in_session = False
            for sess_file in session_files:
                if (sess_file.get('name') == hist_filename and
                    sess_file.get('uploaded_at') == hist_upload_time):
                    exists_in_session = True
                    break

            if not exists_in_session:
                # 从历史记录中提取扩展名
                filename = hist_file.get('filename', 'Unknown')
                name, ext = os.path.splitext(filename)

                converted_file = {
                    'id': str(hist_file.get('id', '')),
                    'name': hist_file.get('filename', 'Unknown'),
                    'size': hist_file.get('file_size', 0),
                    'uploaded_at': hist_file.get('upload_time', ''),
                    'extension': ext,
                    'content': {'type': hist_file.get('file_type', 'unknown'), 'content': 'Historical file content'},
                    'temp_path': hist_file.get('filepath', '')
                }
                all_files.append(converted_file)

    except ImportError:
        print("上传历史模块不可用")
    except Exception as e:
        print(f"加载上传历史记录时出错: {e}")

    # 按上传时间排序，最新的在前
    all_files.sort(key=lambda x: x.get('uploaded_at', ''), reverse=True)

    # 返回前20个
    return jsonify(all_files[:20])

# 新增API接口：获取上传历史记录
@app.route('/api/upload-history')
def get_upload_history():
    try:
        from upload_history import get_recent_uploads
        history = get_recent_uploads(20)  # 获取最近20条记录
        return jsonify(history)
    except ImportError:
        # 如果历史记录模块不可用，返回当前上传的文件
        recent_files = list(uploaded_files_store.values())
        recent_files.sort(key=lambda x: x['uploaded_at'], reverse=True)
        return jsonify(recent_files)

from flask import send_from_directory

# 静态文件服务：提供assets目录下的文件
@app.route('/assets/<path:filename>')
def assets(filename):
    return send_from_directory('assets', filename)

# 新增API接口：加载上传的文件
@app.route('/api/load-file/<file_id>')
def load_uploaded_file(file_id):
    if file_id not in uploaded_files_store:
        return jsonify({'error': '文件不存在'}), 404

    file_info = uploaded_files_store[file_id]
    parsed_content = file_info['content']
    file_ext = file_info['extension'].lower()

    # 对于docx和pdf文件，不转换为幻灯片格式，而是返回文档格式
    if file_ext in ['.docx', '.doc', '.pdf']:
        # 返回文档内容而不是幻灯片
        content = {
            'title': file_info['name'],
            'type': 'document',  # 标记为文档类型
            'document_type': parsed_content.get('type', 'unknown'),
            'content': parsed_content.get('content', ''),
            'char_count': parsed_content.get('char_count', 0),
            'total_pages': parsed_content.get('total_pages', 1),  # PDF的页数
            'paragraphs': parsed_content.get('paragraphs', []),  # Word的段落
            'source_file': file_info
        }
    else:
        # 其他文件类型（如PPTX）仍转换为幻灯片格式
        slides = convert_to_slides(parsed_content, file_info['extension'])

        content = {
            'title': file_info['name'],
            'type': 'presentation',  # 标记为演示文稿类型
            'slides': slides,
            'source_file': file_info
        }

    return jsonify({'success': True, 'content': content})

def cleanup_old_temp_files():
    """清理旧的临时文件，防止磁盘空间耗尽"""
    import time
    import os
    from pathlib import Path
    
    # 获取临时目录
    temp_dir = Path(tempfile.gettempdir())
    
    # 查找所有临时文件
    current_time = time.time()
    cutoff_time = current_time - (24 * 3600)  # 24小时前
    
    for file_path in temp_dir.glob("*"):
        try:
            if file_path.is_file() and file_path.suffix in ['.tmp', '.txt', '.pdf', '.docx', '.doc', '.pptx', '.ppt']:
                # 检查文件修改时间
                if file_path.stat().st_mtime < cutoff_time:
                    # 尝试删除文件，如果失败则跳过（文件可能正在被使用）
                    try:
                        file_path.unlink()  # 删除文件
                    except PermissionError:
                        # 文件正在被使用，跳过
                        continue
                    except OSError:
                        # 其他操作系统错误，跳过
                        continue
        except Exception as e:
            # 忽略文件不存在等错误
            continue


def monitor_memory_usage():
    """监控内存使用情况"""
    try:
        import psutil
        import os
        process = psutil.Process(os.getpid())
        memory_info = process.memory_info()
        memory_mb = memory_info.rss / 1024 / 1024  # 转换为MB
        return memory_mb
    except ImportError:
        # 如果psutil不可用，返回估算值
        import gc
        return len(gc.get_objects()) * 0.01  # 粗略估算


def convert_to_slides(content, file_ext):
    """将解析的文件内容转换为幻灯片格式"""
    if content.get('type') == 'powerpoint':
        # 检查是否有错误信息
        if 'error' in content:
            return [{
                'title': f"PPT解析错误",
                'content': f"PPT文件解析失败: {content['error']}"
            }]
        # PPTX文件已有幻灯片结构
        if 'slides' in content:
            result_slides = []
            for i, slide in enumerate(content['slides']):
                # 构建幻灯片内容，包含文本和图片
                slide_content_parts = []

                # 添加文本内容
                if 'content' in slide:
                    for content_part in slide['content']:
                        # 如果是图片HTML标签，直接添加；否则转义HTML
                        if content_part.startswith('<img'):
                            slide_content_parts.append(content_part)
                        else:
                            # 简单转义HTML特殊字符
                            escaped_content = content_part.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                            slide_content_parts.append(escaped_content)

                # 添加嵌入的图片
                if 'images' in slide and slide['images']:
                    for img in slide['images']:
                        if img.get('type') == 'embedded_image' and 'base64_data' in img:
                            img_tag = f'<img src="data:image/{img["format"]};base64,{img["base64_data"]}" ' \
                                     f'style="max-width: 100%; height: auto;" alt="Embedded Slide Image"/>'
                            slide_content_parts.append(img_tag)

                result_slides.append({
                    'title': slide.get('title', f'幻灯片 {slide.get("slide_number", i+1)}'),
                    'content': '<br>'.join(slide_content_parts)
                })

            return result_slides
    
    elif content.get('type') == 'pdf':
        # 检查是否有错误信息
        if 'error' in content:
            return [{
                'title': f"PDF解析错误",
                'content': f"PDF文件解析失败: {content['error']}"
            }]
        # PDF文件按页面转换为幻灯片
        if 'content' in content:  # 使用完整内容而不是预览
            # 将PDF内容按页面分割成多个"幻灯片"
            pages = content['content'].split('---PAGE BREAK---')
            return [{
                'title': f'PDF页面 {i+1}',
                'content': page.replace('\n', '<br>') if page.strip() else '空白页面'
            } for i, page in enumerate(pages) if page.strip()]
    
    elif content.get('type') == 'word':
        # Word文档按段落转换为幻灯片
        if 'paragraphs' in content and content['paragraphs']:  # 检查paragraphs存在且非空
            paragraphs = content['paragraphs']
            # 每5个段落组成一张幻灯片
            slides = []
            for i in range(0, len(paragraphs), 5):
                chunk = paragraphs[i:i+5]
                slides.append({
                    'title': f'文档段落 {i//5 + 1}',
                    'content': '<br>'.join(chunk)
                })
            return slides
        elif 'error' in content:  # 如果有错误信息，显示错误
            return [{
                'title': f"文档解析错误",
                'content': f"文档解析失败: {content['error']}"
            }]
        elif 'content' in content and content['content']:  # 如果没有段落但有内容
            # 将内容按换行符分割
            lines = content['content'].split('\n')
            # 每10行组成一张幻灯片
            slides = []
            for i in range(0, len(lines), 10):
                chunk = lines[i:i+10]
                slides.append({
                    'title': f'文档内容 {i//10 + 1}',
                    'content': '<br>'.join(chunk)
                })
            return slides
    
    elif content.get('type') == 'image':
        # 检查是否有错误信息
        if 'error' in content:
            return [{
                'title': f"图片解析错误",
                'content': f"图片文件解析失败: {content['error']}"
            }]
        # 图片文件转换为幻灯片
        if 'content' in content:
            return [{
                'title': f'图片: {file_ext}',
                'content': f'<img src="{content["content"]}" alt="Uploaded image" style="max-width: 100%; height: auto;"/>'
            }]
    
    elif content.get('type') == 'text':
        # 检查是否有错误信息
        if 'error' in content:
            return [{
                'title': f"文本文件解析错误",
                'content': f"文本文件解析失败: {content['error']}"
            }]
        # 文本文件按行或段落转换为幻灯片
        if 'content' in content:
            lines = content['content'].split('\n')
            # 每10行组成一张幻灯片
            slides = []
            for i in range(0, len(lines), 10):
                chunk = lines[i:i+10]
                slides.append({
                    'title': f'文本内容 {i//10 + 1}',
                    'content': '<br>'.join(chunk)
                })
            return slides
    
    # 默认返回一个包含文件名的幻灯片
    return [{
        'title': f"上传的文件: {file_ext}",
        'content': '文件已成功上传并解析，具体内容请查看源文件。'
    }]

# API接口：处理修改意见
@app.route('/api/modify', methods=['POST'])
def modify_opinion():
    try:
        data = request.json
        opinion = data.get('opinion', '')
        current_instruction = data.get('current_instruction', {})
        target_element = data.get('target_element', 'slide')
        input_method = data.get('input_method', 'text')
        
        if not opinion:
            return jsonify({'error': '缺少修改意见'}), 400
        
        # 创建修改记录
        modification_record = {
            'timestamp': datetime.now().isoformat(),
            'opinion': opinion,
            'target_element': target_element,
            'input_method': input_method,
            'previous_instruction': current_instruction.copy()
        }
        
        # 根据USE_MOCK配置决定是否使用模拟数据
        if USE_MOCK:
            # 模拟大模型处理修改意见的过程
            new_instruction = mock_modify_instruction(opinion, current_instruction)
        else:
            # 调用大模型API处理修改意见
            new_instruction = process_modify_opinion_with_ai(opinion, current_instruction)
        
        # 更新指令并保存版本记录
        new_instruction['last_modified'] = datetime.now().isoformat()
        modification_record['new_instruction'] = new_instruction
        
        # 保存到版本历史
        version_id = str(uuid.uuid4())
        if 'modification_history' not in version_history:
            version_history['modification_history'] = []
        version_history['modification_history'].append(modification_record)
        
        return jsonify({'new_instruction': new_instruction, 'version_id': version_id})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# API接口：获取版本历史
@app.route('/api/version-history')
def get_version_history():
    history = version_history.get('modification_history', [])
    # 返回最近的版本记录
    return jsonify(history[-10:])  # 只返回最近10条记录

# API接口：保存当前编辑
@app.route('/api/save-edits', methods=['POST'])
def save_current_edits():
    try:
        data = request.json
        content = data.get('content', {})
        instruction = data.get('instruction', {})
        
        # 生成编辑ID
        edit_id = str(uuid.uuid4())
        
        # 保存当前编辑
        current_edits[edit_id] = {
            'content': content,
            'instruction': instruction,
            'saved_at': datetime.now().isoformat(),
            'edit_id': edit_id
        }
        
        # 同时保存到版本历史
        save_to_version_history(edit_id, content, instruction)
        
        return jsonify({'success': True, 'edit_id': edit_id})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# API接口：保存PPT内容修改
@app.route('/api/save-ppt-content', methods=['POST'])
def save_ppt_content():
    try:
        data = request.json
        slide_index = data.get('slide_index', 0)
        title = data.get('title', '')
        content = data.get('content', '')
        
        # 更新当前内容对象
        if currentContent and 'slides' in currentContent and slide_index < len(currentContent['slides']):
            currentContent['slides'][slide_index]['title'] = title
            currentContent['slides'][slide_index]['content'] = content
        
        # 保存状态到撤销栈
        save_state_to_undo_stack(title, content)
        
        return jsonify({'success': True, 'message': 'PPT内容已保存'})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def save_state_to_undo_stack(title, content):
    """保存状态到撤销栈"""
    # 这里可以实现状态保存逻辑
    pass

def save_to_version_history(edit_id, content, instruction):
    """保存到版本历史"""
    if 'edits_history' not in version_history:
        version_history['edits_history'] = []
    
    version_history['edits_history'].append({
        'edit_id': edit_id,
        'content': content,
        'instruction': instruction,
        'saved_at': datetime.now().isoformat()
    })

# API接口：恢复到特定版本
@app.route('/api/restore-version/<edit_id>')
def restore_version(edit_id):
    if edit_id in current_edits:
        edit_data = current_edits[edit_id]
        return jsonify({
            'success': True,
            'content': edit_data['content'],
            'instruction': edit_data['instruction']
        })
    else:
        return jsonify({'error': '版本不存在'}), 404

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
            'pdf': 'application/pdf',
            'png': 'image/png',
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'gif': 'image/gif',
            'mp4': 'video/mp4',
            'avi': 'video/x-msvideo',
            'mov': 'video/quicktime'
        }
        
        download_names = {
            'pptx': '课件.pptx',
            'docx': '教案.docx',
            'html': '课件.html',
            'pdf': '课件.pdf',
            'png': '课件截图.png',
            'jpg': '课件截图.jpg',
            'jpeg': '课件截图.jpg',
            'gif': '课件动图.gif',
            'mp4': '课件演示.mp4',
            'avi': '课件演示.avi',
            'mov': '课件演示.mov'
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

# API接口：导出为不同格式
@app.route('/api/export', methods=['POST'])
def export_content():
    try:
        data = request.json
        content = data.get('content', {})
        export_format = data.get('format', 'pdf')
        slide_index = data.get('slide_index', None)  # 如果指定，则只导出特定幻灯片
        
        # 生成导出文件
        file_path = generate_export_file(content, export_format, slide_index)
        
        # 保存到临时存储
        file_id = str(uuid.uuid4())
        mock_data_store[file_id] = {
            'path': file_path,
            'format': export_format,
            'created_at': datetime.now().isoformat(),
            'content': content
        }
        
        return jsonify({'success': True, 'file_id': file_id})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def generate_export_file(content, export_format, slide_index=None):
    """生成指定格式的导出文件"""
    import os
    from datetime import datetime
    
    # 创建临时文件
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=f'.{export_format}')
    temp_file.close()  # 先关闭，后面再写入
    
    if export_format in ['png', 'jpg', 'jpeg', 'gif']:
        # 生成图片格式 - 这里我们创建一个简单的HTML转图片的模拟
        generate_image_from_content(content, temp_file.name, export_format, slide_index)
    elif export_format in ['mp4', 'avi', 'mov']:
        # 生成视频格式 - 模拟创建一个简单的视频文件
        generate_video_from_content(content, temp_file.name, export_format)
    else:
        # 使用现有的文件生成方法
        instruction = content.get('instruction', {})
        temp_path = generate_mock_file(instruction, export_format)
        # 移动到指定路径
        import shutil
        shutil.move(temp_path, temp_file.name)
        return temp_file.name
    
    return temp_file.name

def generate_image_from_content(content, file_path, img_format, slide_index=None):
    """从内容生成图片"""
    try:
        # 使用Pillow生成简单的图像
        from PIL import Image, ImageDraw, ImageFont
        import io
        
        # 创建一个白色背景的图像
        width, height = 1024, 768
        image = Image.new('RGB', (width, height), 'white')
        draw = ImageDraw.Draw(image)
        
        # 尝试加载字体（如果没有则使用默认字体）
        try:
            # 在Windows系统上常见的字体路径
            import platform
            if platform.system() == 'Windows':
                font = ImageFont.truetype("arial.ttf", 24)
                title_font = ImageFont.truetype("arial.ttf", 36)
            else:
                font = ImageFont.load_default()
                title_font = ImageFont.load_default()
        except:
            font = ImageFont.load_default()
            title_font = ImageFont.load_default()
        
        # 绘制标题
        title = content.get('title', '课件标题')
        bbox = draw.textbbox((0, 0), title, font=title_font)
        title_width = bbox[2] - bbox[0]
        draw.text(((width - title_width) // 2, 50), title, fill='black', font=title_font)
        
        # 绘制内容
        y_offset = 120
        slides = content.get('slides', [])
        
        # 如果指定了特定幻灯片，则只绘制那一张
        if slide_index is not None and 0 <= slide_index < len(slides):
            slides = [slides[slide_index]]
        
        for i, slide in enumerate(slides):
            if y_offset > height - 100:
                break  # 防止内容超出图像边界
                
            # 绘制幻灯片标题
            slide_title = slide.get('title', f'幻灯片 {i+1}')
            draw.text((50, y_offset), slide_title, fill='blue', font=title_font)
            y_offset += 50
            
            # 绘制幻灯片内容
            slide_content = slide.get('content', '')
            # 简单的文本换行处理
            lines = slide_content.split('<br>') if '<br>' in slide_content else [slide_content]
            for line in lines:
                if y_offset > height - 50:
                    # 如果空间不够，创建新图像或截断内容
                    break
                draw.text((50, y_offset), line[:50], fill='black', font=font)  # 限制每行字符数
                y_offset += 30
        
        # 保存图像
        image.save(file_path, format=img_format.upper())
        
    except Exception as e:
        print(f"生成图片时出错: {str(e)}")
        # 如果Pillow不可用或出错，创建一个空文件
        with open(file_path, 'wb') as f:
            f.write(b'')  # 创建空文件作为占位符

def generate_video_from_content(content, file_path, video_format):
    """从内容生成视频 - 模拟实现"""
    # 由于视频生成比较复杂，这里创建一个空文件作为占位符
    # 在实际实现中，可以使用moviepy或其他视频处理库
    with open(file_path, 'wb') as f:
        # 创建一个简单的二进制文件作为占位符
        f.write(b'PK\x03\x04')  # ZIP文件头，作为占位符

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
    """调用任务3的真实API，带有重试机制和错误处理"""
    import time
    max_retries = 3
    retry_delay = 1  # 秒
    
    for attempt in range(max_retries):
        try:
            response = requests.post(
                TASK3_API_URL,
                json={'instruction': instruction},
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 400:
                # 如果是客户端错误，不重试
                return {'error': f'API调用失败，状态码: {response.status_code}', 'details': response.text}
            else:
                # 其他错误，准备重试
                if attempt < max_retries - 1:
                    print(f"API调用失败，状态码: {response.status_code}，{retry_delay}秒后重试... (尝试 {attempt + 1}/{max_retries})")
                    time.sleep(retry_delay)
                    retry_delay *= 2  # 指数退避
                else:
                    return {'error': f'API调用失败，状态码: {response.status_code}'}
        except requests.exceptions.ConnectionError as e:
            # 连接错误，可能是服务未运行
            if attempt < max_retries - 1:
                print(f"连接API服务失败: {str(e)}，{retry_delay}秒后重试... (尝试 {attempt + 1}/{max_retries})")
                time.sleep(retry_delay)
                retry_delay *= 2  # 指数退避
            else:
                return {
                    'error': f'无法连接到API服务，请确保Task3服务正在运行在 {TASK3_API_URL}',
                    'details': f'连接错误: {str(e)}',
                    'suggestion': '请启动Task3 API服务 (端口5003) 或检查网络连接'
                }
        except requests.exceptions.Timeout as e:
            # 超时错误
            if attempt < max_retries - 1:
                print(f"API请求超时: {str(e)}，{retry_delay}秒后重试... (尝试 {attempt + 1}/{max_retries})")
                time.sleep(retry_delay)
                retry_delay *= 2  # 指数退避
            else:
                return {'error': f'API请求超时: {str(e)}'}
        except Exception as e:
            # 其他异常
            return {'error': f'API调用异常: {str(e)}'}
    
    return {'error': '达到最大重试次数，API调用失败'}

# 在生产环境中使用Gunicorn运行时不需要这行
if __name__ == '__main__':
    # 启动时加载历史记录到内存存储中
    try:
        from upload_history import get_recent_uploads
        history_files = get_recent_uploads(50)  # 获取最近50条记录

        # 转换历史记录格式以匹配uploaded_files_store格式
        for hist_file in history_files:
            file_id = hist_file.get('id', str(int(hist_file.get('upload_time', '').replace('-', '').replace(':', '').replace('.', '').replace('T', '')[:17])))[:36]  # 截取前36位作为UUID-like字符串
            converted_file = {
                'id': str(file_id),
                'name': hist_file.get('filename', 'Unknown'),
                'size': hist_file.get('file_size', 0),
                'uploaded_at': hist_file.get('upload_time', ''),
                'extension': '.' + hist_file.get('file_type', ''),
                'content': {'type': hist_file.get('file_type', 'unknown'), 'content': 'Historical file content'},
                'temp_path': hist_file.get('filepath', '')
            }
            # 避免覆盖现有的上传文件
            if str(file_id) not in uploaded_files_store:
                uploaded_files_store[str(file_id)] = converted_file
    except ImportError:
        print("上传历史模块不可用，跳过加载历史记录")
    except Exception as e:
        print(f"加载上传历史记录时出错: {e}")

    app.run(debug=True, host='0.0.0.0', port=5009)  # Changed from 5004 to prevent conflict