"""
文件导入功能修复验证脚本
"""
import os
import sys
import tempfile
import json
from io import BytesIO

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from enhanced_editor import parse_file_content
from file_import_diagnostics import defect_kb

def test_file_parsing():
    """测试文件解析功能"""
    print("开始测试文件解析功能...")
    
    # 测试正常PDF
    print("\n1. 测试正常PDF文件...")
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.pdf', delete=False) as f:
            f.write("%PDF-1.4\\n1 0 obj\\n<<\\n/Type /Catalog\\n/Pages 2 0 R\\n>>\\nendobj\\n2 0 obj\\n<<\\n/Type /Pages\\n/Kids [3 0 R]\\n/Count 1\\n>>\\nendobj\\n3 0 obj\\n<<\\n/Type /Page\\n/Parent 2 0 R\\n/MediaBox [0 0 612 792]\\n/Contents 4 0 R\\n/Resources <<\\n/Font <<\\n/F1 5 0 R\\n>>\\n>>\\n>>\\nendobj\\n4 0 obj\\n<<\\n/Length 44\\n>>\\nstream\\nBT\\n/F1 12 Tf\\n0 0 Td\\n(Hello World) Tj\\nET\\nendstream\\nendobj\\n5 0 obj\\n<<\\n/Type /Font\\n/Subtype /Type1\\n/BaseFont /Helvetica\\n>>\\nendobj\\nxref\\n0 6\\n0000000000 65535 f \\n0000000010 00000 n \\n0000000053 00000 n \\n0000000106 00000 n \\n0000000209 00000 n \\n0000000288 00000 n \\ntrailer\\n<<\\n/Size 6\\n/Root 1 0 R\\n>>\\nstartxref\\n341\\n%%EOF")
            pdf_path = f.name
        
        result = parse_file_content(pdf_path, '.pdf')
        print(f"PDF解析结果: {result.get('type', 'unknown')}, 错误: {result.get('error', 'None')}")
        os.unlink(pdf_path)
    except Exception as e:
        print(f"PDF测试出错: {str(e)}")
    
    # 测试正常TXT
    print("\n2. 测试正常TXT文件...")
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write("这是一段测试文本。\\n包含中文和English。\\n还有数字123456。")
            txt_path = f.name
        
        result = parse_file_content(txt_path, '.txt')
        print(f"TXT解析结果: {result.get('type', 'unknown')}, 内容长度: {result.get('char_count', 0)}")
        os.unlink(txt_path)
    except Exception as e:
        print(f"TXT测试出错: {str(e)}")
    
    # 测试正常DOCX (创建一个简单的)
    print("\n3. 测试正常DOCX文件...")
    try:
        # 创建一个简单的docx文件（实际上是ZIP格式）
        import zipfile
        import xml.etree.ElementTree as ET
        
        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as f:
            docx_path = f.name
        
        # 创建一个基本的docx结构
        with zipfile.ZipFile(docx_path, 'w') as zf:
            # 添加基本的XML文件
            doc_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p>
      <w:r>
        <w:t>这是一个测试文档</w:t>
      </w:r>
    </w:p>
  </w:body>
</w:document>'''
            
            rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''
            
            # 添加必需的文件
            zf.writestr('[Content_Types].xml', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>''')
            
            zf.writestr('_rels/.rels', rels_xml)
            zf.writestr('word/_rels/document.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>')
            zf.writestr('word/document.xml', doc_xml)
        
        result = parse_file_content(docx_path, '.docx')
        print(f"DOCX解析结果: {result.get('type', 'unknown')}, 错误: {result.get('error', 'None')}")
        os.unlink(docx_path)
    except Exception as e:
        print(f"DOCX测试出错: {str(e)}")
    
    # 测试损坏的文件
    print("\n4. 测试损坏的文件...")
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.pdf', delete=False) as f:
            f.write("这不是一个有效的PDF文件")
            corrupted_path = f.name
        
        result = parse_file_content(corrupted_path, '.pdf')
        print(f"损坏文件解析结果: {result.get('type', 'unknown')}, 错误: {result.get('error', 'None')}")
        os.unlink(corrupted_path)
    except Exception as e:
        print(f"损坏文件测试出错: {str(e)}")
    
    # 显示缺陷知识库统计
    print(f"\n5. 缺陷知识库统计:")
    stats = defect_kb.get_statistics()
    print(json.dumps(stats, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    test_file_parsing()