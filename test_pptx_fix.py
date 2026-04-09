"""
PPT文件处理问题的最小可复现测试用例
用于验证PPT文件导入和解析功能
"""

import os
import tempfile
import zipfile
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
import json
from enhanced_editor import parse_pptx_file


def create_test_pptx_file():
    """创建一个测试PPTX文件"""
    # 创建一个简单的PPTX文件
    prs = Presentation()
    
    # 添加标题幻灯片
    title_slide_layout = prs.slide_layouts[0]
    slide = prs.slides.add_slide(title_slide_layout)
    title = slide.shapes.title
    subtitle = slide.placeholders[1]
    
    title.text = "测试幻灯片"
    subtitle.text = "这是一个用于测试的PPTX文件"
    
    # 添加内容幻灯片
    content_slide_layout = prs.slide_layouts[1]
    slide = prs.slides.add_slide(content_slide_layout)
    
    title = slide.shapes.title
    title.text = "内容幻灯片"
    
    # 添加文本框
    left = Inches(1)
    top = Inches(2)
    width = Inches(8)
    height = Inches(1)
    textbox = slide.shapes.add_textbox(left, top, width, height)
    text_frame = textbox.text_frame
    text_frame.text = "这是测试内容"
    
    # 添加一些格式化文本
    p = text_frame.add_paragraph()
    p.text = "这是第二段文本"
    p.font.size = Pt(14)  # 使用Pt单位
    p.font.color.rgb = RGBColor(0, 0, 255)  # 蓝色
    
    # 保存到临时文件
    temp_file = tempfile.NamedTemporaryFile(suffix='.pptx', delete=False)
    prs.save(temp_file.name)
    temp_file.close()
    
    return temp_file.name


def create_corrupted_pptx_file():
    """创建一个损坏的PPTX文件用于测试修复功能"""
    # 创建一个临时目录
    temp_dir = tempfile.mkdtemp()
    
    # 创建基本的PPTX结构
    ppt_dir = os.path.join(temp_dir, 'ppt')
    os.makedirs(ppt_dir, exist_ok=True)
    
    # 创建一个基本的presentation.xml
    pres_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" 
               xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" 
               xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldMasterIdLst>
    <p:sldMasterId id="2147483648" r:id="rId1"/>
  </p:sldMasterIdLst>
  <p:sldIdLst>
    <p:sldId id="256" r:id="rId2"/>
  </p:sldIdLst>
  <p:sldSz cx="9144000" cy="6858000"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>'''
    
    with open(os.path.join(ppt_dir, 'presentation.xml'), 'w', encoding='utf-8') as f:
        f.write(pres_xml)
    
    # 创建一个损坏的幻灯片文件
    slides_dir = os.path.join(ppt_dir, 'slides')
    os.makedirs(slides_dir, exist_ok=True)
    
    slide_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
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
              <a:t>损坏测试幻灯片</a:t>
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
    
    with open(os.path.join(slides_dir, 'slide1.xml'), 'w', encoding='utf-8') as f:
        f.write(slide_xml)
    
    # 创建内容类型文件
    content_types_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
</Types>'''
    
    with open(os.path.join(temp_dir, '[Content_Types].xml'), 'w', encoding='utf-8') as f:
        f.write(content_types_xml)
    
    # 创建关系文件
    rels_dir = os.path.join(temp_dir, '_rels')
    os.makedirs(rels_dir, exist_ok=True)
    
    rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>'''
    
    with open(os.path.join(rels_dir, '.rels'), 'w', encoding='utf-8') as f:
        f.write(rels_xml)
    
    # 创建PPT关系文件
    ppt_rels_dir = os.path.join(ppt_dir, '_rels')
    os.makedirs(ppt_rels_dir, exist_ok=True)
    
    ppt_rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>
</Relationships>'''
    
    with open(os.path.join(ppt_rels_dir, 'presentation.xml.rels'), 'w', encoding='utf-8') as f:
        f.write(ppt_rels_xml)
    
    # 创建一个损坏的PPTX文件（故意省略一些必要文件）
    corrupted_file = tempfile.NamedTemporaryFile(suffix='.pptx', delete=False)
    
    with zipfile.ZipFile(corrupted_file.name, 'w', zipfile.ZIP_DEFLATED) as zipf:
        # 只添加部分文件，制造损坏
        for root, dirs, files in os.walk(temp_dir):
            for file in files:
                file_path = os.path.join(root, file)
                arc_path = os.path.relpath(file_path, temp_dir)
                zipf.write(file_path, arc_path)
    
    # 清理临时目录
    import shutil
    shutil.rmtree(temp_dir)
    
    return corrupted_file.name


def test_pptx_parsing():
    """测试PPTX文件解析功能"""
    print("开始测试PPTX文件解析功能...")
    
    # 测试正常的PPTX文件
    print("\n1. 测试正常PPTX文件...")
    normal_file = create_test_pptx_file()
    print(f"创建测试文件: {normal_file}")
    
    try:
        result = parse_pptx_file(normal_file)
        print(f"解析结果: {result.get('type', 'unknown')}")
        print(f"幻灯片数量: {result.get('total_slides', 0)}")
        print(f"是否有错误: {'error' in result}")
        if 'error' in result:
            print(f"错误信息: {result['error']}")
    except Exception as e:
        print(f"解析正常文件时出错: {str(e)}")
    
    # 清理正常文件
    os.unlink(normal_file)
    
    # 测试损坏的PPTX文件
    print("\n2. 测试损坏PPTX文件...")
    corrupted_file = create_corrupted_pptx_file()
    print(f"创建损坏测试文件: {corrupted_file}")
    
    try:
        result = parse_pptx_file(corrupted_file)
        print(f"解析结果: {result.get('type', 'unknown')}")
        print(f"幻灯片数量: {result.get('total_slides', 0)}")
        print(f"是否有错误: {'error' in result}")
        if 'error' in result:
            print(f"错误信息: {result['error']}")
    except Exception as e:
        print(f"解析损坏文件时出错: {str(e)}")
    
    # 清理损坏文件
    os.unlink(corrupted_file)
    
    print("\n测试完成!")


def test_pptx_validation():
    """测试PPTX文件验证功能"""
    print("\n开始测试PPTX文件验证功能...")
    
    try:
        from ppt_validator import diagnose_ppt_file, validate_pptx_structure
        
        # 测试正常文件
        normal_file = create_test_pptx_file()
        print(f"验证正常文件: {normal_file}")
        
        diagnosis = diagnose_ppt_file(normal_file)
        print(f"诊断结果: {json.dumps(diagnosis, indent=2, ensure_ascii=False)}")
        
        is_valid, msg, details = validate_pptx_structure(normal_file)
        print(f"结构验证: 有效={is_valid}, 消息='{msg}'")
        
        os.unlink(normal_file)
        
        # 测试损坏文件
        corrupted_file = create_corrupted_pptx_file()
        print(f"\n验证损坏文件: {corrupted_file}")
        
        diagnosis = diagnose_ppt_file(corrupted_file)
        print(f"诊断结果: {json.dumps(diagnosis, indent=2, ensure_ascii=False)[:500]}...")
        
        is_valid, msg, details = validate_pptx_structure(corrupted_file)
        print(f"结构验证: 有效={is_valid}, 消息='{msg}'")
        
        os.unlink(corrupted_file)
        
    except ImportError as e:
        print(f"无法导入验证模块: {e}")
    except Exception as e:
        print(f"验证过程中出错: {e}")


if __name__ == "__main__":
    test_pptx_parsing()
    test_pptx_validation()