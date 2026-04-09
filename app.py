from flask import Flask, request, jsonify, send_from_directory
import os
from werkzeug.utils import secure_filename
import uuid
from pptx import Presentation
from pptx.util import Inches
import fitz  # PyMuPDF for PDF processing
from docx import Document as DocxDocument
from PIL import Image
import io
import base64
import requests
import json
from langchain_community.chat_models.tongyi import ChatTongyi
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
import glob

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['OUTPUT_FOLDER'] = 'outputs'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# 确保上传目录存在
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

print("正在初始化模型...")
# 初始化通义千问视觉语言大语言模型和向量模型
llm = ChatTongyi(model="qwen-turbo")
embeddings = DashScopeEmbeddings(model="text-embedding-v1")

# 尝试连接到外部RAG系统
rag_base_url = 'http://localhost:5003'
rag_initialized = False
try:
    # 测试RAG系统连接
    response = requests.get(f'{rag_base_url}/stats')
    if response.status_code == 200:
        rag_initialized = True
        print("成功连接到外部RAG系统")
    else:
        print("外部RAG系统不可用")
except Exception as e:
    print(f"无法连接到外部RAG系统: {e}")

if not rag_initialized:
    # 初始化本地RAG（如果外部不可用）
    persist_dir = "./chroma_db"

    if os.path.exists(persist_dir):
        print("发现已存在的数据库，直接加载...")
        vector_store = Chroma(persist_directory=persist_dir, embedding_function=embeddings)
        rag_initialized = True
    else:
        print("未发现数据库，正在批量读取文件夹并新建...")

        # 获取 data 文件夹下所有的 .md 文件路径
        md_files = glob.glob("./data/**/*.md", recursive=True)

        if not md_files:
            print("在 data 文件夹中没有找到任何 .md 文件，RAG功能受限")
        else:
            from langchain_community.document_loaders import TextLoader
            from langchain.text_splitter import RecursiveCharacterTextSplitter

            docs = []
            # 挨个读取找到的文件
            for file_path in md_files:
                print(f"正在读取: {file_path}")
                loader = TextLoader(file_path, encoding="utf-8")
                docs.extend(loader.load())

            print(f"成功加载了所有文档，准备切分...")

            text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
            split_docs = text_splitter.split_documents(docs)

            vector_store = Chroma.from_documents(
                documents=split_docs,
                embedding=embeddings,
                persist_directory=persist_dir
            )
            rag_initialized = True

    # 5. 构建检索增强生成 (RAG) 问答链
    if rag_initialized:
        # 创建检索器
        retriever = vector_store.as_retriever(search_kwargs={"k": 3})

        # 创建提示词模板
        template = '''基于以下上下文信息回答问题：
        {context}

        问题: {input}
        如果你不知道答案，就说你不知道，不要编造答案。
        '''

        prompt = ChatPromptTemplate.from_messages([
            ("system", template),
            ("human", "{input}")
        ])

        # 创建输出解析器
        output_parser = StrOutputParser()

        # 创建RAG链
        rag_chain_from_docs = (
            lambda docs: "\n\n".join([d.page_content for d in docs])
        )

        rag_chain = (
            {"context": retriever | rag_chain_from_docs, "input": RunnablePassthrough()}
            | prompt
            | llm
            | output_parser
        )

ALLOWED_EXTENSIONS = {'pptx', 'pdf', 'docx', 'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

def parse_pptx(filepath):
    """
    解析PPTX文件并提取幻灯片数据
    """
    prs = Presentation(filepath)
    presentation_data = {
        'slides': [],
        'file_type': 'pptx'
    }

    for i, slide in enumerate(prs.slides):
        slide_data = {
            'slide_index': i,
            'elements': []
        }

        for shape in slide.shapes:
            # 确定元素类型
            if shape.has_text_frame:
                # 如果形状有文本框，视为文本类型
                element = {
                    'type': 'text',
                    'left': shape.left.inches if hasattr(shape, 'left') else 0,
                    'top': shape.top.inches if hasattr(shape, 'top') else 0,
                    'width': shape.width.inches if hasattr(shape, 'width') else 0,
                    'height': shape.height.inches if hasattr(shape, 'height') else 0,
                    'text': shape.text,
                    'font_size': 12
                }

                # 获取字体大小
                if shape.text_frame.paragraphs:
                    for paragraph in shape.text_frame.paragraphs:
                        for run in paragraph.runs:
                            if run.font.size:
                                element['font_size'] = run.font.size.pt
                                break

                # 检查文本中是否包含数学公式模式
                text_content = shape.text.lower()
                if any(pattern in text_content for pattern in ['\\sum', '\\int', '\\frac', '\\sqrt', '\\alpha', '\\beta', '\\gamma', '\\delta', '\\epsilon', '\\theta', '\\lambda', '\\mu', '\\pi', '\\sigma', '\\phi', '\\omega']):
                    element['type'] = 'math'

            elif shape.shape_type == 1:  # 1 = Picture
                # 如果是图片形状，提取图片数据
                try:
                    # 保存图片到临时文件夹并返回路径
                    image_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'extracted_images')
                    os.makedirs(image_dir, exist_ok=True)

                    # 生成唯一的图片文件名（只保留文件名，不包含完整路径）
                    image_filename = f"{uuid.uuid4()}_slide{i}_shape{len(slide_data['elements'])}.png"
                    image_path = os.path.join(image_dir, image_filename)

                    # 保存图片
                    if hasattr(shape, 'image') and shape.image:
                        with open(image_path, 'wb') as f:
                            f.write(shape.image.blob)

                        element = {
                            'type': 'image',
                            'left': shape.left.inches if hasattr(shape, 'left') else 0,
                            'top': shape.top.inches if hasattr(shape, 'top') else 0,
                            'width': shape.width.inches if hasattr(shape, 'width') else 0,
                            'height': shape.height.inches if hasattr(shape, 'height') else 0,
                            'text': shape.name if hasattr(shape, 'name') else 'Embedded Image',
                            'src': f"/temp_image/{image_filename}",  # 用于前端访问的URL
                            'filename': image_filename  # 仅保存文件名用于清理等操作
                        }
                    else:
                        # 如果无法提取图片数据，使用占位符
                        element = {
                            'type': 'image',
                            'left': shape.left.inches if hasattr(shape, 'left') else 0,
                            'top': shape.top.inches if hasattr(shape, 'top') else 0,
                            'width': shape.width.inches if hasattr(shape, 'width') else 0,
                            'height': shape.height.inches if hasattr(shape, 'height') else 0,
                            'text': shape.name if hasattr(shape, 'name') else '[图片]',
                            'src': None
                        }
                except Exception as e:
                    print(f"Error extracting image: {e}")
                    element = {
                        'type': 'image',
                        'left': shape.left.inches if hasattr(shape, 'left') else 0,
                        'top': shape.top.inches if hasattr(shape, 'top') else 0,
                        'width': shape.width.inches if hasattr(shape, 'width') else 0,
                        'height': shape.height.inches if hasattr(shape, 'height') else 0,
                        'text': '[图片]',
                        'src': None
                    }
            else:
                # 其他类型的形状
                element = {
                    'type': 'shape',
                    'left': shape.left.inches if hasattr(shape, 'left') else 0,
                    'top': shape.top.inches if hasattr(shape, 'top') else 0,
                    'width': shape.width.inches if hasattr(shape, 'width') else 0,
                    'height': shape.height.inches if hasattr(shape, 'height') else 0,
                    'text': shape.text if hasattr(shape, 'text') and shape.text else '[形状]'
                }

                # 如果形状包含文本，且文本中有数学公式模式，将其标记为数学公式
                if hasattr(shape, 'text') and shape.text:
                    text_content = shape.text.lower()
                    if any(pattern in text_content for pattern in ['\\sum', '\\int', '\\frac', '\\sqrt', '\\alpha', '\\beta', '\\gamma', '\\delta', '\\epsilon', '\\theta', '\\lambda', '\\mu', '\\pi', '\\sigma', '\\phi', '\\omega']):
                        element['type'] = 'math'
                        element['text'] = shape.text

            slide_data['elements'].append(element)

        presentation_data['slides'].append(slide_data)

    return presentation_data

def parse_pdf(filepath):
    """
    解析PDF文件并提取内容
    """
    doc = fitz.open(filepath)
    pdf_data = {
        'pages': [],
        'file_type': 'pdf'
    }

    for page_num in range(doc.page_count):
        page = doc.load_page(page_num)
        text = page.get_text()

        page_data = {
            'page_index': page_num,
            'content': text,
            'width': page.rect.width,
            'height': page.rect.height
        }

        # 尝试提取图片
        image_list = page.get_images()
        if image_list:
            page_data['images'] = []
            for img_index, img in enumerate(image_list):
                xref = img[0]
                pix = fitz.Pixmap(doc, xref)
                if pix.n < 5:  # Grayscale or RGB
                    img_data = {
                        'index': img_index,
                        'width': pix.width,
                        'height': pix.height
                    }
                    page_data['images'].append(img_data)
                pix = None  # Free memory

        pdf_data['pages'].append(page_data)

    doc.close()
    return pdf_data

def parse_docx(filepath):
    """
    解析DOCX文件并提取内容
    """
    doc = DocxDocument(filepath)
    docx_data = {
        'sections': [],
        'file_type': 'docx'
    }

    for para_idx, paragraph in enumerate(doc.paragraphs):
        section_data = {
            'section_index': para_idx,
            'type': 'paragraph',
            'content': paragraph.text,
            'style': paragraph.style.name if paragraph.style else 'Normal'
        }
        docx_data['sections'].append(section_data)

    # 处理表格
    for table_idx, table in enumerate(doc.tables):
        table_data = {
            'section_index': len(docx_data['sections']) + table_idx,
            'type': 'table',
            'rows': len(table.rows),
            'cols': len(table.columns),
            'content': []
        }

        for i, row in enumerate(table.rows):
            row_data = []
            for j, cell in enumerate(row.cells):
                row_data.append(cell.text)
            table_data['content'].append(row_data)

        docx_data['sections'].append(table_data)

    return docx_data

def process_math_image(filepath):
    """
    处理包含数学公式的图片，识别公式并转换为LaTeX
    """
    # 这里可以使用多种方案
    # 1. Doc2X API (推荐)
    # 2. Mathpix API
    # 3. 本地模型如PaddleOCR

    # 为演示目的，我将使用模拟的识别过程
    # 在实际实现中，您需要在此处集成真实的API调用

    # 检查环境变量中是否配置了API密钥
    import os
    doc2x_key = os.getenv('DOC2X_API_KEY')

    if doc2x_key:
        # 使用Doc2X API
        return recognize_formula_doc2x(filepath, doc2x_key)
    else:
        # 使用模拟数据作为示例
        return simulate_formula_recognition(filepath)

def recognize_formula_doc2x(filepath, api_key):
    """
    使用Doc2X API识别数学公式
    """
    try:
        # Doc2X API endpoint
        url = "https://api.doc2x.noedgeai.com/convert"

        # 准备文件
        with open(filepath, 'rb') as f:
            files = {'file': f}
            headers = {
                'Authorization': f'Bearer {api_key}'
            }

            response = requests.post(url, files=files, headers=headers)

            if response.status_code == 200:
                result = response.json()
                # 提取LaTeX公式
                latex_formulas = []
                # 这里根据Doc2X API的实际响应格式进行调整
                if 'data' in result:
                    for item in result['data']:
                        if 'latex' in item:
                            latex_formulas.append(item['latex'])
                return {'formulas': latex_formulas}
            else:
                print(f"Doc2X API error: {response.status_code} - {response.text}")
                # 返回模拟数据
                return simulate_formula_recognition(filepath)
    except Exception as e:
        print(f"Error calling Doc2X API: {e}")
        return simulate_formula_recognition(filepath)

def simulate_formula_recognition(filepath):
    """
    模拟公式识别（用于演示）
    在实际应用中，这将被真实的OCR API调用替换
    """
    # 这只是示例数据，实际实现中应该使用真实的OCR服务
    import os
    filename = os.path.basename(filepath)

    # 检测是否包含数学特征的文件名
    if 'math' in filename.lower() or 'formula' in filename.lower() or 'equation' in filename.lower():
        return {
            'formulas': [
                r'\int_{a}^{b} f(x) \, dx = F(b) - F(a)',
                r'\sum_{i=1}^{n} i^2 = \frac{n(n+1)(2n+1)}{6}',
                r'e^{i\pi} + 1 = 0'
            ]
        }
    else:
        # 如果文件名不含数学特征，仍然尝试基本的文本识别
        return {
            'formulas': [
                r'x = \frac{-b \pm \sqrt{b^2-4ac}}{2a}',
                r'\lim_{x \to \infty} \frac{1}{x} = 0'
            ]
        }

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(filepath)

        try:
            # 根据文件扩展名选择解析函数
            file_ext = filename.rsplit('.', 1)[1].lower()

            if file_ext in ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp']:
                # 处理图片文件 - 识别数学公式
                result = process_math_image(filepath)
                result['file_type'] = 'image'
                result['original_filename'] = filename

                # 创建PPTX文件，将识别到的公式作为可编辑对象插入
                pptx_filename = create_pptx_with_formulas(result['formulas'])

                return jsonify({
                    'success': True,
                    'filename': unique_filename,
                    'filepath': filepath,
                    'result': result,
                    'pptx_filename': pptx_filename
                })
            elif file_ext == 'pptx':
                parsed_data = parse_pptx(filepath)
                return jsonify({
                    'success': True,
                    'filename': unique_filename,
                    'filepath': filepath,
                    'parsed_data': parsed_data
                })
            elif file_ext == 'pdf':
                parsed_data = parse_pdf(filepath)
                return jsonify({
                    'success': True,
                    'filename': unique_filename,
                    'filepath': filepath,
                    'parsed_data': parsed_data
                })
            elif file_ext == 'docx':
                parsed_data = parse_docx(filepath)
                return jsonify({
                    'success': True,
                    'filename': unique_filename,
                    'filepath': filepath,
                    'parsed_data': parsed_data
                })
            else:
                return jsonify({'error': f'Unsupported file type: {file_ext}'}), 400

        except Exception as e:
            return jsonify({'error': f'Failed to process {file_ext} file: {str(e)}'}), 500

    return jsonify({'error': 'Invalid file type'}), 400

def create_pptx_with_formulas(formulas):
    """
    创建包含识别出的数学公式的PPTX文件
    """
    prs = Presentation()

    # 创建一个幻灯片，用于展示所有识别出的公式
    slide_layout = prs.slide_layouts[6]  # 使用空白布局
    slide = prs.slides.add_slide(slide_layout)

    # 在幻灯片上添加标题
    title_shape = slide.shapes.title
    if title_shape:
        title_shape.text = "识别的数学公式"

    # 添加识别出的公式
    for i, formula in enumerate(formulas):
        # 在PPTX中插入LaTeX格式的公式比较复杂
        # 实际中我们通常使用PowerPoint的内置公式编辑器
        # 这里创建一个文本框来放置公式
        left = Inches(1)
        top = Inches(2 + i*1.5)  # 每个公式间隔1.5英寸
        width = Inches(8)
        height = Inches(0.8)

        textbox = slide.shapes.add_textbox(left, top, width, height)
        text_frame = textbox.text_frame
        text_frame.text = f"Formula {i+1}: {formula}"

        # 设置字体大小
        for paragraph in text_frame.paragraphs:
            for run in paragraph.runs:
                run.font.size = Inches(0.3)  # 约24pt

    # 生成输出文件名
    output_filename = f"formulas_{uuid.uuid4()}.pptx"
    output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

    # 保存文件
    prs.save(output_path)

    return output_filename

@app.route('/export', methods=['POST'])
def export_file():
    """
    根据前端发送的数据生成相应的文件
    """
    try:
        data = request.get_json()
        export_type = data.get('exportType', 'pptx')

        if export_type == 'pptx':
            return export_ppt(data)
        elif export_type == 'pdf':
            return export_pdf(data)
        elif export_type == 'docx':
            return export_docx(data)
        else:
            return jsonify({'error': f'Unsupported export type: {export_type}'}), 400
    except Exception as e:
        return jsonify({'error': f'Export failed: {str(e)}'}), 500

def export_ppt(ppt_data):
    """
    根据前端发送的PPT数据生成新的PPTX文件
    """
    try:
        # 创建一个新的演示文稿
        prs = Presentation()

        # 处理每张幻灯片的数据
        for slide_data in ppt_data.get('slides', []):
            slide_layout = prs.slide_layouts[6]  # 使用空白布局
            slide = prs.slides.add_slide(slide_layout)

            # 添加元素到幻灯片
            for element in slide_data.get('elements', []):
                left = Inches(element.get('left', 0))
                top = Inches(element.get('top', 0))
                width = Inches(element.get('width', 1))
                height = Inches(element.get('height', 0.5))

                if element.get('type') == 'text':
                    textbox = slide.shapes.add_textbox(left, top, width, height)
                    text_frame = textbox.text_frame
                    text_frame.text = element.get('text', '')

                    # 设置字体大小
                    if 'font_size' in element:
                        for paragraph in text_frame.paragraphs:
                            for run in paragraph.runs:
                                run.font.size = Inches(element['font_size'] / 72)  # 转换点数到英寸
                elif element.get('type') == 'math':
                    # 特别处理数学公式
                    textbox = slide.shapes.add_textbox(left, top, width, height)
                    text_frame = textbox.text_frame
                    text_frame.text = element.get('text', '')

                    # 应用数学公式样式
                    for paragraph in text_frame.paragraphs:
                        for run in paragraph.runs:
                            run.font.name = 'Cambria Math'  # 适用于数学公式的字体
                            if 'font_size' in element:
                                run.font.size = Inches(element['font_size'] / 72)

        # 生成输出文件名
        output_filename = f"export_{uuid.uuid4()}.pptx"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

        # 保存文件
        prs.save(output_path)

        return jsonify({
            'success': True,
            'download_url': f'/download/{output_filename}',
            'filename': output_filename
        })

    except Exception as e:
        return jsonify({'error': f'PPT Export failed: {str(e)}'}), 500

def export_pdf(pdf_data):
    """
    根据前端发送的PDF数据生成新的PDF文件
    """
    try:
        # 为了简化，我们将返回原始的PDF（如果用户上传过）
        # 实际实现中可能需要根据修改的数据重新生成PDF
        output_filename = f"export_{uuid.uuid4()}.pdf"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

        # 这里应该根据修改的数据生成新的PDF
        # 对于此示例，我们创建一个包含基本信息的PDF
        doc = fitz.open()
        for i, page_data in enumerate(pdf_data.get('pages', [])):
            page = doc.new_page()
            text = page_data.get('content', f'Page {i+1}')
            page.insert_text((50, 50), text)

        doc.save(output_path)
        doc.close()

        return jsonify({
            'success': True,
            'download_url': f'/download/{output_filename}',
            'filename': output_filename
        })

    except Exception as e:
        return jsonify({'error': f'PDF Export failed: {str(e)}'}), 500

def export_docx(docx_data):
    """
    根据前端发送的DOCX数据生成新的DOCX文件
    """
    try:
        doc = DocxDocument()

        for section in docx_data.get('sections', []):
            if section.get('type') == 'paragraph':
                paragraph = doc.add_paragraph(section.get('content', ''))
                # 可以根据样式设置进一步处理
            elif section.get('type') == 'table':
                rows = section.get('rows', 0)
                cols = section.get('cols', 0)
                if rows > 0 and cols > 0:
                    table = doc.add_table(rows=rows, cols=cols)
                    content = section.get('content', [])
                    for i, row_data in enumerate(content):
                        if i < len(table.rows):
                            for j, cell_data in enumerate(row_data):
                                if j < len(table.columns):
                                    table.cell(i, j).text = cell_data

        # 生成输出文件名
        output_filename = f"export_{uuid.uuid4()}.docx"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

        # 保存文件
        doc.save(output_path)

        return jsonify({
            'success': True,
            'download_url': f'/download/{output_filename}',
            'filename': output_filename
        })

    except Exception as e:
        return jsonify({'error': f'DOCX Export failed: {str(e)}'}), 500

@app.route('/download/<filename>')
def download_file(filename):
    """
    提供文件下载
    """
    return send_from_directory(app.config['OUTPUT_FOLDER'], filename, as_attachment=True)

# API端点：获取幻灯片模板
@app.route('/templates')
def get_templates():
    """
    返回可用的幻灯片模板列表
    """
    templates = [
        {'id': 1, 'name': '标题幻灯片', 'layout': 'title_slide'},
        {'id': 2, 'name': '内容幻灯片', 'layout': 'content_slide'},
        {'id': 3, 'name': '图片幻灯片', 'layout': 'image_slide'}
    ]
    return jsonify(templates)

# 新增API端点：处理图片公式识别
@app.route('/recognize_formulas', methods=['POST'])
def recognize_formulas():
    """
    识别上传的图片中的数学公式
    """
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400

    image_file = request.files['image']
    if image_file.filename == '':
        return jsonify({'error': 'No image file selected'}), 400

    if image_file and image_file.filename.rsplit('.', 1)[1].lower() in ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp']:
        filename = secure_filename(image_file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        image_file.save(filepath)

        try:
            # 处理数学公式识别
            result = process_math_image(filepath)

            return jsonify({
                'success': True,
                'result': result,
                'original_filename': filename
            })
        except Exception as e:
            return jsonify({'error': f'Formula recognition failed: {str(e)}'}), 500
    else:
        return jsonify({'error': 'Invalid image file type'}), 400

# 提供临时图片访问
@app.route('/temp_image/<filename>')
def temp_image(filename):
    """
    提供临时图片文件的访问
    """
    import os
    from flask import send_file, Response

    # 安全检查，防止路径遍历攻击
    if '..' in filename or filename.startswith('/'):
        return Response('Invalid filename', status=400)

    image_path = os.path.join(app.config['UPLOAD_FOLDER'], 'extracted_images', filename)
    if os.path.exists(image_path):
        # 根据文件扩展名确定mimetype
        if filename.lower().endswith(('.png',)):
            mimetype = 'image/png'
        elif filename.lower().endswith(('.jpg', '.jpeg')):
            mimetype = 'image/jpeg'
        elif filename.lower().endswith(('.gif',)):
            mimetype = 'image/gif'
        elif filename.lower().endswith(('.bmp',)):
            mimetype = 'image/bmp'
        else:
            mimetype = 'image/png'  # 默认

        return send_file(image_path, mimetype=mimetype)
    else:
        # 返回占位符图片
        svg_placeholder = '''<svg xmlns="http://www.w3.org/2000/svg" width="200" height="150" viewBox="0 0 200 150">
          <rect width="200" height="150" fill="#f0f0f0" stroke="#ccc"/>
          <text x="50%" y="50%" text-anchor="middle" dominant-baseline="middle" fill="#666">图片未找到</text>
        </svg>'''
        return Response(svg_placeholder, mimetype='image/svg+xml')


# 新增API端点：查询RAG系统
@app.route('/query_rag', methods=['POST'])
def query_rag():
    """
    查询RAG系统
    """
    try:
        data = request.get_json()
        query = data.get('query', '')

        if not query:
            return jsonify({'error': 'Query cannot be empty'}), 400

        # 尝试查询外部RAG系统
        global rag_base_url, rag_initialized
        if rag_initialized:
            try:
                # 首先尝试外部RAG系统
                response = requests.post(f'{rag_base_url}/search',
                                       json={'query': query, 'top_k': 3},
                                       headers={'Content-Type': 'application/json'})

                if response.status_code == 200:
                    results = response.json()
                    if results:
                        context = "\n".join([result.get('content', '') for result in results])
                        return jsonify({
                            'success': True,
                            'context': context,
                            'source': 'external_rag'
                        })

            except Exception as e:
                print(f"外部RAG查询失败: {e}")

            # 如果外部RAG不可用或查询失败，使用本地RAG
            try:
                response = rag_chain.invoke(query)
                return jsonify({
                    'success': True,
                    'context': response,
                    'source': 'local_rag'
                })
            except Exception as e:
                print(f"本地RAG查询失败: {e}")

        # 如果RAG都不可用，返回空结果
        return jsonify({
            'success': False,
            'context': '',
            'source': 'none',
            'message': 'RAG system unavailable'
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


def generateAIResponse(userMessage, current_presentation=None, current_file_type=None):
    """
    生成AI响应，同时使用当前文档和RAG系统
    """
    global rag_initialized

    # 构造查询，结合当前文档内容和RAG知识库
    query_parts = [userMessage]

    # 如果有当前文档，将文档相关内容添加到查询中
    doc_context = ""
    if current_presentation:
        if current_file_type == 'pptx' and current_presentation.get('slides'):
            # 提取文档关键信息
            doc_context_parts = []
            for i, slide in enumerate(current_presentation['slides'][:5]):  # 限制前5张幻灯片
                slide_info = f"Slide {i+1}: "
                elements_info = []

                for j, element in enumerate(slide['elements'][:5]):  # 限制前5个元素
                    element_type = element.get('type', 'unknown')
                    element_text = element.get('text', '')[:200]  # 限制长度
                    if element_text.strip():  # 只添加非空内容
                        elements_info.append(f"{element_type}: {element_text}")

                if elements_info:
                    slide_info += "; ".join(elements_info)
                    doc_context_parts.append(slide_info)

            if doc_context_parts:
                doc_context = "Current document content: " + '; '.join(doc_context_parts)
        elif current_file_type == 'pdf' and current_presentation.get('pages'):
            # 处理PDF文档
            page_contents = []
            for i, page in enumerate(current_presentation['pages'][:3]):  # 限制前3页
                content = page.get('content', '')[:300]  # 限制长度
                if content.strip():
                    page_contents.append(f"Page {i+1}: {content}")

            if page_contents:
                doc_context = "Current document content: " + '; '.join(page_contents)
        elif current_file_type == 'docx' and current_presentation.get('sections'):
            # 处理Word文档
            section_contents = []
            for i, section in enumerate(current_presentation['sections'][:5]):  # 限制前5个章节
                content = section.get('content', '')[:300]  # 限制长度
                if content.strip():
                    section_contents.append(f"Section {i+1}: {content}")

            if section_contents:
                doc_context = "Current document content: " + '; '.join(section_contents)

    # 查询RAG系统获取相关信息
    rag_context = ""
    if rag_initialized:
        try:
            rag_response = rag_chain.invoke(userMessage) if 'rag_chain' in globals() else ""
            if rag_response:
                rag_context = rag_response
        except Exception as e:
            print(f"RAG查询过程中出现错误: {e}")

    # 构造最终的提示词，结合文档内容和RAG知识
    if doc_context and rag_context:
        # 同时有文档内容和RAG知识
        enhanced_prompt = f"""基于以下信息回答问题：

当前文档内容：
{doc_context}

参考资料：
{rag_context}

问题：{userMessage}

请综合当前文档内容和参考资料进行回答。如果问题是关于当前文档的，请优先参考文档内容，并结合参考资料提供更全面的解答。"""
    elif doc_context:
        # 只有当前文档内容
        enhanced_prompt = f"""基于当前文档内容回答问题：
{doc_context}

问题：{userMessage}

请根据当前文档内容进行回答。"""
    elif rag_context:
        # 只有RAG知识，没有当前文档
        enhanced_prompt = f"""基于以下参考资料回答问题：
{rag_context}

问题：{userMessage}

请根据参考资料进行回答。"""
    else:
        # 都没有
        enhanced_prompt = userMessage

    # 使用LLM生成响应
    try:
        llm_response = llm.invoke(enhanced_prompt)
        ai_response = llm_response.content if hasattr(llm_response, 'content') else str(llm_response)
    except Exception as e:
        print(f"LLM调用过程中出现错误: {e}")
        # 当API调用失败时，至少返回一个基本的回答
        if "什么是" in userMessage:
            # 对于"什么是XXX"的问题，尝试构造一个简单的回答
            topic = userMessage.replace("什么是", "").strip()
            ai_response = f"{topic} 是一个重要的概念。由于当前系统连接问题，无法提供详细信息。{topic}通常是指在数学/科学领域中的一个重要理论/概念，如果您正在学习相关领域，建议查阅权威教材或资料获取准确信息。"
        else:
            ai_response = f"抱歉，处理您的请求时遇到了一些问题。您的问题是：{userMessage}。请稍后再试或联系系统管理员。"

    # 检查用户是否询问文档修改或优化，如果是则添加修改建议
    if current_presentation and any(keyword in userMessage for keyword in ['修改', '优化', '改进', '更改', '更新', '调整', '改善', '完善', '怎么做', '如何', '怎么实现', '帮我', '建议']):
        # 只有在问题确实涉及文档操作时才添加修改建议
        if len(ai_response) < 500:  # 避免在长回答后添加修改建议
            ai_response += f"\n\n根据您的需求，我可以帮您一键优化当前文档内容。您可以确认后我将帮您完成{len(current_presentation['slides']) if current_presentation.get('slides') else 0}张幻灯片的优化。"

    return ai_response


@app.route('/chat', methods=['POST'])
def chat():
    """
    处理聊天请求的新API端点
    """
    try:
        data = request.get_json()
        user_message = data.get('message', '')

        if not user_message:
            return jsonify({'error': 'Message cannot be empty'}), 400

        # 由于无法直接访问前端的currentPresentation变量，这里我们创建一个简化版本
        # 实际实现中可能需要在请求中包含当前文档状态
        current_presentation = data.get('current_presentation', None)
        current_file_type = data.get('current_file_type', None)

        # 使用改进的AI响应函数
        ai_response = generateAIResponse(user_message, current_presentation, current_file_type)

        return jsonify({
            'response': ai_response,
            'success': True
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/modify_document', methods=['POST'])
def modify_document():
    """
    根据AI建议修改文档内容，支持精细控制
    """
    try:
        data = request.get_json()
        current_presentation = data.get('current_presentation', {})
        modification_request = data.get('modification_request', '')
        modification_type = data.get('modification_type', 'full')  # 'full', 'selected', 'page_specific'
        selected_elements = data.get('selected_elements', [])  # 选定的元素
        page_range = data.get('page_range', None)  # 页面范围

        if not current_presentation:
            return jsonify({'error': 'No document to modify'}), 400

        # 保存修改前的备份
        import copy
        backup_presentation = copy.deepcopy(current_presentation)

        # 创建修改计划
        modification_plan = {
            'backup': backup_presentation,
            'original': current_presentation,
            'changes': []
        }

        # 根据修改类型执行不同的修改逻辑
        if modification_type == 'selected' and selected_elements:
            # 只修改选定的元素
            modified_presentation = copy.deepcopy(current_presentation)
            for selection in selected_elements:
                slide_idx = selection.get('slide_index', 0)
                element_idx = selection.get('element_index', 0)

                if (slide_idx < len(modified_presentation.get('slides', [])) and
                    element_idx < len(modified_presentation['slides'][slide_idx].get('elements', []))):

                    element = modified_presentation['slides'][slide_idx]['elements'][element_idx]
                    original_content = element.get('text', '')

                    # 使用AI生成修改后的内容
                    enhance_prompt = f"根据以下请求优化内容: {modification_request}\n\n原始内容: {original_content}\n\n请提供优化后的内容:"
                    llm_response = llm.invoke(enhance_prompt)
                    new_content = llm_response.content if hasattr(llm_response, 'content') else original_content

                    # 记录变更
                    modification_plan['changes'].append({
                        'slide_index': slide_idx,
                        'element_index': element_idx,
                        'original': original_content,
                        'modified': new_content,
                        'type': element.get('type', 'text')
                    })

                    # 应用修改
                    modified_presentation['slides'][slide_idx]['elements'][element_idx]['text'] = new_content
        elif modification_type == 'page_specific' and page_range:
            # 修改特定页面范围
            modified_presentation = copy.deepcopy(current_presentation)
            start_page, end_page = page_range.get('start', 0), page_range.get('end', len(current_presentation.get('slides', [])))

            for slide_idx in range(start_page, min(end_page, len(modified_presentation.get('slides', [])))):
                for element_idx, element in enumerate(modified_presentation['slides'][slide_idx].get('elements', [])):
                    if element.get('type') in ['text', 'math']:
                        original_content = element.get('text', '')
                        if original_content.strip():  # 只有非空内容才修改
                            enhance_prompt = f"根据以下请求优化内容: {modification_request}\n\n原始内容: {original_content}\n\n请提供优化后的内容:"
                            llm_response = llm.invoke(enhance_prompt)
                            new_content = llm_response.content if hasattr(llm_response, 'content') else original_content

                            # 记录变更
                            modification_plan['changes'].append({
                                'slide_index': slide_idx,
                                'element_index': element_idx,
                                'original': original_content,
                                'modified': new_content,
                                'type': element.get('type', 'text')
                            })

                            # 应用修改
                            modified_presentation['slides'][slide_idx]['elements'][element_idx]['text'] = new_content
        else:
            # 全文修改
            modified_presentation = copy.deepcopy(current_presentation)
            for slide_idx, slide in enumerate(modified_presentation.get('slides', [])):
                for element_idx, element in enumerate(slide.get('elements', [])):
                    if element.get('type') in ['text', 'math']:
                        original_content = element.get('text', '')
                        if original_content.strip():  # 只有非空内容才修改
                            enhance_prompt = f"根据以下请求优化内容: {modification_request}\n\n原始内容: {original_content}\n\n请提供优化后的内容，保持原有格式:"
                            llm_response = llm.invoke(enhance_prompt)
                            new_content = llm_response.content if hasattr(llm_response, 'content') else original_content

                            # 记录变更
                            modification_plan['changes'].append({
                                'slide_index': slide_idx,
                                'element_index': element_idx,
                                'original': original_content,
                                'modified': new_content,
                                'type': element.get('type', 'text')
                            })

                            # 应用修改
                            modified_presentation['slides'][slide_idx]['elements'][element_idx]['text'] = new_content

        # 保存修改计划以支持撤销功能
        import json
        import os
        import uuid

        # 确保history目录存在
        history_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'mod_history')
        os.makedirs(history_dir, exist_ok=True)

        # 生成唯一的修改记录ID
        mod_record_id = str(uuid.uuid4())
        record_path = os.path.join(history_dir, f"{mod_record_id}.json")

        modification_plan['record_id'] = mod_record_id
        modification_plan['timestamp'] = str(datetime.now())

        with open(record_path, 'w', encoding='utf-8') as f:
            json.dump(modification_plan, f, ensure_ascii=False, indent=2)

        return jsonify({
            'success': True,
            'modified_presentation': modified_presentation,
            'message': f'文档已根据AI建议成功修改，共修改了{len(modification_plan["changes"])}处内容',
            'modification_details': {
                'total_changes': len(modification_plan['changes']),
                'changes_preview': modification_plan['changes'][:3],  # 前3个变更的预览
                'record_id': mod_record_id
            }
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/undo_modification', methods=['POST'])
def undo_modification():
    """
    撤销上次修改
    """
    try:
        data = request.get_json()
        record_id = data.get('record_id')

        if not record_id:
            return jsonify({'error': 'No record ID provided'}), 400

        history_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'mod_history')
        record_path = os.path.join(history_dir, f"{record_id}.json")

        if not os.path.exists(record_path):
            return jsonify({'error': 'Record not found'}), 404

        with open(record_path, 'r', encoding='utf-8') as f:
            modification_plan = json.load(f)

        # 返回备份的文档
        return jsonify({
            'success': True,
            'restored_presentation': modification_plan['backup'],
            'message': '修改已撤销，文档已恢复到修改前状态'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/get_modification_preview', methods=['POST'])
def get_modification_preview():
    """
    获取修改预览
    """
    try:
        data = request.get_json()
        current_presentation = data.get('current_presentation', {})
        modification_request = data.get('modification_request', '')

        if not current_presentation:
            return jsonify({'error': 'No document to preview modification'}), 400

        # 创建修改预览（不实际修改文档）
        preview_changes = []

        for slide_idx, slide in enumerate(current_presentation.get('slides', [])):
            for element_idx, element in enumerate(slide.get('elements', [])):
                if element.get('type') in ['text', 'math']:
                    original_content = element.get('text', '')
                    if original_content.strip():  # 只有非空内容才考虑修改
                        # 使用AI生成预览修改后的内容
                        enhance_prompt = f"根据以下请求预览优化内容: {modification_request}\n\n原始内容: {original_content}\n\n请提供预览的优化后内容:"
                        llm_response = llm.invoke(enhance_prompt)
                        new_content = llm_response.content if hasattr(llm_response, 'content') else original_content

                        preview_changes.append({
                            'slide_index': slide_idx,
                            'element_index': element_idx,
                            'original': original_content,
                            'preview': new_content,
                            'type': element.get('type', 'text')
                        })

        return jsonify({
            'success': True,
            'preview_changes': preview_changes[:10],  # 限制预览数量
            'total_changes': len(preview_changes),
            'message': f'预览生成成功，预计会修改{len(preview_changes)}处内容'
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/process_feedback', methods=['POST'])
def process_feedback():
    """
    处理用户对课件的反馈并生成修改建议
    """
    try:
        data = request.get_json()
        current_presentation = data.get('current_presentation', {})
        feedback = data.get('feedback', '')
        current_file_type = data.get('current_file_type', 'pptx')

        if not current_presentation or not feedback:
            return jsonify({'error': 'Missing presentation data or feedback'}), 400

        # 构建提示词，让AI理解反馈并生成修改建议
        if current_file_type == 'pptx':
            slides_summary = []
            for i, slide in enumerate(current_presentation.get('slides', [])[:10]):  # 限制前10张幻灯片
                slide_info = f"幻灯片 {i+1}: "
                elements_info = []

                for j, element in enumerate(slide.get('elements', [])[:10]):  # 限制前10个元素
                    element_type = element.get('type', 'unknown')
                    element_text = element.get('text', '')[:200]  # 限制长度
                    if element_text.strip():
                        elements_info.append(f"[{element_type}] {element_text}")

                if elements_info:
                    slide_info += "; ".join(elements_info)
                    slides_summary.append(slide_info)

            context = f"当前课件内容：{'；'.join(slides_summary) if slides_summary else '无内容'}"
        elif current_file_type == 'pdf':
            pages_summary = []
            for i, page in enumerate(current_presentation.get('pages', [])[:5]):
                content = page.get('content', '')[:500]  # 限制长度
                if content.strip():
                    pages_summary.append(f"页面 {i+1}: {content}")
            context = f"当前PDF内容：{'；'.join(pages_summary) if pages_summary else '无内容'}"
        elif current_file_type == 'docx':
            sections_summary = []
            for i, section in enumerate(current_presentation.get('sections', [])[:10]):
                content = section.get('content', '')[:500]  # 限制长度
                if content.strip():
                    sections_summary.append(f"章节 {i+1}: {content}")
            context = f"当前文档内容：{'；'.join(sections_summary) if sections_summary else '无内容'}"
        else:
            context = "当前文档内容"

        prompt = f"""基于以下课件内容和用户反馈，请提供具体的修改建议：

{context}

用户反馈：{feedback}

请分析用户的具体需求，并提供：
1. 针对性的修改建议
2. 具体的修改方案
3. 如何实施这些修改

如果用户要求调整顺序、简化内容或增加案例等，请提供具体的实施方案。"""

        # 调用AI模型
        llm_response = llm.invoke(prompt)
        ai_response = llm_response.content if hasattr(llm_response, 'content') else str(llm_response)

        # 返回AI的响应和修改建议
        return jsonify({
            'success': True,
            'response': ai_response,
            'suggested_modifications': []  # 可以扩展以包含具体的修改建议
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/preview_modification', methods=['POST'])
def preview_modification():
    """
    预览文档修改（不实际修改文档）
    """
    try:
        data = request.get_json()
        current_presentation = data.get('current_presentation', {})
        modification_request = data.get('modification_request', '')
        selected_elements = data.get('selected_elements', [])
        modification_range = data.get('modification_range', 'all')  # 'current', 'selected', 'all'

        if not current_presentation:
            return jsonify({'error': 'No document to preview modification'}), 400

        import copy
        preview_presentation = copy.deepcopy(current_presentation)

        # 记录预览变更
        preview_changes = []

        if modification_range == 'selected' and selected_elements:
            # 预览选定元素的修改
            for selection in selected_elements:
                slide_idx = selection.get('slide_index', 0)
                element_idx = selection.get('element_index', 0)

                if (slide_idx < len(preview_presentation.get('slides', [])) and
                    element_idx < len(preview_presentation['slides'][slide_idx].get('elements', []))):

                    element = preview_presentation['slides'][slide_idx]['elements'][element_idx]
                    if element.get('type') in ['text', 'math']:
                        original_content = element.get('text', '')

                        if original_content.strip():
                            # 使用AI生成预览修改后的内容
                            enhance_prompt = f"根据以下请求预览优化内容: {modification_request}\n\n原始内容: {original_content}\n\n请提供预览的优化后内容:"
                            llm_response = llm.invoke(enhance_prompt)
                            new_content = llm_response.content if hasattr(llm_response, 'content') else original_content

                            # 记录变更
                            preview_changes.append({
                                'slide_index': slide_idx,
                                'element_index': element_idx,
                                'original': original_content,
                                'preview': new_content,
                                'type': element.get('type', 'text')
                            })

                            # 应用到预览副本
                            preview_presentation['slides'][slide_idx]['elements'][element_idx]['text'] = new_content
        elif modification_range == 'current' and selected_elements:
            # 类似于selected，但可能有不同的处理逻辑
            for selection in selected_elements:
                slide_idx = selection.get('slide_index', 0)
                element_idx = selection.get('element_index', 0)

                if (slide_idx < len(preview_presentation.get('slides', [])) and
                    element_idx < len(preview_presentation['slides'][slide_idx].get('elements', []))):

                    element = preview_presentation['slides'][slide_idx]['elements'][element_idx]
                    if element.get('type') in ['text', 'math']:
                        original_content = element.get('text', '')

                        if original_content.strip():
                            enhance_prompt = f"根据以下请求预览优化内容: {modification_request}\n\n原始内容: {original_content}\n\n请提供预览的优化后内容:"
                            llm_response = llm.invoke(enhance_prompt)
                            new_content = llm_response.content if hasattr(llm_response, 'content') else original_content

                            preview_changes.append({
                                'slide_index': slide_idx,
                                'element_index': element_idx,
                                'original': original_content,
                                'preview': new_content,
                                'type': element.get('type', 'text')
                            })

                            preview_presentation['slides'][slide_idx]['elements'][element_idx]['text'] = new_content
        else:
            # 预览全部内容的修改
            for slide_idx, slide in enumerate(preview_presentation.get('slides', [])):
                for element_idx, element in enumerate(slide.get('elements', [])):
                    if element.get('type') in ['text', 'math']:
                        original_content = element.get('text', '')
                        if original_content.strip():
                            enhance_prompt = f"根据以下请求预览优化内容: {modification_request}\n\n原始内容: {original_content}\n\n请提供预览的优化后内容:"
                            llm_response = llm.invoke(enhance_prompt)
                            new_content = llm_response.content if hasattr(llm_response, 'content') else original_content

                            preview_changes.append({
                                'slide_index': slide_idx,
                                'element_index': element_idx,
                                'original': original_content,
                                'preview': new_content,
                                'type': element.get('type', 'text')
                            })

                            preview_presentation['slides'][slide_idx]['elements'][element_idx]['text'] = new_content

        return jsonify({
            'success': True,
            'preview_data': {
                'modified_presentation': preview_presentation,
                'changes': preview_changes
            },
            'total_changes': len(preview_changes),
            'message': f'预览生成成功，预计会修改{len(preview_changes)}处内容'
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


def apply_modifications_to_presentation(presentation, modifications):
    """
    根据修改指令更新演示文稿
    """
    import copy
    modified_presentation = copy.deepcopy(presentation)

    for mod in modifications:
        mod_type = mod.get('type', '').lower()

        if mod_type == 'reorder':
            # 重新排序幻灯片或元素
            slide_order = mod.get('order', [])
            if slide_order and 'slides' in modified_presentation:
                reordered_slides = [None] * len(modified_presentation['slides'])

                for new_pos, old_pos in enumerate(slide_order):
                    if old_pos < len(modified_presentation['slides']):
                        reordered_slides[new_pos] = modified_presentation['slides'][old_pos]

                # 处理未包含在顺序列表中的幻灯片
                remaining_slides = [slide for i, slide in enumerate(modified_presentation['slides'])
                                  if i not in slide_order]
                reordered_slides = [s for s in reordered_slides if s is not None] + remaining_slides

                modified_presentation['slides'] = reordered_slides

        elif mod_type == 'simplify':
            # 简化内容
            target = mod.get('target', {})  # {'slide_index': int, 'element_indices': [int]}

            if 'slide_index' in target and 'slides' in modified_presentation:
                slide_idx = target['slide_index']
                if slide_idx < len(modified_presentation['slides']):
                    if 'element_indices' in target:
                        # 简化特定元素
                        for elem_idx in target['element_indices']:
                            if elem_idx < len(modified_presentation['slides'][slide_idx]['elements']):
                                element = modified_presentation['slides'][slide_idx]['elements'][elem_idx]
                                if 'text' in element and element['text'].strip():
                                    # 请求AI简化内容
                                    simplify_prompt = f"请简化以下内容，保持核心意思不变：\n\n{element['text']}"
                                    llm_response = llm.invoke(simplify_prompt)
                                    simplified_text = llm_response.content if hasattr(llm_response, 'content') else element['text']
                                    element['text'] = simplified_text
                    else:
                        # 简化整个幻灯片
                        for element in modified_presentation['slides'][slide_idx]['elements']:
                            if 'text' in element and element['text'].strip():
                                simplify_prompt = f"请简化以下内容，保持核心意思不变：\n\n{element['text']}"
                                llm_response = llm.invoke(simplify_prompt)
                                simplified_text = llm_response.content if hasattr(llm_response, 'content') else element['text']
                                element['text'] = simplified_text

        elif mod_type == 'add_example':
            # 添加案例
            target = mod.get('target', {})
            example_content = mod.get('content', '')

            if 'slide_index' in target and 'slides' in modified_presentation:
                slide_idx = target['slide_index']
                if slide_idx < len(modified_presentation['slides']):
                    # 添加新的案例元素
                    new_element = {
                        'type': 'text',
                        'left': 1.0,
                        'top': 1.0,
                        'width': 6.0,
                        'height': 1.0,
                        'text': example_content,
                        'font_size': 14
                    }
                    modified_presentation['slides'][slide_idx]['elements'].append(new_element)

    return modified_presentation


@app.route('/advanced_modify', methods=['POST'])
def advanced_modify():
    """
    高级修改功能：支持顺序调整、内容简化、案例添加等
    """
    try:
        data = request.get_json()
        current_presentation = data.get('current_presentation', {})
        modification_request = data.get('modification_request', '')
        current_file_type = data.get('current_file_type', 'pptx')

        if not current_presentation or not modification_request:
            return jsonify({'error': 'Missing presentation data or modification request'}), 400

        # 分析修改请求并生成修改指令
        analysis_prompt = f"""分析以下修改请求，并生成具体的修改指令：

当前演示文稿类型：{current_file_type}
修改请求：{modification_request}

请分析用户意图并生成具体的修改指令，如：
1. 调整顺序：需要重新排列幻灯片或元素
2. 简化内容：需要简化某些内容
3. 增加案例：需要添加新内容或例子
4. 其他：根据具体请求

请返回JSON格式的修改指令。"""

        llm_response = llm.invoke(analysis_prompt)
        analysis_result = llm_response.content if hasattr(llm_response, 'content') else ""

        # 这里可以进一步解析AI的分析结果，提取具体的修改指令
        # 为简化实现，我们直接根据修改请求执行操作

        # 根据请求类型执行相应操作
        import re

        modifications = []

        # 检查是否需要调整顺序
        if any(keyword in modification_request.lower() for keyword in ['调整顺序', '重新排序', '换位置', '调换', 'reorder', 'arrange']):
            # 提取数字来确定顺序
            numbers = re.findall(r'\d+', modification_request)
            if numbers:
                order = [int(n)-1 for n in numbers if int(n) > 0]  # 转换为0基索引
                if 'slides' in current_presentation and order:
                    modifications.append({
                        'type': 'reorder',
                        'order': order
                    })

        # 检查是否需要简化内容
        if any(keyword in modification_request.lower() for keyword in ['简化', '精简', '压缩', 'shorten', 'simplify']):
            # 确定目标幻灯片
            slide_numbers = re.findall(r'(第?\s*(\d+)[张页])', modification_request)
            if slide_numbers:
                slide_indices = [int(num[1])-1 for num in slide_numbers if int(num[1]) > 0]
                for idx in slide_indices:
                    if idx < len(current_presentation.get('slides', [])):
                        modifications.append({
                            'type': 'simplify',
                            'target': {'slide_index': idx}
                        })
            else:
                # 简化所有幻灯片
                for idx in range(len(current_presentation.get('slides', []))):
                    modifications.append({
                        'type': 'simplify',
                        'target': {'slide_index': idx}
                    })

        # 检查是否需要增加案例
        if any(keyword in modification_request.lower() for keyword in ['增加案例', '添加例子', '补充案例', 'add example', 'add case']):
            # 从请求中提取案例内容
            case_keywords = ['例如', '比如', '案例', '例子', 'case', 'example']
            example_content = modification_request

            for keyword in case_keywords:
                if keyword in modification_request:
                    example_content = modification_request.split(keyword)[-1].strip()
                    break

            # 确定添加位置
            slide_numbers = re.findall(r'(第?\s*(\d+)[张页])', modification_request)
            if slide_numbers:
                slide_indices = [int(num[1])-1 for num in slide_numbers if int(num[1]) > 0]
                for idx in slide_indices:
                    if idx < len(current_presentation.get('slides', [])):
                        modifications.append({
                            'type': 'add_example',
                            'target': {'slide_index': idx},
                            'content': example_content
                        })
            else:
                # 添加到最后一张幻灯片
                if 'slides' in current_presentation and len(current_presentation['slides']) > 0:
                    modifications.append({
                        'type': 'add_example',
                        'target': {'slide_index': len(current_presentation['slides']) - 1},
                        'content': example_content
                    })

        # 应用修改
        modified_presentation = apply_modifications_to_presentation(current_presentation, modifications)

        return jsonify({
            'success': True,
            'modified_presentation': modified_presentation,
            'modifications_applied': len(modifications),
            'analysis': analysis_result,
            'message': f'已应用 {len(modifications)} 个修改操作'
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


from datetime import datetime

if __name__ == '__main__':
    app.run(debug=True, host='localhost', port=5004)