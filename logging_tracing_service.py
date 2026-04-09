import logging
import json
import time
import threading
import uuid
from datetime import datetime
from flask import request, g
import traceback
import sys
from functools import wraps
import sqlite3

# 自定义日志格式化器
class CustomJsonFormatter(logging.Formatter):
    def format(self, record):
        log_entry = {
            'timestamp': datetime.utcfromtimestamp(record.created).isoformat() + 'Z',
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # 添加traceId如果存在
        if hasattr(g, 'trace_id'):
            log_entry['traceId'] = g.trace_id
        
        # 添加用户信息如果存在
        if hasattr(g, 'current_user'):
            log_entry['userId'] = g.current_user.get('user_id', 'unknown')
        
        # 添加请求相关信息
        if request:
            log_entry['method'] = request.method
            log_entry['url'] = request.url
            log_entry['remoteAddr'] = self._get_client_ip()
        
        # 添加异常信息
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
        
        return json.dumps(log_entry, ensure_ascii=False)

    def _get_client_ip(self):
        """获取客户端IP地址"""
        if request.headers.getlist("X-Forwarded-For"):
            ip = request.headers.getlist("X-Forwarded-For")[0].split(',')[0]
        elif request.headers.getlist("X-Real-IP"):
            ip = request.headers.getlist("X-Real-IP")[0]
        else:
            ip = request.remote_addr
        return ip

# 日志管理器
class LogManager:
    def __init__(self, app_name="DeleteModule", log_level=logging.INFO):
        self.app_name = app_name
        self.log_level = log_level
        self.logger = self._setup_logger()
        self.request_stats = {}
        self.stats_lock = threading.Lock()

    def _setup_logger(self):
        """设置日志记录器"""
        logger = logging.getLogger(self.app_name)
        logger.setLevel(self.log_level)
        
        # 避免重复添加处理器
        if not logger.handlers:
            # 控制台处理器
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(CustomJsonFormatter())
            logger.addHandler(console_handler)
            
            # 文件处理器
            file_handler = logging.FileHandler('app.log')
            file_handler.setFormatter(CustomJsonFormatter())
            logger.addHandler(file_handler)
        
        return logger

    def log_request_start(self, endpoint, method, user_id=None):
        """记录请求开始"""
        request_id = str(uuid.uuid4())
        g.request_start_time = time.time()
        g.request_id = request_id
        
        self.logger.info({
            'event': 'request_started',
            'endpoint': endpoint,
            'method': method,
            'requestId': request_id,
            'userId': user_id
        })
        
        return request_id

    def log_request_end(self, endpoint, method, status_code, user_id=None, response_size=None):
        """记录请求结束"""
        duration = time.time() - g.get('request_start_time', time.time())
        request_id = g.get('request_id', 'unknown')
        
        log_data = {
            'event': 'request_completed',
            'endpoint': endpoint,
            'method': method,
            'statusCode': status_code,
            'durationMs': round(duration * 1000, 2),
            'requestId': request_id,
            'userId': user_id
        }
        
        if response_size:
            log_data['responseSize'] = response_size
            
        self.logger.info(log_data)
        
        # 更新统计信息
        self._update_stats(endpoint, duration, status_code)

    def log_request_error(self, endpoint, method, error, user_id=None):
        """记录请求错误"""
        duration = time.time() - g.get('request_start_time', time.time())
        request_id = g.get('request_id', 'unknown')
        
        self.logger.error({
            'event': 'request_failed',
            'endpoint': endpoint,
            'method': method,
            'error': str(error),
            'durationMs': round(duration * 1000, 2),
            'requestId': request_id,
            'userId': user_id,
            'stackTrace': traceback.format_exc() if hasattr(error, '__traceback__') else None
        })

    def log_database_query(self, query, params, duration, affected_rows=None):
        """记录数据库查询"""
        self.logger.debug({
            'event': 'database_query',
            'query': query,
            'params': params,
            'durationMs': round(duration * 1000, 2),
            'affectedRows': affected_rows
        })

    def log_delete_operation(self, table_name, record_ids, user_id, operation_type='single'):
        """记录删除操作"""
        self.logger.info({
            'event': 'delete_operation',
            'table': table_name,
            'recordIds': record_ids,
            'userId': user_id,
            'operationType': operation_type,
            'timestamp': datetime.utcnow().isoformat()
        })

    def log_batch_delete_operation(self, table_name, record_ids, user_id, success_count, failure_count):
        """记录批量删除操作"""
        self.logger.info({
            'event': 'batch_delete_operation',
            'table': table_name,
            'totalRecords': len(record_ids),
            'successCount': success_count,
            'failureCount': failure_count,
            'userId': user_id,
            'timestamp': datetime.utcnow().isoformat()
        })

    def _update_stats(self, endpoint, duration, status_code):
        """更新请求统计"""
        with self.stats_lock:
            if endpoint not in self.request_stats:
                self.request_stats[endpoint] = {
                    'count': 0,
                    'total_duration': 0,
                    'avg_duration': 0,
                    'status_codes': {}
                }
            
            stats = self.request_stats[endpoint]
            stats['count'] += 1
            stats['total_duration'] += duration
            stats['avg_duration'] = stats['total_duration'] / stats['count']
            
            if str(status_code) not in stats['status_codes']:
                stats['status_codes'][str(status_code)] = 0
            stats['status_codes'][str(status_code)] += 1

    def get_stats(self):
        """获取统计信息"""
        with self.stats_lock:
            return self.request_stats.copy()

# 数据库查询拦截器
class QueryInterceptor:
    def __init__(self, logger):
        self.logger = logger
        self.original_execute = None

    def enable_interception(self, connection):
        """启用查询拦截"""
        if not hasattr(connection, '_execute_original'):
            connection._execute_original = connection.execute
            connection.execute = self._intercept_execute

    def _intercept_execute(self, connection, sql, parameters=None):
        """拦截SQL执行"""
        start_time = time.time()
        try:
            result = connection._execute_original(sql, parameters)
            duration = time.time() - start_time
            
            # 获取影响的行数
            affected_rows = result.rowcount if hasattr(result, 'rowcount') else None
            
            # 记录查询
            self.logger.log_database_query(sql, parameters, duration, affected_rows)
            
            return result
        except Exception as e:
            duration = time.time() - start_time
            self.logger.log_database_query(sql, parameters, duration)
            raise e

# 请求追踪装饰器
def trace_requests(app, logger):
    """为Flask应用添加请求追踪"""
    @app.before_request
    def before_request():
        if request.endpoint and not request.endpoint.startswith('static'):
            user_id = getattr(g, 'current_user', {}).get('user_id', 'anonymous')
            g.request_id = logger.log_request_start(
                endpoint=request.endpoint or request.path,
                method=request.method,
                user_id=user_id
            )

    @app.after_request
    def after_request(response):
        if request.endpoint and not request.endpoint.startswith('static'):
            user_id = getattr(g, 'current_user', {}).get('user_id', 'anonymous')
            logger.log_request_end(
                endpoint=request.endpoint or request.path,
                method=request.method,
                status_code=response.status_code,
                user_id=user_id,
                response_size=len(response.get_data()) if response.get_data() else None
            )
        return response

    @app.teardown_appcontext
    def handle_exception(exception):
        if exception and request.endpoint and not request.endpoint.startswith('static'):
            user_id = getattr(g, 'current_user', {}).get('user_id', 'anonymous')
            logger.log_request_error(
                endpoint=request.endpoint or request.path,
                method=request.method,
                error=exception,
                user_id=user_id
            )

# 性能监控装饰器
def monitor_performance(logger):
    """性能监控装饰器"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            start_time = time.time()
            func_name = f.__name__
            
            logger.logger.debug({
                'event': 'function_started',
                'function': func_name,
                'args_count': len(args),
                'kwargs_count': len(kwargs)
            })
            
            try:
                result = f(*args, **kwargs)
                duration = time.time() - start_time
                
                logger.logger.debug({
                    'event': 'function_completed',
                    'function': func_name,
                    'durationMs': round(duration * 1000, 2)
                })
                
                return result
            except Exception as e:
                duration = time.time() - start_time
                logger.logger.error({
                    'event': 'function_failed',
                    'function': func_name,
                    'durationMs': round(duration * 1000, 2),
                    'error': str(e),
                    'stackTrace': traceback.format_exc()
                })
                raise e
        return decorated_function
    return decorator

# 分布式追踪ID注入
def inject_trace_id():
    """注入追踪ID到请求"""
    if 'X-Trace-Id' not in request.headers:
        trace_id = str(uuid.uuid4())
        g.trace_id = trace_id
    else:
        g.trace_id = request.headers.get('X-Trace-Id')

# ELK/Loki日志适配器
class LogAdapter:
    def __init__(self, logger):
        self.logger = logger

    def log_structured(self, level, message, **kwargs):
        """记录结构化日志"""
        log_data = {'message': message}
        log_data.update(kwargs)
        
        if level.upper() == 'INFO':
            self.logger.logger.info(log_data)
        elif level.upper() == 'ERROR':
            self.logger.logger.error(log_data)
        elif level.upper() == 'WARNING':
            self.logger.logger.warning(log_data)
        elif level.upper() == 'DEBUG':
            self.logger.logger.debug(log_data)
        else:
            self.logger.logger.info(log_data)

    def log_delete_event(self, user_id, resource_type, resource_ids, operation, details=None):
        """记录删除事件"""
        self.log_structured(
            'INFO',
            'Resource deletion event',
            userId=user_id,
            resourceType=resource_type,
            resourceIds=resource_ids,
            operation=operation,
            details=details,
            eventType='RESOURCE_DELETION'
        )

    def log_security_event(self, user_id, event_type, details=None):
        """记录安全事件"""
        self.log_structured(
            'WARNING',
            'Security event detected',
            userId=user_id,
            eventType=event_type,
            details=details,
            category='SECURITY'
        )

# 初始化日志系统
def init_logging_system(app):
    """初始化日志系统"""
    # 创建日志管理器
    log_manager = LogManager(app_name="DeleteModule")
    
    # 创建日志适配器
    log_adapter = LogAdapter(log_manager)
    
    # 启用请求追踪
    trace_requests(app, log_manager)
    
    # 注入到应用配置
    app.log_manager = log_manager
    app.log_adapter = log_adapter
    
    # 注入追踪ID
    @app.before_request
    def inject_tracing():
        inject_trace_id()
    
    return log_manager, log_adapter

# 使用示例
if __name__ == "__main__":
    # 示例：如何使用日志系统
    print("Logging system initialized")