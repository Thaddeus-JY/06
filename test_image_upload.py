"""
测试图片上传功能
"""
import requests
import os
from PIL import Image
import tempfile

# 创建一个测试图片
def create_test_image():
    # 创建一个简单的彩色图片
    img = Image.new('RGB', (200, 200), color='red')
    pixels = img.load()
    for i in range(200):
        for j in range(200):
            pixels[i, j] = (i % 256, j % 256, (i+j) % 256)
    
    # 保存到临时文件
    temp_file = os.path.join(tempfile.gettempdir(), 'test_image.jpg')
    img.save(temp_file, 'JPEG')
    return temp_file

# 测试上传功能
def test_image_upload():
    url = 'http://127.0.0.1:5008/api/upload'
    
    # 创建测试图片
    test_img_path = create_test_image()
    
    try:
        # 上传图片
        with open(test_img_path, 'rb') as f:
            files = {'file': ('test_image.jpg', f, 'image/jpeg')}
            response = requests.post(url, files=files)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            print("✓ 图片上传测试成功!")
            data = response.json()
            if 'success' in data and data['success']:
                print("✓ 服务器响应成功!")
            else:
                print("✗ 服务器响应失败:", data.get('error', 'Unknown error'))
        else:
            print("✗ 图片上传测试失败!")
            
    except Exception as e:
        print(f"✗ 请求失败: {str(e)}")
    finally:
        # 清理临时文件
        if os.path.exists(test_img_path):
            os.remove(test_img_path)

if __name__ == "__main__":
    test_image_upload()