import sys
import os
import tempfile
import traceback
from werkzeug.datastructures import FileStorage
from enhanced_editor import upload_file
from flask import Flask, request
import io

# 设置环境变量
os.environ['USE_MOCK'] = 'True'

def simulate_upload():
    """模拟上传过程以捕获错误"""
    print("开始模拟上传...")
    
    # 创建一个简单的文本文件
    content = "这是一个测试文件。\n包含多行内容。\n用于测试上传功能。"
    file_like = io.BytesIO(content.encode('utf-8'))
    file_storage = FileStorage(
        stream=file_like,
        filename='test_upload.txt',
        content_type='text/plain'
    )
    
    # 模拟Flask请求上下文
    from enhanced_editor import app
    with app.test_request_context('/api/upload', method='POST', data={'file': file_storage}):
        try:
            result = upload_file()
            print("上传结果:", result)
        except Exception as e:
            print("发生错误:")
            print(f"错误类型: {type(e).__name__}")
            print(f"错误信息: {str(e)}")
            print("\n完整堆栈跟踪:")
            traceback.print_exc()

if __name__ == "__main__":
    simulate_upload()