from pptx import Presentation
from pptx.util import Inches
import os

# 创建一个简单的PPTX示例文件用于测试
prs = Presentation()

# 添加标题幻灯片
title_slide_layout = prs.slide_layouts[0]
slide = prs.slides.add_slide(title_slide_layout)
title = slide.shapes.title
subtitle = slide.placeholders[1]

title.text = "测试演示文稿"
subtitle.text = "这是一个用于测试的幻灯片"

# 添加内容幻灯片
content_slide_layout = prs.slide_layouts[1]
slide = prs.slides.add_slide(content_slide_layout)
title = slide.shapes.title
content = slide.placeholders[1]

title.text = "内容幻灯片"
content.text = "这是第二张幻灯片的内容\n包含多行文本"

# 保存文件
prs.save('test_sample.pptx')
print("已创建测试PPTX文件: test_sample.pptx")