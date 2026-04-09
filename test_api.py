#!/usr/bin/env python3
"""
测试脚本，用于验证增强编辑器应用的API功能
"""
import requests
import json

def test_api_endpoints():
    """测试API端点"""
    base_url = "http://127.0.0.1:5008"

    print("Testing API endpoints...")

    # 测试最近文件API
    try:
        response = requests.get(f"{base_url}/api/recent-files")
        print(f"Recent files API status: {response.status_code}")
        if response.status_code == 200:
            files = response.json()
            print(f"Found {len(files)} recently uploaded files")
            for i, file_info in enumerate(files[:3]):  # 显示前3个
                print(f"  {i+1}. {file_info.get('name', 'Unknown')} - {file_info.get('extension', 'Unknown')}")
        else:
            print(f"Error response: {response.text}")
    except Exception as e:
        print(f"Error testing recent files API: {e}")

    # 测试上传历史API
    try:
        response = requests.get(f"{base_url}/api/upload-history")
        print(f"\nUpload history API status: {response.status_code}")
        if response.status_code == 200:
            history = response.json()
            print(f"Found {len(history)} historical records")
        else:
            print(f"Error response: {response.text}")
    except Exception as e:
        print(f"Error testing upload history API: {e}")

    # 测试静态文件 - 图标系统
    try:
        response = requests.get(f"{base_url}/assets/icons/icon_system.js")
        print(f"\nIcon system static file status: {response.status_code}")
        if response.status_code == 200:
            print("✓ Icon system file accessible")
        else:
            print(f"✗ Icon system file access failed: {response.status_code}")
    except Exception as e:
        print(f"Error testing icon system file: {e}")

if __name__ == "__main__":
    test_api_endpoints()