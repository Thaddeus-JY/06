"""
Task3 Generate API 服务
提供 /api/generate 端点，用于生成课件内容
"""

from flask import Flask, request, jsonify
import json
import os
import uuid
import tempfile
from datetime import datetime

app = Flask(__name__)

# 配置变量
USE_MOCK = os.getenv('USE_MOCK', 'True').lower() == 'true'

@app.route('/api/generate', methods=['POST'])
def generate_content():
    """
    生成课件内容的API端点
    请求体: {"instruction": {...}}
    返回: 生成的课件内容
    """
    try:
        data = request.json
        instruction = data.get('instruction', {})
        
        if not instruction:
            return jsonify({'error': '缺少instruction参数'}), 400
        
        # 模拟生成内容（在实际部署中，这里会调用AI或其他生成服务）
        result = mock_generate_content(instruction)
        
        return jsonify(result)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def mock_generate_content(instruction):
    """
    模拟内容生成函数
    """
    # 根据指令生成模拟内容
    topic = instruction.get('topic', '新课件')
    subject = instruction.get('subject', '课程')
    grade_level = instruction.get('grade_level', '通用')
    content_desc = instruction.get('content', '教学内容')
    
    # 生成幻灯片内容
    slides = [
        {
            'title': f'{topic} - 课程介绍',
            'content': f'欢迎学习{subject}课程，本节我们将学习{content_desc}'
        },
        {
            'title': f'{topic} - 核心概念',
            'content': f'本节介绍{subject}的核心概念和基础知识'
        },
        {
            'title': f'{topic} - 实例分析',
            'content': f'通过实例来理解{subject}的实际应用'
        },
        {
            'title': f'{topic} - 练习与总结',
            'content': f'巩固所学知识并进行总结'
        }
    ]
    
    # 生成教案内容
    lesson_plan = f'本节课的教学目标是让学生掌握{subject}的基础知识，适用于{grade_level}学生。课程内容包括{content_desc}。'
    
    # 生成互动游戏内容
    interactive_game = f'<div style="padding: 20px; background: #f0f8ff; border-radius: 8px;"><h3>互动游戏</h3><p>点击下方按钮开始{subject}相关的互动游戏</p><button onclick="alert(\'开始{subject}游戏!\')" style="padding: 10px 20px; background: #4CAF50; color: white; border: none; border-radius: 4px; cursor: pointer;">开始游戏</button></div>'
    
    # 生成最终内容
    content = {
        'title': f'{subject} - {topic}',
        'slides': slides,
        'lesson_plan': lesson_plan,
        'interactive_game': interactive_game,
        'generated_at': datetime.now().isoformat(),
        'instruction_used': instruction
    }
    
    # 生成模拟文件ID
    file_ids = {
        'pptx': str(uuid.uuid4()),
        'docx': str(uuid.uuid4()),
        'html': str(uuid.uuid4()),
        'pdf': str(uuid.uuid4())
    }
    
    return {
        'success': True,
        'content': content,
        'file_ids': file_ids
    }


@app.route('/', methods=['GET'])
def health_check():
    """
    健康检查端点
    """
    return jsonify({
        'status': 'healthy',
        'service': 'Task3 Generate API',
        'version': '1.0.0',
        'timestamp': datetime.now().isoformat()
    })


if __name__ == '__main__':
    # 从环境变量获取端口，如果没有则默认使用5003
    port = int(os.getenv('TASK3_PORT', 5003))
    host = os.getenv('TASK3_HOST', '0.0.0.0')
    
    print(f"启动Task3 Generate API服务...")
    print(f"地址: http://{host}:{port}")
    print(f"API端点: /api/generate")
    print("按 Ctrl+C 停止服务")
    
    app.run(debug=False, host=host, port=port)