import requests
import json

# 测试API连接
url = "http://localhost:5003/api/generate"
headers = {
    "Content-Type": "application/json"
}

# 测试数据
test_data = {
    "instruction": {
        "subject": "数学",
        "topic": "代数",
        "grade_level": "初中",
        "content": "基础代数概念"
    }
}

try:
    response = requests.post(url, headers=headers, json=test_data)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {e}")