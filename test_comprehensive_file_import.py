"""
文件导入功能自动化测试套件
"""
import unittest
import tempfile
import os
import sys
import json
from io import BytesIO
import zipfile

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from enhanced_editor import parse_file_content
from file_import_diagnostics import defect_kb, validate_file_format


class TestFileImportFunctionality(unittest.TestCase):
    """文件导入功能测试类"""
    
    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.gettempdir()
    
    def test_pdf_normal_file(self):
        """测试正常PDF文件解析"""
        # 创建一个简单的PDF文件
        pdf_content = b'%PDF-1.4\n%\xc3\xa4\xc3\xbc\xc3\xb6\n1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n2 0 obj\n<<\n/Type /Pages\n/Kids [3 0 R]\n/Count 1\n>>\nendobj\n3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n/Contents 4 0 R\n/Resources <<\n/Font <<\n/F1 5 0 R\n>>\n>>\n>>\nendobj\n4 0 obj\n<<\n/Length 44\n>>\nstream\nBT\n/F1 12 Tf\n0 0 Td\n(Hello World) Tj\nET\nendstream\nendobj\n5 0 obj\n<<\n/Type /Font\n/Subtype /Type1\n/BaseFont /Helvetica\n>>\nendobj\nxref\n0 6\n0000000000 65535 f \n0000000010 00000 n \n0000000053 00000 n \n0000000106 00000 n \n0000000209 00000 n \n0000000288 00000 n \ntrailer\n<<\n/Size 6\n/Root 1 0 R\n>>\nstartxref\n341\n%%EOF'
        
        temp_file = os.path.join(self.temp_dir, 'test_normal.pdf')
        
        try:
            with open(temp_file, 'wb') as f:
                f.write(pdf_content)
            
            result = parse_file_content(temp_file, '.pdf')
            
            # 验证结果
            self.assertEqual(result['type'], 'pdf')
            self.assertIn('Hello World', result.get('content', ''))
            self.assertGreater(result.get('total_pages', 0), 0)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_pdf_corrupted_file(self):
        """测试损坏PDF文件的容错处理"""
        temp_file = os.path.join(self.temp_dir, 'test_corrupted.pdf')
        
        try:
            with open(temp_file, 'w') as f:
                f.write("This is not a valid PDF file")
            
            result = parse_file_content(temp_file, '.pdf')
            
            # 验证错误处理
            self.assertEqual(result['type'], 'pdf')
            self.assertIn('error', result)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_docx_normal_file(self):
        """测试正常DOCX文件解析"""
        temp_file = os.path.join(self.temp_dir, 'test_normal.docx')
        
        try:
            # 创建一个基本的docx文件
            with zipfile.ZipFile(temp_file, 'w') as zf:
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
            
            result = parse_file_content(temp_file, '.docx')
            
            # 验证结果
            self.assertEqual(result['type'], 'word')
            if 'error' not in result:
                self.assertGreater(result.get('char_count', 0), 0)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_pptx_normal_file(self):
        """测试正常PPTX文件解析"""
        temp_file = os.path.join(self.temp_dir, 'test_normal.pptx')
        
        try:
            # 创建一个基本的pptx文件
            with zipfile.ZipFile(temp_file, 'w') as zf:
                # 添加基本的XML文件
                pres_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <p:sldMasterIdLst>
    <p:sldMasterId id="2147483648" r:id="rId1"/>
  </p:sldMasterIdLst>
  <p:sldIdLst>
    <p:sldId id="256" r:id="rId2"/>
  </p:sldIdLst>
  <p:sldSz cx="9144000" cy="6858000"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>'''
                
                slide_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:sp>
        <p:txBody>
          <a:p>
            <a:r>
              <a:t>测试幻灯片</a:t>
            </a:r>
          </a:p>
        </p:txBody>
      </p:sp>
    </p:spTree>
  </p:cSld>
</p:sld>'''
                
                rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>
</Relationships>'''
                
                # 添加必需的文件
                zf.writestr('[Content_Types].xml', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
</Types>''')
                
                zf.writestr('_rels/.rels', rels_xml)
                zf.writestr('ppt/_rels/presentation.xml.rels', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>
</Relationships>''')
                zf.writestr('ppt/presentation.xml', pres_xml)
                zf.writestr('ppt/slides/slide1.xml', slide_xml)
            
            result = parse_file_content(temp_file, '.pptx')
            
            # 验证结果
            self.assertEqual(result['type'], 'powerpoint')
            if 'error' not in result:
                self.assertGreater(result.get('total_slides', 0), 0)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_text_file_encoding_fallback(self):
        """测试文本文件编码回退机制"""
        temp_file = os.path.join(self.temp_dir, 'test_encoding.txt')
        
        try:
            # 使用不同编码写入内容
            content = "这是一段包含中文的测试文本"
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(content)
            
            result = parse_file_content(temp_file, '.txt')
            
            # 验证结果
            self.assertEqual(result['type'], 'text')
            self.assertIn('encoding_used', result)
            self.assertIn(content, result.get('content', ''))
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_file_format_validation(self):
        """测试文件格式验证功能"""
        temp_file = os.path.join(self.temp_dir, 'fake_pdf.pdf')
        
        try:
            with open(temp_file, 'w') as f:
                f.write("This is not a PDF file")
            
            is_valid, msg = validate_file_format(temp_file, '.pdf')
            
            # 验证格式检测
            self.assertFalse(is_valid)
            self.assertIn('Invalid PDF signature', msg)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_large_file_handling(self):
        """测试大文件处理能力"""
        temp_file = os.path.join(self.temp_dir, 'large_text.txt')
        
        try:
            # 创建一个较大的文本文件
            large_content = "这是一行测试文本\n" * 10000  # 10000行
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(large_content)
            
            result = parse_file_content(temp_file, '.txt')
            
            # 验证结果
            self.assertEqual(result['type'], 'text')
            self.assertGreater(result.get('char_count', 0), 0)
            self.assertGreater(result.get('line_count', 0), 0)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)


class TestDefectKnowledgeBase(unittest.TestCase):
    """缺陷知识库测试类"""
    
    def test_defect_logging(self):
        """测试缺陷记录功能"""
        # 清空现有记录
        defect_kb.defects = []
        
        # 添加一个测试缺陷
        defect_kb.add_defect(
            file_id='test_file',
            extension='.pdf',
            version='1.0',
            error_code='ValueError',
            stack_trace='Test stack trace',
            memory_peak_mb=10.5
        )
        
        # 验证记录已添加
        self.assertEqual(len(defect_kb.defects), 1)
        self.assertEqual(defect_kb.defects[0]['file_id'], 'test_file')
        self.assertEqual(defect_kb.defects[0]['extension'], '.pdf')
    
    def test_search_by_extension(self):
        """测试按扩展名搜索功能"""
        # 清空现有记录
        defect_kb.defects = []
        
        # 添加测试记录
        defect_kb.add_defect('test1', '.pdf', '1.0', 'Error', 'Trace', 5.0)
        defect_kb.add_defect('test2', '.docx', '1.0', 'Error', 'Trace', 5.0)
        defect_kb.add_defect('test3', '.pdf', '1.0', 'Error', 'Trace', 5.0)
        
        # 搜索PDF类型的缺陷
        pdf_defects = defect_kb.search_by_extension('.pdf')
        self.assertEqual(len(pdf_defects), 2)
        
        # 搜索DOCX类型的缺陷
        docx_defects = defect_kb.search_by_extension('.docx')
        self.assertEqual(len(docx_defects), 1)


def run_comprehensive_tests():
    """运行综合测试"""
    # 创建测试套件
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # 添加所有测试类
    suite.addTests(loader.loadTestsFromTestCase(TestFileImportFunctionality))
    suite.addTests(loader.loadTestsFromTestCase(TestDefectKnowledgeBase))
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # 输出测试摘要
    print(f"\n{'='*50}")
    print("测试摘要:")
    print(f"运行测试数: {result.testsRun}")
    print(f"失败数: {len(result.failures)}")
    print(f"错误数: {len(result.errors)}")
    print(f"成功率: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.2f}%")
    
    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_comprehensive_tests()
    exit(0 if success else 1)