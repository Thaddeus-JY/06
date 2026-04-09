"""
PPTX图片处理修复验证脚本
"""

import os
import tempfile
from pptx import Presentation
from pptx.util import Inches
from pptx.enum.shapes import MSO_SHAPE
import base64
from enhanced_editor import parse_pptx_file


def create_test_ppt_with_image():
    """创建一个包含图片的测试PPT文件"""
    # 创建一个简单的PPT
    prs = Presentation()
    
    # 添加标题幻灯片
    title_slide_layout = prs.slide_layouts[0]
    slide = prs.slides.add_slide(title_slide_layout)
    title = slide.shapes.title
    subtitle = slide.placeholders[1]
    
    title.text = "测试幻灯片"
    subtitle.text = "包含图片的PPTX文件"
    
    # 添加内容幻灯片
    content_slide_layout = prs.slide_layouts[5]  # 空白布局
    slide = prs.slides.add_slide(content_slide_layout)
    
    # 添加标题
    title = slide.shapes.title
    title.text = "图片幻灯片"
    
    # 创建一个简单的图片（使用Python-pillow创建）
    try:
        from PIL import Image, ImageDraw
        import io
        
        # 创建一个简单的图像
        img = Image.new('RGB', (400, 300), color='red')
        draw = ImageDraw.Draw(img)
        draw.ellipse([50, 50, 350, 250], fill='blue')
        draw.text((150, 150), "TEST", fill='white')
        
        # 保存到字节流
        img_io = io.BytesIO()
        img.save(img_io, format='PNG')
        img_io.seek(0)
        
        # 添加图片到幻灯片
        left = Inches(2)
        top = Inches(2)
        width = Inches(4)
        height = Inches(3)
        
        slide.shapes.add_picture(img_io, left, top, width, height)
        
    except ImportError:
        # 如果没有PIL，添加一个占位符形状
        left = Inches(2)
        top = Inches(2)
        width = Inches(4)
        height = Inches(3)
        shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
        shape.text = "图片占位符"
    
    # 保存到临时文件
    temp_file = tempfile.NamedTemporaryFile(suffix='.pptx', delete=False)
    prs.save(temp_file.name)
    temp_file.close()
    
    return temp_file.name


def test_image_parsing():
    """测试图片解析功能"""
    print("创建测试PPTX文件...")
    test_file = create_test_ppt_with_image()
    
    print(f"测试文件: {test_file}")
    
    try:
        print("开始解析PPTX文件...")
        result = parse_pptx_file(test_file)
        
        print(f"解析结果类型: {result.get('type', 'unknown')}")
        print(f"幻灯片数量: {result.get('total_slides', 0)}")
        print(f"字符数: {result.get('char_count', 0)}")
        
        if 'error' in result:
            print(f"错误信息: {result['error']}")
        else:
            print("解析成功!")
            
            # 检查是否有图片
            total_images = 0
            for i, slide in enumerate(result.get('slides', [])):
                slide_images = len(slide.get('images', []))
                total_images += slide_images
                print(f"幻灯片 {i+1} 包含 {slide_images} 个图片")
                
                # 检查图片数据
                for j, img in enumerate(slide.get('images', [])):
                    has_data = bool(img.get('base64_data'))
                    print(f"  图片 {j+1}: 格式={img.get('format')}, 有数据={has_data}")
            
            print(f"总共找到 {total_images} 个图片")
            
            if total_images > 0:
                print("✅ 图片解析功能正常工作!")
            else:
                print("⚠️  未找到图片，但解析过程无错误")
        
        return result
        
    except Exception as e:
        print(f"解析过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
        return {'error': str(e)}
    
    finally:
        # 清理临时文件
        try:
            os.unlink(test_file)
            print(f"已清理测试文件: {test_file}")
        except:
            pass


def test_corrupted_pptx():
    """测试损坏PPTX文件的处理"""
    print("\n创建模拟损坏的PPTX文件进行测试...")
    
    # 创建一个基本的ZIP文件，模拟损坏的PPTX
    import zipfile
    
    temp_corrupted = tempfile.NamedTemporaryFile(suffix='.pptx', delete=False)
    temp_corrupted.close()
    
    # 创建一个包含基本结构但可能损坏的PPTX文件
    with zipfile.ZipFile(temp_corrupted.name, 'w') as zf:
        # 添加基本文件
        zf.writestr('[Content_Types].xml', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
</Types>''')
        
        zf.writestr('ppt/presentation.xml', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldMasterIdLst>
    <p:sldMasterId id="2147483648" r:id="rId1"/>
  </p:sldMasterIdLst>
  <p:sldIdLst>
    <p:sldId id="256" r:id="rId2"/>
  </p:sldIdLst>
  <p:sldSz cx="9144000" cy="6858000"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>''')
        
        zf.writestr('ppt/slides/slide1.xml', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld name="Slide1">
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
              <a:t>损坏文件测试</a:t>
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
</p:sld>''')
        
        zf.writestr('ppt/_rels/presentation.xml.rels', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>
</Relationships>''')
    
    print(f"测试损坏文件: {temp_corrupted.name}")
    
    try:
        result = parse_pptx_file(temp_corrupted.name)
        print(f"损坏文件解析结果: {result.get('type', 'unknown')}")
        print(f"幻灯片数量: {result.get('total_slides', 0)}")
        
        if 'error' in result:
            print(f"错误信息: {result['error']}")
        else:
            print("✅ 即使文件结构不完整也能解析!")
            
        return result
        
    except Exception as e:
        print(f"处理损坏文件时发生错误: {e}")
        return {'error': str(e)}
    
    finally:
        # 清理临时文件
        try:
            os.unlink(temp_corrupted.name)
            print(f"已清理损坏测试文件: {temp_corrupted.name}")
        except:
            pass


if __name__ == "__main__":
    print("PPTX图片处理修复验证")
    print("="*50)
    
    # 测试正常图片PPT
    normal_result = test_image_parsing()
    
    # 测试损坏文件处理
    corrupted_result = test_corrupted_pptx()
    
    print("\n验证完成!")
    print("如果以上测试没有报错，说明图片解析功能已修复。")