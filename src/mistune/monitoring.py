import time
import logging
import json
from typing import Dict, List, Any, Optional

class Monitoring:
    """运行时监控类，提供性能监控、内容统计和错误日志功能"""
    def __init__(self, enabled: bool = True, log_level: int = logging.INFO):
        self.enabled = enabled
        self.log_level = log_level
        self.performance_data: Dict[str, float] = {}
        self.content_stats: Dict[str, int] = {}
        self.error_logs: List[Dict[str, Any]] = []
        
        # 配置日志记录器
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(log_level)
        
        # 添加控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)
    
    def start_timer(self, name: str) -> None:
        """开始性能计时"""
        if self.enabled:
            self.performance_data[f"{name}_start"] = time.time()
    
    def stop_timer(self, name: str) -> float:
        """停止性能计时并返回耗时(秒)"""
        if self.enabled and f"{name}_start" in self.performance_data:
            start_time = self.performance_data.pop(f"{name}_start")
            elapsed = time.time() - start_time
            self.performance_data[f"{name}_elapsed"] = elapsed
            return elapsed
        return 0.0
    
    def record_content_stats(self, text: str, block_count: int, inline_count: int) -> None:
        """记录内容统计信息"""
        if self.enabled:
            self.content_stats = {
                "character_count": len(text),
                "block_count": block_count,
                "inline_count": inline_count,
            }
    
    def log_error(self, error_type: str, error_message: str, context: Optional[Dict[str, Any]] = None, traceback: Optional[str] = None) -> None:
        """记录错误日志"""
        if self.enabled:
            error_log = {
                "timestamp": time.time(),
                "error_type": error_type,
                "error_message": error_message,
                "context": context or {},
                "traceback": traceback,
            }
            self.error_logs.append(error_log)
            
            # 同时记录到日志记录器
            self.logger.error(f"{error_type}: {error_message}")
            if context:
                self.logger.error(f"Context: {json.dumps(context)}")
            if traceback:
                self.logger.error(f"Traceback: {traceback}")
    
    def get_performance_data(self) -> Dict[str, float]:
        """获取性能数据"""
        return self.performance_data.copy()
    
    def get_content_stats(self) -> Dict[str, int]:
        """获取内容统计信息"""
        return self.content_stats.copy()
    
    def get_error_logs(self) -> List[Dict[str, Any]]:
        """获取错误日志"""
        return self.error_logs.copy()
    
    def reset(self) -> None:
        """重置所有监控数据"""
        self.performance_data.clear()
        self.content_stats.clear()
        self.error_logs.clear()