#!/usr/bin/env python3
"""
创建一个简单的测试PPTX文件
"""

from pptx import Presentation
from pptx.util import Inches

# 创建一个简单的PPT
prs = Presentation()

# 添加标题幻灯片
title_slide_layout = prs.slide_layouts[0]
slide = prs.slides.add_slide(title_slide_layout)
title = slide.shapes.title
subtitle = slide.placeholders[1]

title.text = "测试幻灯片"
subtitle.text = "这是一个测试PPT文件"

# 添加内容幻灯片
bullet_slide_layout = prs.slide_layouts[1]
slide = prs.slides.add_slide(bullet_slide_layout)

shapes = slide.shapes
title_shape = shapes.title
body_shape = shapes.placeholders[1]

title_shape.text = '要点列表'
tf = body_shape.text_frame
tf.text = '第一个要点'
p = tf.add_paragraph()
p.text = '第二个要点'
p.level = 1

# 保存PPT
prs.save('test_simple.pptx')
print("测试PPT文件已创建: test_simple.pptx")