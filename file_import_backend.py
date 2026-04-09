#!/usr/bin/env python3
"""
文件导入预览系统后端服务
支持PPT、PPTX、DOCX、PDF文件导入及数学公式渲染
"""

import os
import uuid
import hashlib
from datetime import datetime
from pathlib import Path
import json

from flask import Flask, request, jsonify, send_from_directory, render_template_string
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge
import fitz  # PyMuPDF for PDF processing
import pptx
from docx import Document
from PIL import Image
import mammoth  # For DOCX to HTML conversion


app = Flask(__name__)

# 配置
UPLOAD_FOLDER = 'uploads'
CACHE_FOLDER = 'cache'
MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {'ppt', 'pptx', 'docx', 'pdf'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['CACHE_FOLDER'] = CACHE_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 确保上传目录存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(CACHE_FOLDER, exist_ok=True)


def allowed_file(filename):
    """检查文件扩展名是否被允许"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def generate_file_id(filename):
    """生成唯一的文件ID"""
    return str(uuid.uuid4())


def calculate_file_hash(filepath):
    """计算文件的哈希值，用于缓存"""
    hash_sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_sha256.update(chunk)
    return hash_sha256.hexdigest()


def convert_pdf_to_html(pdf_path):
    """将PDF转换为HTML（包含数学公式）"""
    try:
        doc = fitz.open(pdf_path)
        html_content = "<div class='pdf-content'>"

        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text = page.get_text("html")  # Get text in HTML format

            # Process and add page content
            html_content += f"<div class='pdf-page' data-page='{page_num + 1}'>"
            html_content += f"<h3>Page {page_num + 1}</h3>"
            html_content += text
            html_content += "</div>"

        html_content += "</div>"
        doc.close()

        return html_content
    except Exception as e:
        print(f"Error converting PDF: {str(e)}")
        return f"<p>Error processing PDF: {str(e)}</p>"


def convert_ppt_to_html(ppt_path):
    """将PPT/PPTX转换为HTML（包含数学公式）"""
    try:
        presentation = pptx.Presentation(ppt_path)
        html_content = "<div class='ppt-content'>"

        for slide_num, slide in enumerate(presentation.slides):
            html_content += f"<div class='slide' data-slide='{slide_num + 1}'>"
            html_content += f"<h3>Slide {slide_num + 1}</h3>"

            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    # Process text with potential math formulas
                    text = shape.text
                    # Detect and wrap math formulas
                    import re
                    # Basic pattern for detecting LaTeX math expressions
                    math_pattern = r'(\$\$.*?\$\$|\$.*?\$|\\\[.*?\\\]|\\\(.+?\\\))'
                    parts = re.split(math_pattern, text)

                    processed_text = ""
                    for part in parts:
                        if re.match(math_pattern, part.strip()):
                            # This is a math formula
                            processed_text += f'<div class="math-formula">{part}</div>'
                        else:
                            processed_text += f'<p>{part}</p>'

                    html_content += processed_text

            html_content += "</div>"

        html_content += "</div>"

        return html_content
    except Exception as e:
        print(f"Error converting PPT: {str(e)}")
        return f"<p>Error processing PPT: {str(e)}</p>"


def convert_docx_to_html(docx_path):
    """将DOCX转换为HTML（包含数学公式）"""
    try:
        with open(docx_path, "rb") as docx_file:
            result = mammoth.convert_to_html(docx_file)
            html_content = result.value  # The HTML content

            # Wrap the content appropriately
            full_html = f"<div class='docx-content'>{html_content}</div>"

            return full_html
    except Exception as e:
        print(f"Error converting DOCX: {str(e)}")
        return f"<p>Error processing DOCX: {str(e)}</p>"


@app.route('/')
def index():
    """返回文件导入预览页面"""
    return send_from_directory('.', 'file_import_preview.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    """处理文件上传"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file part'}), 400

        file = request.files['file']

        if file.filename == '':
            return jsonify({'error': 'No selected file'}), 400

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file_ext = filename.rsplit('.', 1)[1].lower()
            unique_filename = f"{generate_file_id(filename)}.{file_ext}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)

            # Save the file
            file.save(filepath)

            # Calculate file hash for caching
            file_hash = calculate_file_hash(filepath)
            cache_path = os.path.join(app.config['CACHE_FOLDER'], f"{file_hash}.html")

            # Convert file to HTML if not already cached
            if not os.path.exists(cache_path):
                if file_ext in ['pdf']:
                    html_content = convert_pdf_to_html(filepath)
                elif file_ext in ['ppt', 'pptx']:
                    html_content = convert_ppt_to_html(filepath)
                elif file_ext == 'docx':
                    html_content = convert_docx_to_html(filepath)
                else:
                    html_content = f"<p>Unsupported file format: {file_ext}</p>"

                # Save to cache
                with open(cache_path, 'w', encoding='utf-8') as f:
                    f.write(html_content)
            else:
                # Load from cache
                with open(cache_path, 'r', encoding='utf-8') as f:
                    html_content = f.read()

            return jsonify({
                'success': True,
                'filename': filename,
                'unique_filename': unique_filename,
                'file_size': os.path.getsize(filepath),
                'file_type': file_ext,
                'upload_time': datetime.now().isoformat(),
                'preview_url': f'/preview/{unique_filename}',
                'cached': os.path.exists(cache_path)
            })
        else:
            return jsonify({'error': 'File type not allowed'}), 400

    except RequestEntityTooLarge:
        return jsonify({'error': 'File too large, maximum size is 50MB'}), 413
    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.route('/preview/<filename>')
def preview_file(filename):
    """预览已上传的文件"""
    try:
        # Validate filename to prevent path traversal
        if '..' in filename or filename.startswith('/'):
            return jsonify({'error': 'Invalid filename'}), 400

        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)

        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404

        # Determine file extension
        file_ext = filename.rsplit('.', 1)[1].lower()

        # Calculate hash and check cache
        file_hash = calculate_file_hash(file_path)
        cache_path = os.path.join(app.config['CACHE_FOLDER'], f"{file_hash}.html")

        if os.path.exists(cache_path):
            with open(cache_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
        else:
            # Convert if not cached
            if file_ext in ['pdf']:
                html_content = convert_pdf_to_html(file_path)
            elif file_ext in ['ppt', 'pptx']:
                html_content = convert_ppt_to_html(file_path)
            elif file_ext == 'docx':
                html_content = convert_docx_to_html(file_path)
            else:
                html_content = f"<p>Unsupported file format: {file_ext}</p>"

            # Cache the result
            with open(cache_path, 'w', encoding='utf-8') as f:
                f.write(html_content)

        # Wrap in a basic HTML page with MathJax support
        full_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Preview - {filename}</title>
            <script src="https://polyfill.io/v3/polyfill.min.js?features=es6"></script>
            <script id="MathJax-script" async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .math-formula {{ background: #f7fafc; padding: 15px; border-radius: 8px; margin: 15px 0; border-left: 4px solid #667eea; }}
                .pdf-page, .slide, .docx-content {{ margin-bottom: 30px; padding: 15px; border: 1px solid #e2e8f0; border-radius: 8px; }}
            </style>
        </head>
        <body>
            <h1>Preview: {filename}</h1>
            {html_content}
        </body>
        </html>
        """

        return full_html
    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.route('/batch-upload', methods=['POST'])
def batch_upload():
    """处理批量文件上传"""
    try:
        uploaded_files = []
        failed_files = []

        files = request.files.getlist('files')

        for file in files:
            if file.filename == '':
                continue

            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file_ext = filename.rsplit('.', 1)[1].lower()
                unique_filename = f"{generate_file_id(filename)}.{file_ext}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)

                try:
                    file.save(filepath)

                    # Calculate file hash for caching
                    file_hash = calculate_file_hash(filepath)
                    cache_path = os.path.join(app.config['CACHE_FOLDER'], f"{file_hash}.html")

                    # Convert file to HTML if not already cached
                    if not os.path.exists(cache_path):
                        if file_ext in ['pdf']:
                            html_content = convert_pdf_to_html(filepath)
                        elif file_ext in ['ppt', 'pptx']:
                            html_content = convert_ppt_to_html(filepath)
                        elif file_ext == 'docx':
                            html_content = convert_docx_to_html(filepath)
                        else:
                            html_content = f"<p>Unsupported file format: {file_ext}</p>"

                        # Save to cache
                        with open(cache_path, 'w', encoding='utf-8') as f:
                            f.write(html_content)

                    uploaded_files.append({
                        'original_name': filename,
                        'unique_name': unique_filename,
                        'file_size': os.path.getsize(filepath),
                        'file_type': file_ext,
                        'upload_time': datetime.now().isoformat(),
                        'preview_url': f'/preview/{unique_filename}'
                    })
                except Exception as e:
                    failed_files.append({
                        'filename': filename,
                        'error': str(e)
                    })
            else:
                failed_files.append({
                    'filename': file.filename,
                    'error': 'File type not allowed'
                })

        return jsonify({
            'success': True,
            'uploaded': uploaded_files,
            'failed': failed_files
        })
    except RequestEntityTooLarge:
        return jsonify({'error': 'One or more files too large, maximum size is 50MB'}), 413
    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.route('/status/<file_id>')
def get_upload_status(file_id):
    """获取上传状态"""
    # 在实际实现中，这里会查询数据库或临时存储以获取上传进度
    # 现在只是模拟返回状态
    return jsonify({
        'file_id': file_id,
        'status': 'completed',  # 或 'uploading', 'error'
        'progress': 100,
        'message': 'Upload completed successfully'
    })


@app.errorhandler(413)
def too_large(e):
    return jsonify({'error': 'File too large, maximum size is 50MB'}), 413


if __name__ == '__main__':
    print("Starting File Import Preview System...")
    print("Access the system at: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)