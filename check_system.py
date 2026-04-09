import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def check_requirements():
    """检查所有必需的库是否安装"""
    print("检查系统要求...")

    try:
        import flask
        print("✓ Flask 已安装")
    except ImportError:
        print("✗ Flask 未安装")

    try:
        import pptx
        print("✓ python-pptx 已安装")
    except ImportError:
        print("✗ python-pptx 未安装")

    try:
        import fitz
        print("✓ PyMuPDF 已安装")
    except ImportError:
        print("✗ PyMuPDF 未安装")

    try:
        import docx
        print("✓ python-docx 已安装")
    except ImportError:
        print("✗ python-docx 未安装")

    print(f"\n✓ 上传目录存在: {os.path.exists('uploads')}")
    print(f"✓ 输出目录存在: {os.path.exists('outputs')}")

    print("\n系统准备就绪！")
    print("要启动服务器，请运行：")
    print("  source venv/bin/activate && python app.py")
    print("\n然后访问 http://localhost:5002")

if __name__ == "__main__":
    check_requirements()