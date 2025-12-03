import sys
import threading
import signal
from typing import Callable, Any, Optional
from contextlib import contextmanager
from .errors import MistuneTimeoutError


class TimeoutController:
    """超时控制器"""
    def __init__(self, timeout_seconds: float = 5.0):
        """
        初始化超时控制器
        
        :param timeout_seconds: 超时时间（秒），默认5秒
        """
        self.timeout_seconds = timeout_seconds
        self._timer: Optional[threading.Timer] = None
        self._timeout_occurred = False
        
    def _timeout_handler(self, signum: int, frame: Any) -> None:
        """信号超时处理函数（Unix系统）"""
        raise MistuneTimeoutError(
            f"解析超时（{self.timeout_seconds}秒）",
            context={
                "timeout_seconds": self.timeout_seconds,
                "operation": "parse",
                "stack_frame": frame,
            }
        )
        
    def _thread_timeout_handler(self) -> None:
        """线程超时处理函数（跨平台）"""
        self._timeout_occurred = True
        
    @contextmanager
    def timeout_context(self, operation_name: str = "parse"):
        """
        超时上下文管理器
        
        :param operation_name: 操作名称，用于错误信息
        """
        if self.timeout_seconds <= 0:
            yield
            return
            
        # 根据平台选择超时机制
        if sys.platform.startswith('win'):
            # Windows平台使用线程定时器
            self._timeout_occurred = False
            self._timer = threading.Timer(
                self.timeout_seconds,
                self._thread_timeout_handler
            )
            
            try:
                self._timer.start()
                yield
                
                if self._timeout_occurred:
                    raise MistuneTimeoutError(
                        f"{operation_name}超时（{self.timeout_seconds}秒）",
                        context={
                            "timeout_seconds": self.timeout_seconds,
                            "operation": operation_name,
                        }
                    )
            finally:
                if self._timer:
                    self._timer.cancel()
                    self._timer = None
        else:
            # Unix平台使用signal
            original_handler = signal.getsignal(signal.SIGALRM)
            
            try:
                signal.signal(signal.SIGALRM, self._timeout_handler)
                signal.alarm(int(self.timeout_seconds))
                yield
                signal.alarm(0)  # 取消闹钟
            except MistuneTimeoutError:
                # 重新抛出带有更详细信息的超时异常
                raise MistuneTimeoutError(
                    f"{operation_name}超时（{self.timeout_seconds}秒）",
                    context={
                        "timeout_seconds": self.timeout_seconds,
                        "operation": operation_name,
                    }
                )
            finally:
                signal.signal(signal.SIGALRM, original_handler)


def timeout_decorator(timeout_seconds: float = 5.0):
    """
    超时装饰器
    
    :param timeout_seconds: 超时时间（秒）
    """
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            controller = TimeoutController(timeout_seconds)
            with controller.timeout_context(f"{func.__name__}"):
                return func(*args, **kwargs)
        return wrapper
    return decorator
        def wrapper(*args, **kwargs) -> Any:
            controller = TimeoutController(timeout_seconds)
            with controller.timeout_context(func.__name__):
                return func(*args, **kwargs)
        return wrapper
    return decorator
