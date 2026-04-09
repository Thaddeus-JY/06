"""
PPTX图片处理增强模块
用于更可靠地处理PPTX文件中的图片
"""

import base64
import os
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from typing import Dict, List, Any, Optional


def safe_extract_image_data(shape, fallback_method: bool = True) -> Optional[Dict[str, Any]]:
    """
    安全地提取图片数据，包含多种备选方案
    
    Args:
        shape: PPTX形状对象
        fallback_method: 是否使用备选方法
        
    Returns:
        图片数据字典或None
    """
    try:
        # 方法1: 标准方法
        if hasattr(shape, "image") and shape.image:
            try:
                image = shape.image
                image_blob = image.blob
                image_ext = image.ext or 'png'  # 默认为png
                
                # 验证blob数据是否有效
                if image_blob and len(image_blob) > 0:
                    image_base64 = base64.b64encode(image_blob).decode('utf-8')
                    return {
                        'format': image_ext,
                        'base64_data': image_base64,
                        'width': getattr(shape, 'width', None),
                        'height': getattr(shape, 'height', None),
                        'left': getattr(shape, 'left', None),
                        'top': getattr(shape, 'top', None)
                    }
            except Exception as e:
                print(f"标准图片提取方法失败: {e}")
        
        # 方法2: 如果shape本身有image属性但无法访问blob
        if fallback_method:
            # 尝试从PPTX文件中直接提取图片
            try:
                # 获取图片的RID (关系ID)
                if hasattr(shape, '_element') and shape._element is not None:
                    blip_elem = shape._element.xpath('.//a:blip')
                    if blip_elem:
                        embed_rel_id = blip_elem[0].get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed')
                        if embed_rel_id:
                            # 这里需要从PPTX的zip结构中直接提取图片
                            # 由于无法直接访问原始文件，返回占位符
                            return {
                                'format': 'jpg',
                                'base64_data': '',  # 稍后填充
                                'width': getattr(shape, 'width', None),
                                'height': getattr(shape, 'height', None),
                                'left': getattr(shape, 'left', None),
                                'top': getattr(shape, 'top', None),
                                'needs_manual_extraction': True,
                                'rid': embed_rel_id
                            }
            except Exception as e:
                print(f"备选图片提取方法失败: {e}")
        
        return None
    except Exception as e:
        print(f"图片提取过程中发生错误: {e}")
        return None


def robust_parse_pptx_with_images(filepath: str) -> Dict[str, Any]:
    """
    更健壮的PPTX解析函数，特别针对图片处理进行了优化
    
    Args:
        filepath: PPTX文件路径
        
    Returns:
        解析结果
    """
    try:
        prs = Presentation(filepath)
        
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
                        
                        # 处理图片内容 - 使用增强的图片提取方法
                        elif getattr(shape, 'shape_type', None) == MSO_SHAPE_TYPE.PICTURE:
                            image_data = safe_extract_image_data(shape)
                            if image_data:
                                # 添加图片信息到幻灯片
                                slide_content['images'].append({
                                    'type': 'embedded_image',
                                    'format': image_data['format'],
                                    'base64_data': image_data['base64_data'],
                                    'width': image_data.get('width'),
                                    'height': image_data.get('height'),
                                    'left': image_data.get('left'),
                                    'top': image_data.get('top'),
                                    **({k: v for k, v in image_data.items() if k not in ['format', 'base64_data', 'width', 'height', 'left', 'top']})
                                })
                                
                                # 将图片作为HTML标签添加到内容中
                                if image_data['base64_data']:  # 如果有base64数据
                                    slide_content['content'].append(
                                        f'<img src="data:image/{image_data["format"]};base64,{image_data["base64_data"]}" '
                                        f'style="max-width:100%; height:auto;" alt="Embedded Image"/>'
                                    )
                                else:  # 如果没有base64数据，使用占位符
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
        return {'type': 'powerpoint', 'error': str(e), 'content': f'无法解析PPT文件: {str(e)}'}


def extract_images_from_corrupted_pptx(filepath: str) -> List[Dict[str, Any]]:
    """
    从可能损坏的PPTX文件中提取图片
    
    Args:
        filepath: PPTX文件路径
        
    Returns:
        图片列表
    """
    import zipfile
    import tempfile
    import os
    
    images = []
    
    try:
        with zipfile.ZipFile(filepath, 'r') as zip_file:
            # 获取所有媒体文件
            media_files = [f for f in zip_file.namelist() if f.startswith('ppt/media/')]
            
            for media_file in media_files:
                try:
                    # 读取媒体文件内容
                    image_data = zip_file.read(media_file)
                    
                    # 获取文件扩展名
                    _, ext = os.path.splitext(media_file)
                    ext = ext[1:].lower() if ext else 'jpg'  # 去掉点号并转小写
                    
                    # 转换为base64
                    image_base64 = base64.b64encode(image_data).decode('utf-8')
                    
                    images.append({
                        'filename': os.path.basename(media_file),
                        'format': ext,
                        'base64_data': image_base64,
                        'source_path': media_file
                    })
                except Exception as e:
                    print(f"提取媒体文件失败 {media_file}: {e}")
                    continue
    except Exception as e:
        print(f"打开PPTX文件失败: {e}")
    
    return images


def enhanced_pptx_parser_with_recovery(filepath: str) -> Dict[str, Any]:
    """
    增强的PPTX解析器，包含损坏文件恢复功能
    
    Args:
        filepath: PPTX文件路径
        
    Returns:
        解析结果
    """
    # 首先尝试标准解析
    result = robust_parse_pptx_with_images(filepath)
    
    # 如果标准解析失败或没有图片，尝试从文件中直接提取图片
    if result.get('error') or not any(len(slide.get('images', [])) > 0 for slide in result.get('slides', [])):
        print("标准解析未找到图片，尝试直接从文件提取...")
        
        extracted_images = extract_images_from_corrupted_pptx(filepath)
        
        if extracted_images:
            print(f"从文件中提取到 {len(extracted_images)} 个媒体文件")
            
            # 如果原始解析有内容但没有图片，补充图片信息
            if 'slides' in result and result['slides']:
                # 将提取的图片分配给幻灯片（简单分配策略）
                img_idx = 0
                for slide in result['slides']:
                    if img_idx < len(extracted_images):
                        img_data = extracted_images[img_idx]
                        slide['images'].append({
                            'type': 'embedded_image',
                            'format': img_data['format'],
                            'base64_data': img_data['base64_data'],
                            'width': None,
                            'height': None,
                            'left': None,
                            'top': None
                        })
                        slide['content'].append(
                            f'<img src="data:image/{img_data["format"]};base64,{img_data["base64_data"]}" '
                            f'style="max-width:100%; height:auto;" alt="Recovered Image"/>'
                        )
                        img_idx += 1
    
    return result


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        file_path = sys.argv[1]
        print(f"解析PPTX文件: {file_path}")
        result = enhanced_pptx_parser_with_recovery(file_path)
        import json
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print("用法: python enhanced_image_handler.py <pptx_file_path>")