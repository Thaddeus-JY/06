"""
API连接健康检查和监控模块
用于诊断和处理API连接问题
"""

import requests
import time
from datetime import datetime, timedelta
import threading
import queue
from typing import Dict, List, Optional


class APIHealthMonitor:
    """API健康监控器"""
    
    def __init__(self, api_url: str, check_interval: int = 30):
        """
        初始化API健康监控器
        
        Args:
            api_url: 要监控的API URL
            check_interval: 检查间隔（秒）
        """
        self.api_url = api_url
        self.check_interval = check_interval
        self.is_monitoring = False
        self.monitor_thread = None
        self.health_status = {
            'last_check': None,
            'is_healthy': True,
            'last_error': None,
            'error_count': 0,
            'consecutive_failures': 0,
            'last_success': None
        }
        self.status_history = queue.Queue(maxsize=50)  # 保留最近50次检查记录
    
    def start_monitoring(self):
        """开始监控API健康状况"""
        if not self.is_monitoring:
            self.is_monitoring = True
            self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.monitor_thread.start()
            print(f"开始监控API: {self.api_url}")
    
    def stop_monitoring(self):
        """停止监控API健康状况"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2)
            print(f"停止监控API: {self.api_url}")
    
    def _monitor_loop(self):
        """监控循环"""
        while self.is_monitoring:
            try:
                self.check_health()
                time.sleep(self.check_interval)
            except Exception as e:
                print(f"监控循环出错: {e}")
                time.sleep(self.check_interval)
    
    def check_health(self) -> Dict:
        """
        检查API健康状况
        
        Returns:
            健康状态字典
        """
        check_time = datetime.now()
        
        try:
            # 发送健康检查请求
            response = requests.get(
                self.api_url.replace('/api/generate', '/'),  # 使用根路径进行健康检查
                timeout=10
            )
            
            is_healthy = response.status_code == 200
            
            # 更新状态
            self.health_status.update({
                'last_check': check_time,
                'is_healthy': is_healthy,
                'last_error': None,
                'last_success': check_time if is_healthy else self.health_status['last_success'],
                'consecutive_failures': 0 if is_healthy else self.health_status['consecutive_failures'] + 1
            })
            
            if not is_healthy:
                self.health_status['error_count'] += 1
        
        except Exception as e:
            # API不可用
            self.health_status.update({
                'last_check': check_time,
                'is_healthy': False,
                'last_error': str(e),
                'error_count': self.health_status['error_count'] + 1,
                'consecutive_failures': self.health_status['consecutive_failures'] + 1
            })
        
        # 添加到历史记录
        self._add_to_history(self.health_status.copy())
        
        return self.health_status.copy()
    
    def _add_to_history(self, status: Dict):
        """添加状态到历史记录"""
        if self.status_history.full():
            try:
                self.status_history.get_nowait()  # 移除最老的记录
            except queue.Empty:
                pass
        self.status_history.put({
            'timestamp': status['last_check'],
            'is_healthy': status['is_healthy'],
            'error': status['last_error']
        })
    
    def get_status_summary(self) -> Dict:
        """
        获取状态摘要
        
        Returns:
            状态摘要字典
        """
        return {
            'api_url': self.api_url,
            'current_status': self.health_status['is_healthy'],
            'last_check': self.health_status['last_check'],
            'last_success': self.health_status['last_success'],
            'total_errors': self.health_status['error_count'],
            'consecutive_failures': self.health_status['consecutive_failures'],
            'uptime_percentage': self._calculate_uptime()
        }
    
    def _calculate_uptime(self) -> float:
        """计算正常运行时间百分比"""
        if self.status_history.empty():
            return 100.0
        
        records = []
        temp_queue = queue.Queue()
        
        # 临时取出所有记录
        while not self.status_history.empty():
            record = self.status_history.get()
            records.append(record)
            temp_queue.put(record)
        
        # 放回队列
        while not temp_queue.empty():
            self.status_history.put(temp_queue.get())
        
        if not records:
            return 100.0
        
        healthy_count = sum(1 for record in records if record['is_healthy'])
        return round((healthy_count / len(records)) * 100, 2)
    
    def is_available_for_requests(self) -> bool:
        """
        检查API是否可用于请求
        
        Returns:
            是否可用
        """
        # 如果连续失败超过一定次数，暂时认为不可用
        return (self.health_status['is_healthy'] and 
                self.health_status['consecutive_failures'] < 5)


class ConnectionRetryHandler:
    """连接重试处理器"""
    
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
        """
        初始化重试处理器
        
        Args:
            max_retries: 最大重试次数
            base_delay: 基础延迟时间（秒）
            max_delay: 最大延迟时间（秒）
        """
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
    
    def execute_with_retry(self, func, *args, **kwargs) -> Dict:
        """
        执行函数并进行重试
        
        Args:
            func: 要执行的函数
            *args: 函数参数
            **kwargs: 函数关键字参数
            
        Returns:
            函数执行结果
        """
        last_exception = None
        
        for attempt in range(self.max_retries + 1):  # +1 表示首次尝试也算一次
            try:
                result = func(*args, **kwargs)
                
                # 如果结果包含错误信息，检查是否需要重试
                if isinstance(result, dict) and 'error' in result:
                    error_msg = result['error']
                    # 某些错误不应该重试
                    non_retry_errors = ['400 Bad Request', 'client error', 'invalid input']
                    if any(err in error_msg.lower() for err in non_retry_errors):
                        return result
                
                return result
                
            except Exception as e:
                last_exception = e
                if attempt == self.max_retries:  # 最后一次尝试
                    break
                
                # 计算延迟时间（指数退避）
                delay = min(self.base_delay * (2 ** attempt), self.max_delay)
                print(f"请求失败，{delay}秒后重试... (尝试 {attempt + 1}/{self.max_retries + 1})")
                time.sleep(delay)
        
        # 所有重试都失败了
        error_msg = f"经过 {self.max_retries + 1} 次尝试后仍然失败: {str(last_exception)}"
        return {'error': error_msg}


def diagnose_connection_issues(api_url: str) -> Dict:
    """
    诊断连接问题
    
    Args:
        api_url: API URL
        
    Returns:
        诊断结果
    """
    import socket
    from urllib.parse import urlparse
    
    parsed_url = urlparse(api_url)
    host = parsed_url.hostname
    port = parsed_url.port or (443 if parsed_url.scheme == 'https' else 80)
    
    diagnosis = {
        'api_url': api_url,
        'host': host,
        'port': port,
        'connectivity_tests': {},
        'recommendations': []
    }
    
    # 测试主机可达性
    try:
        socket.create_connection((host, port), timeout=5)
        diagnosis['connectivity_tests']['host_reachable'] = True
    except Exception as e:
        diagnosis['connectivity_tests']['host_reachable'] = False
        diagnosis['connectivity_tests']['host_error'] = str(e)
        diagnosis['recommendations'].append(f"无法连接到 {host}:{port}，请检查服务是否正在运行")
    
    # 测试DNS解析
    try:
        socket.gethostbyname(host)
        diagnosis['connectivity_tests']['dns_resolvable'] = True
    except Exception as e:
        diagnosis['connectivity_tests']['dns_resolvable'] = False
        diagnosis['connectivity_tests']['dns_error'] = str(e)
        diagnosis['recommendations'].append(f"DNS解析失败: {host}")
    
    # 测试API响应
    try:
        response = requests.get(api_url.replace('/api/generate', '/'), timeout=10)
        diagnosis['connectivity_tests']['api_responding'] = response.status_code == 200
        diagnosis['connectivity_tests']['api_status_code'] = response.status_code
    except Exception as e:
        diagnosis['connectivity_tests']['api_responding'] = False
        diagnosis['connectivity_tests']['api_error'] = str(e)
        diagnosis['recommendations'].append("API服务未响应，请检查服务状态")
    
    # 添加通用建议
    if not diagnosis['connectivity_tests'].get('host_reachable', True):
        diagnosis['recommendations'].extend([
            "确认目标服务正在运行",
            "检查防火墙设置是否阻止了连接",
            "验证端口号是否正确"
        ])
    
    if not diagnosis['connectivity_tests'].get('api_responding', True):
        diagnosis['recommendations'].extend([
            "检查API服务的日志以获取更多信息",
            "确认API端点URL是否正确",
            "验证请求格式是否符合API规范"
        ])
    
    return diagnosis


# 全局监控器实例
api_monitors = {}


def get_api_monitor(api_url: str) -> APIHealthMonitor:
    """
    获取API监控器实例
    
    Args:
        api_url: API URL
        
    Returns:
        API监控器实例
    """
    if api_url not in api_monitors:
        api_monitors[api_url] = APIHealthMonitor(api_url)
        api_monitors[api_url].start_monitoring()
    
    return api_monitors[api_url]


def shutdown_all_monitors():
    """关闭所有监控器"""
    for monitor in api_monitors.values():
        monitor.stop_monitoring()


# 使用示例
if __name__ == "__main__":
    # 示例：监控Task3 API
    API_URL = "http://localhost:5003/api/generate"
    
    print("API连接健康检查和诊断工具")
    print("=" * 50)
    
    # 运行诊断
    diagnosis = diagnose_connection_issues(API_URL)
    print(f"诊断结果: {diagnosis}")
    
    # 创建并启动监控器
    monitor = get_api_monitor(API_URL)
    
    # 立即检查一次
    health = monitor.check_health()
    print(f"当前健康状态: {health}")
    
    # 获取状态摘要
    summary = monitor.get_status_summary()
    print(f"状态摘要: {summary}")
    
    # 等待几秒钟再检查
    time.sleep(3)
    health = monitor.check_health()
    print(f"更新后健康状态: {health}")
    
    # 停止监控
    shutdown_all_monitors()