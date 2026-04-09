from fpdf import FPDF

# 创建PDF实例
pdf = FPDF()
pdf.set_auto_page_break(auto=True, margin=15)

# 添加页面
pdf.add_page()

# 设置标题
pdf.set_font("Arial", 'B', 16)
pdf.cell(40, 10, "Test PDF Document", ln=True)

# 添加一些内容
pdf.set_font("Arial", size=12)
pdf.ln(10)
pdf.cell(40, 10, "This is a test PDF for upload functionality.", ln=True)

# 添加数学公式（作为文本）
pdf.ln(10)
pdf.cell(40, 10, "Math Formula: Integral: S_-inf^inf e^(-x^2) dx = sqrt(pi)", ln=True)

# 添加更多内容
pdf.ln(10)
pdf.cell(40, 10, "Testing various content types in the PDF.", ln=True)

# 输出PDF
pdf.output("/mnt/c/Python/fwwbrag/test_pdf_for_debug.pdf")
print("Test PDF created: test_pdf_for_debug.pdf")