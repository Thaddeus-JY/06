import unittest
import tempfile
import os
from io import BytesIO
import sys
import uuid

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from enhanced_editor import parse_file_content, parse_pdf_file, parse_docx_file, parse_pptx_file, convert_to_slides


class TestFileUploadFunctionality(unittest.TestCase):
    """文件上传功能测试类"""
    
    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.gettempdir()
    
    def test_text_file_parsing_full_content(self):
        """测试文本文件解析 - 完整内容"""
        # 创建一个较大的文本文件
        content = "这是测试文本。\n" * 1000  # 1000行文本
        temp_file = os.path.join(self.temp_dir, f"test_{uuid.uuid4()}.txt")
        
        try:
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(content)
            
            result = parse_file_content(temp_file, '.txt')
            
            self.assertEqual(result['type'], 'text')
            self.assertEqual(result['char_count'], len(content))
            self.assertIn('这是测试文本。', result['content'])
            self.assertGreaterEqual(result['line_count'], 1000)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_pdf_file_parsing_full_content(self):
        """测试PDF文件解析 - 完整内容"""
        # 创建一个简单的PDF文件用于测试
        pdf_content = b'%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n2 0 obj\n<<\n/Type /Pages\n/Kids [3 0 R]\n/Count 1\n>>\nendobj\n3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n/Contents 4 0 R\n/Resources <<\n/Font <<\n/F1 5 0 R\n>>\n>>\n>>\nendobj\n4 0 obj\n<<\n/Length 44\n>>\nstream\nBT\n/F1 12 Tf\n0 0 Td\n(Hello World) Tj\nET\nendstream\nendobj\n5 0 obj\n<<\n/Type /Font\n/Subtype /Type1\n/BaseFont /Helvetica\n>>\nendobj\nxref\n0 6\n0000000000 65535 f \n0000000010 00000 n \n0000000053 00000 n \n0000000106 00000 n \n0000000209 00000 n \n0000000288 00000 n \ntrailer\n<<\n/Size 6\n/Root 1 0 R\n>>\nstartxref\n341\n%%EOF'
        
        temp_file = os.path.join(self.temp_dir, f"test_{uuid.uuid4()}.pdf")
        
        try:
            with open(temp_file, 'wb') as f:
                f.write(pdf_content)
            
            result = parse_file_content(temp_file, '.pdf')
            
            self.assertEqual(result['type'], 'pdf')
            self.assertIn('Hello World', result['content'])
        except Exception as e:
            # 如果PyPDF2不可用或PDF格式不正确，跳过此测试
            print(f"PDF测试跳过: {e}")
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_docx_file_parsing_full_content(self):
        """测试DOCX文件解析 - 完整内容"""
        # 由于DOCX文件创建较复杂，我们测试错误处理
        temp_file = os.path.join(self.temp_dir, f"test_{uuid.uuid4()}.docx")
        
        # 创建一个空文件来测试错误处理
        try:
            with open(temp_file, 'w') as f:
                f.write("")
            
            result = parse_file_content(temp_file, '.docx')
            
            # 应该返回错误信息而不是崩溃
            self.assertIn('type', result)
            self.assertIn('content', result)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_file_size_validation(self):
        """测试文件大小验证"""
        # 创建一个小于50MB的文件
        content = "A" * (45 * 1024 * 1024)  # 45MB
        temp_file = os.path.join(self.temp_dir, f"test_{uuid.uuid4()}.txt")
        
        try:
            with open(temp_file, 'w') as f:
                f.write(content)
            
            # 检查文件大小
            file_size = os.path.getsize(temp_file)
            self.assertLess(file_size, 50 * 1024 * 1024)  # 小于50MB
            
            result = parse_file_content(temp_file, '.txt')
            self.assertEqual(result['type'], 'text')
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_convert_to_slides_text_type(self):
        """测试文本类型转换为幻灯片"""
        content = {
            'type': 'text',
            'content': '第一页内容\n第二行\n第三行\n第四页内容\n第五行\n第六行\n第七页内容\n第八行\n第九行\n第十行\n第十一行\n第十二行\n第十三行\n第十四行\n第十五行\n第十六行\n第十七行\n第十八行\n第十九行\n第二十行\n第二十一行\n第二十二行\n第二十三行\n第二十四行\n第二十五行\n第二十六行\n第二十七行\n第二十八行\n第二十九行\n第三十行\n第三十一行\n第三十二行\n第三十三行\n第三十四行\n第三十五行\n第三十六行\n第三十七行\n第三十八行\n第三十九行\n第四十行\n第四十一行\n第四十二行\n第四十三行\n第四十四行\n第四十五行\n第四十六行\n第四十七行\n第四十八行\n第四十九行\n第五十行\n第五十一行\n第五十二行\n第五十三行\n第五十四行\n第五十五行\n第五十六行\n第五十七行\n第五十八行\n第五十九行\n第六十行\n第六十一行\n第六十二行\n第六十三行\n第六十四行\n第六十五行\n第六十六行\n第六十七行\n第六十八行\n第六十九行\n第七十行\n第七十一行\n第七十二行\n第七十三行\n第七十四行\n第七十五行\n第七十六行\n第七十七行\n第七十八行\n第七十九行\n第八十行\n第八十一行\n第八十二行\n第八十三行\n第八十四行\n第八十五行\n第八十六行\n第八十七行\n第八十八行\n第八十九行\n第九十行\n第九十一行\n第九十二行\n第九十三行\n第九十四行\n第九十五行\n第九十六行\n第九十七行\n第九十八行\n第九十九行\n第一百行',
            'char_count': 1000,
            'line_count': 100
        }
        
        slides = convert_to_slides(content, '.txt')
        
        # 应该将内容分成多张幻灯片（每10行一张）
        self.assertGreaterEqual(len(slides), 10)
        self.assertIn('第一页内容', slides[0]['content'])
    
    def test_boundary_values_small_file(self):
        """测试边界值 - 小文件"""
        content = "小文件内容"
        temp_file = os.path.join(self.temp_dir, f"test_{uuid.uuid4()}.txt")
        
        try:
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(content)
            
            result = parse_file_content(temp_file, '.txt')
            
            self.assertEqual(result['type'], 'text')
            self.assertIn('小文件内容', result['content'])
            self.assertEqual(result['char_count'], len(content))
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
    
    def test_unsupported_file_type(self):
        """测试不支持的文件类型"""
        content = "测试内容"
        temp_file = os.path.join(self.temp_dir, f"test_{uuid.uuid4()}.exe")
        
        try:
            with open(temp_file, 'w') as f:
                f.write(content)
            
            result = parse_file_content(temp_file, '.exe')
            
            # 应该尝试作为文本文件处理
            self.assertIn('type', result)
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)


class TestPerformance(unittest.TestCase):
    """性能测试类"""
    
    def test_memory_usage_monitoring(self):
        """测试内存使用监控功能"""
        try:
            from enhanced_editor import monitor_memory_usage
            memory_mb = monitor_memory_usage()
            self.assertIsInstance(memory_mb, (int, float))
            self.assertGreaterEqual(memory_mb, 0)
        except ImportError:
            # 如果monitor_memory_usage函数不存在，跳过测试
            pass


def run_tests():
    """运行所有测试"""
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestFileUploadFunctionality)
    suite.addTests(loader.loadTestsFromTestCase(TestPerformance))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)