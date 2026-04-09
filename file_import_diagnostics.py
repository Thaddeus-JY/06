"""
文件导入功能诊断和错误处理模块
"""
import os
import json
import hashlib
import traceback
from datetime import datetime
from typing import Dict, Any, Optional
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('file_import_errors.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# 模拟缺陷知识库（实际生产环境中可以连接到Elasticsearch）
class DefectKnowledgeBase:
    def __init__(self):
        self.defects = []
    
    def add_defect(self, file_id: str, extension: str, version: str, 
                   error_code: str, stack_trace: str, memory_peak_mb: float):
        """添加缺陷记录到知识库"""
        defect_record = {
            'file_id': file_id,
            'extension': extension,
            'version': version,
            'error_code': error_code,
            'stack_hash': hashlib.md5(stack_trace.encode()).hexdigest(),
            'stack_trace': stack_trace,
            'memory_peak_mb': memory_peak_mb,
            'timestamp': datetime.now().isoformat(),
            'resolved': False
        }
        self.defects.append(defect_record)
        logger.info(f"Added defect record for {file_id}.{extension}")
    
    def search_by_extension(self, ext: str) -> list:
        """按扩展名搜索缺陷"""
        return [d for d in self.defects if d['extension'] == ext]
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = {}
        for defect in self.defects:
            ext = defect['extension']
            if ext not in stats:
                stats[ext] = {'total': 0, 'resolved': 0}
            stats[ext]['total'] += 1
            if defect['resolved']:
                stats[ext]['resolved'] += 1
        return stats

# 全局缺陷知识库实例
defect_kb = DefectKnowledgeBase()


def log_file_import_error(file_path: str, extension: str, error: Exception):
    """记录文件导入错误"""
    try:
        import os  # 在使用前导入
        file_id = os.path.basename(file_path).split('.')[0]
        # 使用传入的error参数和其堆栈跟踪
        import traceback
        stack_trace_str = ''.join(traceback.format_exception(type(error), error, error.__traceback__))
        
        # 获取近似内存使用（简化版）
        import psutil
        process = psutil.Process(os.getpid())
        memory_mb = process.memory_info().rss / 1024 / 1024
        
        defect_kb.add_defect(
            file_id=file_id,
            extension=extension,
            version="1.0",
            error_code=type(error).__name__,
            stack_trace=stack_trace_str,
            memory_peak_mb=memory_mb
        )
        
        logger.error(f"File import error for {file_path}: {str(error)}")
        logger.debug(f"Stack trace: {stack_trace_str}")
        
    except Exception as log_error:
        logger.error(f"Failed to log error: {str(log_error)}")


def get_file_signature(file_path: str) -> str:
    """获取文件签名（魔数）"""
    try:
        with open(file_path, 'rb') as f:
            header = f.read(16)
            return header.hex()
    except Exception:
        return "unknown"


def validate_file_format(file_path: str, expected_ext: str) -> tuple[bool, str]:
    """验证文件格式"""
    sig = get_file_signature(file_path)
    
    # 根据扩展名验证魔数
    if expected_ext.lower() == '.pdf':
        if not sig.startswith('25504446'):  # %PDF
            return False, f"Invalid PDF signature: {sig}"
    elif expected_ext.lower() in ['.docx', '.pptx']:
        # ZIP格式文件的魔数
        if not sig.startswith('504b0304'):  # PK..
            return False, f"Invalid Office Open XML signature: {sig}"
    elif expected_ext.lower() == '.ppt':
        # PPT的魔数
        if not (sig.startswith('d0cf11e0') or sig.startswith('0d445450')):  # OLE2 or maybe other
            return False, f"Invalid PPT signature: {sig}"
    
    return True, "Valid format"