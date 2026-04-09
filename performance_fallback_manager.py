"""
PPT处理回退策略和性能基准
用于确保系统在各种情况下的稳定性和性能表现
"""

import time
import functools
import statistics
from typing import Callable, Any, Dict, List
from contextlib import contextmanager
import psutil
import os
import threading
from dataclasses import dataclass
from enum import Enum


class PerformanceMetric(Enum):
    """性能指标枚举"""
    PARSE_TIME = "parse_time"           # 解析时间
    MEMORY_USAGE = "memory_usage"       # 内存使用
    CPU_USAGE = "cpu_usage"             # CPU使用率
    FILE_SIZE = "file_size"             # 文件大小
    RENDER_QUALITY = "render_quality"   # 渲染质量


@dataclass
class PerformanceRecord:
    """性能记录数据类"""
    metric: PerformanceMetric
    value: float
    timestamp: float
    file_info: Dict[str, Any]


class FallbackStrategy:
    """回退策略管理器"""
    
    def __init__(self):
        self.strategies = {}
        self.performance_records = []
        self.lock = threading.Lock()
    
    def register_strategy(self, strategy_name: str, strategy_func: Callable):
        """注册回退策略"""
        self.strategies[strategy_name] = strategy_func
    
    def execute_with_fallback(self, primary_func: Callable, fallback_name: str, *args, **kwargs) -> Any:
        """
        执行主函数，失败时执行回退策略
        
        Args:
            primary_func: 主要执行的函数
            fallback_name: 回退策略名称
            *args, **kwargs: 函数参数
            
        Returns:
            函数执行结果
        """
        try:
            # 记录性能指标
            start_time = time.time()
            start_memory = self._get_memory_usage()
            
            result = primary_func(*args, **kwargs)
            
            end_time = time.time()
            end_memory = self._get_memory_usage()
            
            # 记录性能数据
            self._record_performance(
                PerformanceMetric.PARSE_TIME, 
                end_time - start_time,
                {"file_size": kwargs.get('file_size', 0)}
            )
            self._record_performance(
                PerformanceMetric.MEMORY_USAGE,
                end_memory - start_memory,
                {"file_size": kwargs.get('file_size', 0)}
            )
            
            return result
        except Exception as e:
            print(f"主函数执行失败: {e}")
            
            if fallback_name in self.strategies:
                print(f"执行回退策略: {fallback_name}")
                try:
                    return self.strategies[fallback_name](*args, **kwargs)
                except Exception as fallback_error:
                    print(f"回退策略也失败: {fallback_error}")
                    raise e  # 抛出原始错误
            else:
                raise e
    
    def _get_memory_usage(self) -> float:
        """获取当前内存使用量(MB)"""
        process = psutil.Process(os.getpid())
        return process.memory_info().rss / 1024 / 1024  # MB
    
    def _record_performance(self, metric: PerformanceMetric, value: float, file_info: Dict[str, Any] = None):
        """记录性能数据"""
        with self.lock:
            record = PerformanceRecord(
                metric=metric,
                value=value,
                timestamp=time.time(),
                file_info=file_info or {}
            )
            self.performance_records.append(record)
    
    def get_performance_stats(self, metric: PerformanceMetric = None) -> Dict[str, Any]:
        """获取性能统计信息"""
        records = self.performance_records
        if metric:
            records = [r for r in records if r.metric == metric]
        
        if not records:
            return {}
        
        values = [r.value for r in records]
        return {
            'count': len(values),
            'mean': statistics.mean(values) if values else 0,
            'median': statistics.median(values) if values else 0,
            'min': min(values) if values else 0,
            'max': max(values) if values else 0,
            'std_dev': statistics.stdev(values) if len(values) > 1 else 0
        }


class PerformanceBenchmark:
    """性能基准测试器"""
    
    def __init__(self, fallback_manager: FallbackStrategy):
        self.fallback_manager = fallback_manager
        self.benchmarks = {}
    
    def benchmark_function(self, name: str = None, warmup_runs: int = 3, test_runs: int = 10):
        """
        性能基准装饰器
        
        Args:
            name: 基准测试名称
            warmup_runs: 预热运行次数
            test_runs: 测试运行次数
        """
        def decorator(func):
            bench_name = name or func.__name__
            
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                # 预热运行
                for _ in range(warmup_runs):
                    try:
                        func(*args, **kwargs)
                    except:
                        pass  # 忽略预热期间的错误
                
                # 性能测试运行
                times = []
                memory_usages = []
                
                for _ in range(test_runs):
                    try:
                        start_time = time.time()
                        start_memory = self.fallback_manager._get_memory_usage()
                        
                        result = func(*args, **kwargs)
                        
                        end_time = time.time()
                        end_memory = self.fallback_manager._get_memory_usage()
                        
                        times.append(end_time - start_time)
                        memory_usages.append(end_memory - start_memory)
                    except Exception as e:
                        print(f"基准测试运行失败: {e}")
                        continue
                
                if times:
                    benchmark_result = {
                        'function': bench_name,
                        'runs': len(times),
                        'time_stats': {
                            'mean': statistics.mean(times),
                            'min': min(times),
                            'max': max(times),
                            'std_dev': statistics.stdev(times) if len(times) > 1 else 0
                        },
                        'memory_stats': {
                            'mean': statistics.mean(memory_usages) if memory_usages else 0,
                            'min': min(memory_usages) if memory_usages else 0,
                            'max': max(memory_usages) if memory_usages else 0
                        }
                    }
                    
                    self.benchmarks[bench_name] = benchmark_result
                    self._print_benchmark_result(benchmark_result)
                
                return result
            
            return wrapper
        return decorator
    
    def _print_benchmark_result(self, result: Dict[str, Any]):
        """打印基准测试结果"""
        print(f"\n=== 基准测试结果: {result['function']} ===")
        print(f"运行次数: {result['runs']}")
        print(f"时间统计:")
        print(f"  平均: {result['time_stats']['mean']:.4f}s")
        print(f"  最小: {result['time_stats']['min']:.4f}s")
        print(f"  最大: {result['time_stats']['max']:.4f}s")
        print(f"  标准差: {result['time_stats']['std_dev']:.4f}s")
        print(f"内存统计:")
        print(f"  平均: {result['memory_stats']['mean']:.2f}MB")
        print(f"  最小: {result['memory_stats']['min']:.2f}MB")
        print(f"  最大: {result['memory_stats']['max']:.2f}MB")
    
    def compare_benchmarks(self, func1_name: str, func2_name: str) -> Dict[str, Any]:
        """比较两个函数的基准测试结果"""
        if func1_name not in self.benchmarks or func2_name not in self.benchmarks:
            return {}
        
        bench1 = self.benchmarks[func1_name]
        bench2 = self.benchmarks[func2_name]
        
        comparison = {
            'function1': func1_name,
            'function2': func2_name,
            'time_improvement': ((bench1['time_stats']['mean'] - bench2['time_stats']['mean']) 
                               / bench1['time_stats']['mean'] * 100),
            'memory_improvement': ((bench1['memory_stats']['mean'] - bench2['memory_stats']['mean']) 
                                 / bench1['memory_stats']['mean'] * 100)
        }
        
        print(f"\n=== 基准对比: {func1_name} vs {func2_name} ===")
        print(f"时间性能提升: {comparison['time_improvement']:+.2f}%")
        print(f"内存性能提升: {comparison['memory_improvement']:+.2f}%")
        
        return comparison


# 预定义的回退策略
def basic_ppt_parse_fallback(filepath: str, ext: str, **kwargs):
    """基本PPT解析回退策略"""
    print("执行基本PPT解析回退策略...")
    
    # 简化的解析逻辑，只提取基本文本内容
    try:
        from pptx import Presentation
        prs = Presentation(filepath)
        
        content = ""
        for i, slide in enumerate(prs.slides):
            content += f"--- 幻灯片 {i+1} ---\n"
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    content += shape.text + "\n"
        
        return {
            'type': 'powerpoint',
            'content': content,
            'slides': [{'title': f'幻灯片 {i+1}', 'content': [shape.text for shape in slide.shapes if hasattr(shape, "text") and shape.text]} 
                      for i, slide in enumerate(prs.slides)],
            'total_slides': len(prs.slides),
            'char_count': len(content),
            'fallback_used': True
        }
    except Exception as e:
        return {
            'type': 'powerpoint',
            'error': f'回退解析也失败: {str(e)}',
            'content': '',
            'fallback_used': True
        }


def text_only_fallback(filepath: str, ext: str, **kwargs):
    """纯文本回退策略"""
    print("执行纯文本回退策略...")
    
    # 尝试将文件作为文本处理
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read(10000)  # 限制读取大小
        
        return {
            'type': 'text',
            'content': content,
            'slides': [{'title': '文本内容', 'content': [content[:500]]}],  # 截断显示
            'total_slides': 1,
            'char_count': len(content),
            'fallback_used': True
        }
    except Exception as e:
        return {
            'type': 'text',
            'error': f'文本回退也失败: {str(e)}',
            'content': '',
            'fallback_used': True
        }


def create_default_fallback_manager() -> FallbackStrategy:
    """创建默认的回退管理器"""
    manager = FallbackStrategy()
    
    # 注册默认回退策略
    manager.register_strategy('basic_ppt_parse', basic_ppt_parse_fallback)
    manager.register_strategy('text_only', text_only_fallback)
    
    return manager


def performance_monitor(metric: PerformanceMetric):
    """性能监控装饰器"""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            start_memory = psutil.Process(os.getpid()).memory_info().rss / 1024 / 1024
            
            result = func(*args, **kwargs)
            
            end_time = time.time()
            end_memory = psutil.Process(os.getpid()).memory_info().rss / 1024 / 1024
            
            # 记录性能指标
            if metric == PerformanceMetric.PARSE_TIME:
                duration = end_time - start_time
                print(f"{func.__name__} 执行时间: {duration:.4f}秒")
            elif metric == PerformanceMetric.MEMORY_USAGE:
                memory_change = end_memory - start_memory
                print(f"{func.__name__} 内存变化: {memory_change:.2f}MB")
            
            return result
        return wrapper
    return decorator


# 示例使用
if __name__ == "__main__":
    # 创建回退管理器
    fallback_manager = create_default_fallback_manager()
    benchmark = PerformanceBenchmark(fallback_manager)
    
    # 示例：使用回退策略执行函数
    def sample_primary_function(filepath: str, ext: str):
        """示例主函数"""
        print(f"执行主解析函数: {filepath}")
        # 模拟可能失败的操作
        if "fail" in filepath.lower():
            raise Exception("模拟解析失败")
        return {"success": True, "data": "parsed_content"}
    
    # 测试回退机制
    print("测试回退机制...")
    try:
        # 正常情况
        result = fallback_manager.execute_with_fallback(
            sample_primary_function, 
            'basic_ppt_parse', 
            "normal_file.pptx", 
            ".pptx"
        )
        print(f"正常执行结果: {result}")
        
        # 失败情况，触发回退
        result = fallback_manager.execute_with_fallback(
            sample_primary_function, 
            'basic_ppt_parse', 
            "fail_file.pptx", 
            ".pptx"
        )
        print(f"回退执行结果: {result}")
        
    except Exception as e:
        print(f"最终失败: {e}")
    
    # 显示性能统计
    stats = fallback_manager.get_performance_stats()
    print(f"\n性能统计: {stats}")
    
    # 基准测试示例
    @benchmark.benchmark_function(name="sample_parse_function", warmup_runs=2, test_runs=5)
    def sample_parse_function(filepath: str):
        """示例解析函数"""
        time.sleep(0.1)  # 模拟处理时间
        return f"Parsed {filepath}"
    
    # 运行基准测试
    result = sample_parse_function("test.pptx")
    print(f"基准测试结果: {result}")