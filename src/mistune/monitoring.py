import time
import json
import traceback
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ParseMetrics:
    """解析指标数据类"""
    start_time: float = 0.0
    end_time: float = 0.0
    block_parse_time: float = 0.0
    inline_parse_time: float = 0.0
    render_time: float = 0.0
    total_characters: int = 0
    block_count: int = 0
    inline_count: int = 0
    token_count: int = 0
    errors: List[Dict[str, Any]] = field(default_factory=list)


class Monitor:
    """运行时监控器"""
    def __init__(self, enabled: bool = True, detail_level: str = "detailed"):
        """
        初始化监控器
        
        :param enabled: 是否启用监控
        :param detail_level: 详情级别: simple, detailed, debug
        """
        self.enabled = enabled
        self.detail_level = detail_level
        self.metrics = ParseMetrics()
        self._timers: Dict[str, float] = {}
        
    def start_timer(self, name: str) -> None:
        """启动计时器"""
        if not self.enabled:
            return
        self._timers[name] = time.time()
        
    def stop_timer(self, name: str) -> float:
        """停止计时器并返回耗时"""
        if not self.enabled or name not in self._timers:
            return 0.0
        
        duration = time.time() - self._timers.pop(name)
        
        # 更新对应的指标
        if name == "block_parse":
            self.metrics.block_parse_time = duration
        elif name == "inline_parse":
            self.metrics.inline_parse_time = duration
        elif name == "render":
            self.metrics.render_time = duration
        
        return duration
        
    def record_error(self, error: Exception, context: Dict[str, Any] = None) -> None:
        """记录错误信息"""
        if not self.enabled:
            return
        
        error_info = {
            "timestamp": datetime.now().isoformat(),
            "error_type": type(error).__name__,
            "error_message": str(error),
            "context": context or {},
        }
        
        if self.detail_level in ("detailed", "debug"):
            error_info["stack_trace"] = traceback.format_exc()
        
        if self.detail_level == "debug":
            error_info["full_context"] = context.copy() if context else {}
        
        self.metrics.errors.append(error_info)
        
    def update_content_stats(self, total_chars: int, block_count: int, inline_count: int, token_count: int) -> None:
        """更新内容统计信息"""
        if not self.enabled:
            return
        
        self.metrics.total_characters = total_chars
        self.metrics.block_count = block_count
        self.metrics.inline_count = inline_count
        self.metrics.token_count = token_count
        
    def get_metrics(self) -> Dict[str, Any]:
        """获取监控指标"""
        if not self.enabled:
            return {}
        
        total_time = self.metrics.end_time - self.metrics.start_time if self.metrics.end_time else 0
        
        metrics = {
            "timing": {
                "total_time": total_time,
                "block_parse_time": self.metrics.block_parse_time,
                "inline_parse_time": self.metrics.inline_parse_time,
                "render_time": self.metrics.render_time,
            },
            "content": {
                "total_characters": self.metrics.total_characters,
                "block_count": self.metrics.block_count,
                "inline_count": self.metrics.inline_count,
                "token_count": self.metrics.token_count,
            },
            "errors": self.metrics.errors,
            "summary": {
                "error_count": len(self.metrics.errors),
                "has_errors": len(self.metrics.errors) > 0,
            },
        }
        
        return metrics
        
    def to_json(self) -> str:
        """将监控指标转换为JSON格式"""
        return json.dumps(self.get_metrics(), indent=2, ensure_ascii=False)
        
    def reset(self) -> None:
        """重置监控指标"""
        self.metrics = ParseMetrics()
        self._timers.clear()


# 全局监控器实例
_global_monitor = Monitor()

def get_monitor() -> Monitor:
    """获取全局监控器实例"""
    return _global_monitor

def set_monitor(monitor: Monitor) -> None:
    """设置全局监控器实例"""
    global _global_monitor
    _global_monitor = monitor


# 全局监控器实例
_global_monitor = Monitor()


def get_monitor() -> Monitor:
    """获取全局监控器实例"""
    return _global_monitor


def set_monitor(monitor: Monitor) -> None:
    """设置全局监控器实例"""
    global _global_monitor
    _global_monitor = monitor
