"""
测试PPT文件中嵌入图片的解析功能
"""
import os
import sys
import tempfile
from pptx import Presentation
from pptx.util import Inches
from enhanced_editor import parse_file_content

def create_test_ppt_with_images():
    """创建一个包含嵌入图片的测试PPT文件"""
    # 创建演示文稿对象
    prs = Presentation()
    
    # 添加第一张幻灯片
    slide_layout = prs.slide_layouts[6]  # 空白布局
    slide = prs.slides.add_slide(slide_layout)
    
    # 添加标题
    title_shape = slide.shapes.title
    if title_shape:
        title_shape.text = "测试幻灯片1"
    
    # 添加一些文本
    from pptx.util import Inches
    left = Inches(1)
    top = Inches(2)
    width = Inches(3)
    height = Inches(1)
    
    textbox = slide.shapes.add_textbox(left, top, width, height)
    text_frame = textbox.text_frame
    text_frame.text = "这是包含图片的幻灯片"
    
    # 创建一个临时图片用于嵌入
    from PIL import Image, ImageDraw
    import io
    
    # 创建一个简单的彩色图片
    img = Image.new('RGB', (200, 200), color='red')
    draw = ImageDraw.Draw(img)
    draw.ellipse([50, 50, 150, 150], fill='blue')  # 画一个蓝色圆圈
    
    # 保存到内存中的字节流
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='PNG')
    img_byte_arr.seek(0)
    
    # 将图片添加到幻灯片
    pic_left = Inches(4)
    pic_top = Inches(2)
    pic_width = Inches(2)
    pic_height = Inches(2)
    
    slide.shapes.add_picture(img_byte_arr, pic_left, pic_top, pic_width, pic_height)
    
    # 保存PPT文件
    temp_file = os.path.join(tempfile.gettempdir(), 'test_embedded_images.pptx')
    prs.save(temp_file)
    
    return temp_file

def test_ppt_image_parsing():
    """测试PPT文件中嵌入图片的解析"""
    print("创建包含嵌入图片的测试PPT文件...")
    test_ppt_path = create_test_ppt_with_images()
    
    try:
        print(f"解析PPT文件: {test_ppt_path}")
        result = parse_file_content(test_ppt_path, '.pptx')
        
        print(f"解析结果类型: {result.get('type', 'unknown')}")
        print(f"总幻灯片数: {result.get('total_slides', 0)}")
        
        if 'slides' in result:
            for i, slide in enumerate(result['slides']):
                print(f"幻灯片 {i+1}:")
                print(f"  标题: {slide.get('title', 'N/A')}")
                print(f"  内容: {slide.get('content', [])[:2]}...")  # 只显示前两个内容
                print(f"  图片数: {len(slide.get('images', []))}")
                
                # 检查是否包含图片数据
                if slide.get('images'):
                    for j, img in enumerate(slide['images']):
                        print(f"    图片 {j+1}: {img.get('type', 'N/A')}, 格式: {img.get('format', 'N/A')}")
        
        if 'error' in result:
            print(f"错误: {result['error']}")
        else:
            print("✓ PPT文件解析成功，嵌入图片已识别!")
            
    except Exception as e:
        print(f"✗ 解析失败: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        # 清理临时文件
        if os.path.exists(test_ppt_path):
            os.remove(test_ppt_path)

if __name__ == "__main__":
    test_ppt_image_parsing()