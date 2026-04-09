#!/usr/bin/env python3
"""
集成文件导入功能的课件迭代优化系统后端服务
支持PPT、PPTX、DOCX、PDF文件导入及数学公式渲染
带增强错误处理版本
"""

import os
import uuid
import hashlib
from datetime import datetime
from pathlib import Path
import json
import traceback

from flask import Flask, request, jsonify, send_from_directory, render_template_string
from flask_cors import CORS  # 添加CORS支持
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge
import fitz  # PyMuPDF for PDF processing
import pptx
from docx import Document
from PIL import Image
import mammoth  # For DOCX to HTML conversion


app = Flask(__name__)
CORS(app)  # 启用CORS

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


def validate_pdf_file(pdf_path):
    """Validate PDF file before processing"""
    try:
        # Check if file can be opened by PyMuPDF
        doc = fitz.open(pdf_path)
        # Basic validation: check if document has pages
        if len(doc) == 0:
            doc.close()
            return False, "PDF has no pages"

        # Check for corrupted pages (try to access first page)
        try:
            first_page = doc.load_page(0)
            text = first_page.get_text()
            doc.close()
        except:
            doc.close()
            return False, "PDF appears to be corrupted or encrypted"

        return True, "Valid PDF"
    except Exception as e:
        return False, f"Invalid PDF format: {str(e)}"


def convert_pdf_to_html(pdf_path):
    """将PDF转换为HTML（包含数学公式）"""
    try:
        # Validate PDF before processing
        is_valid, validation_msg = validate_pdf_file(pdf_path)
        if not is_valid:
            print(f"PDF validation failed: {validation_msg}")
            return f"<p>PDF validation failed: {validation_msg}</p>"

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
        traceback.print_exc()
        return f"<p>Error processing PDF: {str(e)}</p>"


def validate_ppt_file(ppt_path):
    """Validate PPT/PPTX file before processing"""
    try:
        # Try to open the PPT/PPTX file with python-pptx
        presentation = pptx.Presentation(ppt_path)

        # Basic validation: check if document has slides
        slides_count = len(presentation.slides)

        # If it has no slides but opens successfully, it's still valid
        return True, "Valid PPT/PPTX file"
    except Exception as e:
        return False, f"Invalid PPT/PPTX format: {str(e)}"


def convert_ppt_to_html(ppt_path):
    """将PPT/PPTX转换为HTML（包含数学公式和图片）"""
    try:
        # Validate PPT before processing
        is_valid, validation_msg = validate_ppt_file(ppt_path)
        if not is_valid:
            print(f"PPT validation failed: {validation_msg}")
            return f"<p>PPT validation failed: {validation_msg}</p>"

        from pptx.enum.shapes import MSO_SHAPE_TYPE
        from pptx.enum.text import PP_ALIGN
        import base64

        presentation = pptx.Presentation(ppt_path)
        html_content = "<div class='ppt-content'>"

        for slide_num, slide in enumerate(presentation.slides):
            html_content += f"<div class='slide' data-slide='{slide_num + 1}'>"
            html_content += f"<h3>Slide {slide_num + 1}</h3>"

            # 创建一个slide container来保持布局
            html_content += "<div class='slide-container'>"

            # Track the maximum dimensions used in the slide to set container size
            max_width = 0
            max_height = 0

            for shape in slide.shapes:
                if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    # 处理图片
                    try:
                        image_blob = shape.image.blob
                        image_base64 = base64.b64encode(image_blob).decode('utf-8')
                        image_format = shape.image.ext.lower()

                        # 计算图片位置和尺寸（转换为像素，PowerPoint单位是EMU - English Metric Units）
                        left_emu = shape.left
                        top_emu = shape.top
                        width_emu = shape.width
                        height_emu = shape.height

                        # Convert EMU to pixels (1 inch = 914400 EMUs, 1 inch = 96 pixels)
                        left_px = (left_emu / 914400.0) * 96.0
                        top_px = (top_emu / 914400.0) * 96.0
                        width_px = (width_emu / 914400.0) * 96.0
                        height_px = (height_emu / 914400.0) * 96.0

                        # Update max dimensions to ensure proper container sizing
                        right_edge = left_px + width_px
                        bottom_edge = top_px + height_px
                        max_width = max(max_width, right_edge)
                        max_height = max(max_height, bottom_edge)

                        html_content += f"""
                        <img src="data:image/{image_format};base64,{image_base64}"
                             alt="Slide image"
                             style="position: absolute; left: {left_px}px; top: {top_px}px;
                                    width: {width_px}px; height: {height_px}px; object-fit: contain; z-index: 1;"
                             class="slide-image">
                        """
                    except Exception as img_error:
                        print(f"Error processing image in slide {slide_num + 1}: {str(img_error)}")
                        traceback.print_exc()
                        # 即使图片处理失败，也要继续处理其他内容
                        html_content += f'<div class="missing-image" style="border: 2px dashed #ccc; padding: 20px; margin: 10px; text-align: center; position: absolute; z-index: 0;">图片未能加载: {str(img_error)}</div>'

                elif hasattr(shape, "text") and shape.text:
                    # Process text with potential math formulas
                    text = shape.text
                    if text.strip():  # Only add if there's actual text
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
                                if part.strip():  # Only add non-empty parts
                                    processed_text += f'<p>{part}</p>'

                        # 计算文本位置（如果可用）
                        if hasattr(shape, 'left') and hasattr(shape, 'top'):
                            left = getattr(shape, 'left', None)
                            top = getattr(shape, 'top', None)
                            width = getattr(shape, 'width', None)

                            if left is not None and top is not None:
                                # Convert EMU to pixels
                                left_px = (left / 914400.0) * 96.0
                                top_px = (top / 914400.0) * 96.0

                                # Calculate text dimensions
                                text_width_px = (width / 914400.0) * 96.0 if width is not None else 400

                                # Update max dimensions
                                right_edge = left_px + text_width_px
                                bottom_edge = top_px + 100  # Approximate text height
                                max_width = max(max_width, right_edge)
                                max_height = max(max_height, bottom_edge)

                                html_content += f"""
                                <div class="slide-text"
                                     style="position: absolute; left: {left_px}px; top: {top_px}px;
                                            width: {text_width_px}px; padding: 10px; z-index: 2;
                                            background-color: rgba(255, 255, 255, 0.8);">
                                    {processed_text}
                                </div>
                                """
                            else:
                                html_content += f'<div class="slide-text">{processed_text}</div>'
                        else:
                            html_content += f'<div class="slide-text">{processed_text}</div>'

            # Set slide container size based on content
            html_content += f"</div>"  # Close slide-container
            html_content += f"<div class='slide-dimensions' style='display:none;' data-max-width='{max_width}' data-max-height='{max_height}'></div>"
            html_content += f"</div>"  # Close slide

        html_content += "</div>"

        return html_content
    except Exception as e:
        print(f"Error converting PPT: {str(e)}")
        traceback.print_exc()
        return f"<p>Error processing PPT: {str(e)}</p>"


def validate_docx_file(docx_path):
    """Validate DOCX file before processing"""
    try:
        # Try to open the DOCX file with python-docx
        doc = Document(docx_path)

        # Basic validation: check if document has content
        paragraphs_count = len(doc.paragraphs)
        tables_count = len(doc.tables)

        # If it has no content but opens successfully, it's still valid
        return True, "Valid DOCX file"
    except Exception as e:
        return False, f"Invalid DOCX format: {str(e)}"


def convert_docx_to_html(docx_path):
    """将DOCX转换为HTML（包含数学公式）"""
    try:
        # Validate DOCX before processing
        is_valid, validation_msg = validate_docx_file(docx_path)
        if not is_valid:
            print(f"DOCX validation failed: {validation_msg}")
            return f"<p>DOCX validation failed: {validation_msg}</p>"

        with open(docx_path, "rb") as docx_file:
            result = mammoth.convert_to_html(docx_file)
            html_content = result.value  # The HTML content

            # Wrap the content appropriately
            full_html = f"<div class='docx-content'>{html_content}</div>"

            return full_html
    except Exception as e:
        print(f"Error converting DOCX: {str(e)}")
        traceback.print_exc()
        return f"<p>Error processing DOCX: {str(e)}</p>"


@app.route('/')
def index():
    """返回增强版迭代优化系统页面"""
    return send_from_directory('.', 'enhanced_iteration_optimizer.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    """处理文件上传"""
    try:
        print("="*50)
        print("收到新的上传请求...")

        if 'file' not in request.files:
            print("错误：请求中没有文件部分")
            return jsonify({'error': 'No file part'}), 400

        file = request.files['file']
        print(f"处理的文件: {file.filename}")

        if file.filename == '':
            print("错误：没有选择文件")
            return jsonify({'error': 'No selected file'}), 400

        print(f"文件名: {file.filename}")

        # Read file to get size
        file_content = file.read()
        file_size = len(file_content)
        print(f"文件大小: {file_size} bytes")

        # Check if file is empty
        if file_size == 0:
            print("错误：文件为空")
            return jsonify({'error': 'File is empty'}), 400

        # Reset file pointer
        file.seek(0)

        # Additional validation for common problematic files
        filename = secure_filename(file.filename)
        file_ext = filename.rsplit('.', 1)[1].lower()

        if file and allowed_file(file.filename):
            unique_filename = f"{generate_file_id(filename)}.{file_ext}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)

            print(f"保存文件到: {filepath}")

            # Save the file
            file.save(filepath)
            print(f"文件已保存: {filepath}")

            # Calculate file hash for caching
            file_hash = calculate_file_hash(filepath)
            cache_path = os.path.join(app.config['CACHE_FOLDER'], f"{file_hash}.html")

            # Convert file to HTML if not already cached
            if not os.path.exists(cache_path):
                print(f"文件未缓存，正在转换: {file_ext}")

                # Determine file type and convert
                if file_ext in ['pdf']:
                    html_content = convert_pdf_to_html(filepath)
                elif file_ext in ['ppt', 'pptx']:
                    html_content = convert_ppt_to_html(filepath)
                elif file_ext == 'docx':
                    html_content = convert_docx_to_html(filepath)
                else:
                    html_content = f"<p>Unsupported file format: {file_ext}</p>"

                print(f"转换完成，内容长度: {len(html_content) if html_content else 0}")

                # Check if conversion was successful
                if html_content.startswith("<p>") and ("Error" in html_content or "validation failed" in html_content):
                    print(f"文件转换失败: {html_content}")
                    # Clean up the saved file since conversion failed
                    os.remove(filepath)
                    return jsonify({'error': html_content.replace('<p>', '').replace('</p>', '').replace('Error processing ', '').replace('validation failed: ', '')}), 400

                # Save to cache
                with open(cache_path, 'w', encoding='utf-8') as f:
                    f.write(html_content)
                print(f"文件已缓存: {cache_path}")
            else:
                # Load from cache
                print(f"从缓存加载: {cache_path}")
                with open(cache_path, 'r', encoding='utf-8') as f:
                    html_content = f.read()

            result = {
                'success': True,
                'filename': filename,
                'unique_filename': unique_filename,
                'file_size': os.path.getsize(filepath),
                'file_type': file_ext,
                'upload_time': datetime.now().isoformat(),
                'preview_url': f'/preview/{unique_filename}',
                'cached': os.path.exists(cache_path)
            }
            print(f"上传成功: {filename}")
            print("="*50)
            return jsonify(result)
        else:
            print(f"文件类型不允许: {file.filename}")
            print("="*50)
            return jsonify({'error': 'File type not allowed'}), 400

    except RequestEntityTooLarge:
        print("错误：文件过大")
        print("="*50)
        return jsonify({'error': 'File too large, maximum size is 50MB'}), 413
    except Exception as e:
        print(f"上传过程中发生严重错误: {str(e)}")
        print(f"错误类型: {type(e).__name__}")
        traceback.print_exc()
        print("="*50)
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
        print(f"预览过程中发生错误: {str(e)}")
        traceback.print_exc()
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
                    # Read and save file
                    file_content = file.read()
                    if len(file_content) == 0:
                        raise ValueError("File is empty")

                    file.seek(0)  # Reset pointer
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

                        # Check if conversion was successful
                        if html_content.startswith("<p>") and ("Error" in html_content or "validation failed" in html_content):
                            # Remove the saved file since conversion failed
                            os.remove(filepath)
                            raise ValueError(html_content.replace('<p>', '').replace('</p>', '').replace('Error processing ', '').replace('validation failed: ', ''))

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
                    # Clean up any partially saved files
                    if os.path.exists(filepath):
                        os.remove(filepath)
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


# API for content optimization
@app.route('/api/optimize', methods=['POST'])
def optimize_content():
    """AI优化内容API"""
    try:
        data = request.json
        content = data.get('content', '')
        modification = data.get('modification', '')

        # 这里可以集成真实的AI优化逻辑
        # 为演示目的，返回一个包含优化内容的结果
        optimized_content = f"""{content}
        <div class="optimization-result" style="margin-top: 20px; padding: 15px; background: #f0fdf4; border-left: 4px solid #48bb78; border-radius: 0 8px 8px 0;">
            <h4 style="margin: 0 0 10px 0; color: #2f855a;">✅ 优化结果</h4>
            <p><strong>基于您的修改意见：</strong> "{modification}"</p>
            <p>内容已根据您的要求进行了优化调整。</p>
        </div>"""

        return jsonify({
            'success': True,
            'optimized_content': optimized_content,
            'message': 'Content optimized successfully'
        })
    except Exception as e:
        print(f"优化过程中发生错误: {str(e)}")
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.errorhandler(413)
def too_large(e):
    return jsonify({'error': 'File too large, maximum size is 50MB'}), 413


@app.route('/delete/<filename>', methods=['DELETE'])
def delete_file(filename):
    """删除已上传的文件"""
    try:
        # Validate filename to prevent path traversal
        if '..' in filename or filename.startswith('/'):
            return jsonify({'error': 'Invalid filename'}), 400

        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)

        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404

        # Delete the file
        os.remove(file_path)

        # Also try to delete the corresponding cache file
        try:
            file_hash = calculate_file_hash(file_path)
            cache_path = os.path.join(app.config['CACHE_FOLDER'], f"{file_hash}.html")
            if os.path.exists(cache_path):
                os.remove(cache_path)
        except:
            # If hash calculation fails, try to find and delete cache by looking for files with similar names
            pass

        print(f"File deleted: {filename}")
        return jsonify({'success': True, 'message': f'File {filename} deleted successfully'})

    except Exception as e:
        print(f"Error deleting file: {str(e)}")
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500


if __name__ == '__main__':
    print("Starting Enhanced Integrated File Import and Iteration Optimization System with detailed logging...")
    print("Access the system at: http://localhost:5001")
    app.run(debug=True, host='0.0.0.0', port=5001)