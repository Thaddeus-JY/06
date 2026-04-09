#!/usr/bin/env python3
"""
调试脚本，用于详细检查API响应
"""
import requests
import json

def debug_api_responses():
    """调试API响应"""
    base_url = "http://127.0.0.1:5008"

    print("=== 调试API响应 ===")

    # 测试最近文件API
    print("\n1. 测试最近文件API:")
    try:
        response = requests.get(f"{base_url}/api/recent-files")
        print(f"   状态码: {response.status_code}")
        print(f"   响应头: {dict(response.headers)}")
        print(f"   响应内容: {response.text[:500]}...")  # 只显示前500个字符

        if response.status_code == 200:
            try:
                data = response.json()
                print(f"   解析的JSON长度: {len(data) if isinstance(data, list) else 'Not a list'}")
                print(f"   数据类型: {type(data)}")
                if isinstance(data, list) and len(data) > 0:
                    print(f"   第一个元素: {data[0] if len(data) > 0 else 'None'}")
            except Exception as json_err:
                print(f"   JSON解析错误: {json_err}")
    except Exception as e:
        print(f"   请求错误: {e}")

    # 测试上传历史API
    print("\n2. 测试上传历史API:")
    try:
        response = requests.get(f"{base_url}/api/upload-history")
        print(f"   状态码: {response.status_code}")
        print(f"   响应内容长度: {len(response.text)}")

        if response.status_code == 200:
            try:
                data = response.json()
                print(f"   解析的JSON长度: {len(data) if isinstance(data, list) else 'Not a list'}")
                if isinstance(data, list) and len(data) > 0:
                    print(f"   第一个元素键: {list(data[0].keys()) if len(data) > 0 else 'None'}")
            except Exception as json_err:
                print(f"   JSON解析错误: {json_err}")
    except Exception as e:
        print(f"   请求错误: {e}")

if __name__ == "__main__":
    debug_api_responses()