"""Mistune monitoring and performance tracking."""
import time
import json
import threading
from typing import Optional, Dict, Any, List, Callable
from enum import Enum
from .errors import MistuneError


class LogLevel(Enum):
    """Log levels for error reporting."""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class DetailLevel(Enum):
    """Detail levels for error information."""
    SIMPLE = "simple"
    DETAILED = "detailed"
    DEBUG = "debug"


class ParseStats:
    """Statistics about markdown parsing and rendering.
    
    Attributes:
        char_count: Number of characters in the source
        block_count: Number of block elements parsed
        inline_count: Number of inline elements parsed
        parse_time: Total parsing time in seconds
        render_time: Total rendering time in seconds
        block_parse_times: Time taken for each block type
        inline_parse_times: Time taken for each inline type
    """
    
    def __init__(self):
        self.char_count: int = 0
        self.block_count: int = 0
        self.inline_count: int = 0
        self.parse_time: float = 0.0
        self.render_time: float = 0.0
        self.block_parse_times: Dict[str, float] = {}
        self.inline_parse_times: Dict[str, float] = {}
        self.error_count: int = 0
        self.warning_count: int = 0
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert statistics to a dictionary."""
        return {
            "char_count": self.char_count,
            "block_count": self.block_count,
            "inline_count": self.inline_count,
            "parse_time": self.parse_time,
            "render_time": self.render_time,
            "block_parse_times": self.block_parse_times,
            "inline_parse_times": self.inline_parse_times,
            "error_count": self.error_count,
            "warning_count": self.warning_count
        }


class MonitoringData:
    """Container for all monitoring data.
    
    Attributes:
        stats: Parsing and rendering statistics
        errors: List of errors occurred
        warnings: List of warnings occurred
        metadata: Additional metadata
    """
    
    def __init__(self):
        self.stats: ParseStats = ParseStats()
        self.errors: List[Dict[str, Any]] = []
        self.warnings: List[Dict[str, Any]] = []
        self.metadata: Dict[str, Any] = {}
        self.start_time: float = time.time()
        
    def add_error(self, error: MistuneError, level: LogLevel = LogLevel.ERROR) -> None:
        """Add an error to the monitoring data."""
        error_data = error.to_dict()
        error_data["level"] = level.value
        error_data["timestamp"] = time.time()
        self.errors.append(error_data)
        self.stats.error_count += 1
        
    def add_warning(self, message: str, context: Optional[Dict[str, Any]] = None) -> None:
        """Add a warning to the monitoring data."""
        warning_data = {
            "message": message,
            "context": context or {},
            "timestamp": time.time()
        }
        self.warnings.append(warning_data)
        self.stats.warning_count += 1
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert all monitoring data to a dictionary."""
        return {
            "stats": self.stats.to_dict(),
            "errors": self.errors,
            "warnings": self.warnings,
            "metadata": self.metadata,
            "duration": time.time() - self.start_time
        }
        
    def to_json(self, indent: int = 2) -> str:
        """Convert monitoring data to JSON string."""
        return json.dumps(self.to_dict(), indent=indent, default=str)


class Timer:
    """Context manager for timing code execution."""
    
    def __init__(self, name: str, stats: Optional[ParseStats] = None):
        self.name = name
        self.stats = stats
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        
    def __enter__(self) -> "Timer":
        self.start_time = time.time()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time is not None:
            self.end_time = time.time()
            duration = self.end_time - self.start_time
            
            if self.stats:
                # Update stats based on timer name
                if self.name.startswith("block_"):
                    block_type = self.name[6:]
                    self.stats.block_parse_times[block_type] = \
                        self.stats.block_parse_times.get(block_type, 0.0) + duration
                elif self.name.startswith("inline_"):
                    inline_type = self.name[7:]
                    self.stats.inline_parse_times[inline_type] = \
                        self.stats.inline_parse_times.get(inline_type, 0.0) + duration


class TimeoutManager:
    """Cross-platform timeout manager.
    
    Uses signal on Unix-like systems and threading.Timer on Windows.
    """
    
    def __init__(self, timeout: float):
        self.timeout = timeout
        self.timer: Optional[threading.Timer] = None
        self.timed_out = False
        self._original_handler = None
        
    def _timeout_handler(self, signum=None, frame=None):
        """Handle timeout event."""
        self.timed_out = True
        raise TimeoutError(f"Operation timed out after {self.timeout} seconds")
        
    def start(self) -> None:
        """Start the timeout timer."""
        try:
            # Try signal-based timeout (Unix only)
            import signal
            self._original_handler = signal.getsignal(signal.SIGALRM)
            signal.signal(signal.SIGALRM, self._timeout_handler)
            signal.alarm(int(self.timeout))
        except (ImportError, AttributeError):
            # Fallback to threading-based timeout (cross-platform)
            self.timer = threading.Timer(self.timeout, self._timeout_handler)
            self.timer.start()
            
    def cancel(self) -> None:
        """Cancel the timeout timer."""
        if self.timer:
            self.timer.cancel()
            self.timer = None
        else:
            try:
                import signal
                if self._original_handler is not None:
                    signal.signal(signal.SIGALRM, self._original_handler)
                    signal.alarm(0)
            except (ImportError, AttributeError):
                pass
                
    def __enter__(self) -> "TimeoutManager":
        self.start()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cancel()


class RecursionGuard:
    """Guard against excessive recursion depth."""
    
    def __init__(self, max_depth: int = 100):
        self.max_depth = max_depth
        self.current_depth = 0
        self.lock = threading.Lock()
        
    def __enter__(self) -> "RecursionGuard":
        with self.lock:
            self.current_depth += 1
            if self.current_depth > self.max_depth:
                raise RecursionError(
                    f"Maximum recursion depth exceeded ({self.current_depth}/{self.max_depth})"
                )
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        with self.lock:
            self.current_depth -= 1


class ErrorHandler:
    """Error handler for mistune operations.
    
    Handles error logging, monitoring, and recovery strategies.
    """
    
    def __init__(
        self,
        detail_level: DetailLevel = DetailLevel.DETAILED,
        monitoring_enabled: bool = True,
        log_handler: Optional[Callable[[Dict[str, Any]], None]] = None
    ):
        self.detail_level = detail_level
        self.monitoring_enabled = monitoring_enabled
        self.log_handler = log_handler
        self._current_monitoring: Optional[MonitoringData] = None
        
    def start_monitoring(self) -> MonitoringData:
        """Start a new monitoring session."""
        if not self.monitoring_enabled:
            return MonitoringData()
            
        self._current_monitoring = MonitoringData()
        return self._current_monitoring
        
    def get_current_monitoring(self) -> Optional[MonitoringData]:
        """Get the current monitoring data."""
        return self._current_monitoring
        
    def handle_error(self, error: MistuneError, level: LogLevel = LogLevel.ERROR) -> None:
        """Handle an error occurrence."""
        # Add to monitoring data
        if self._current_monitoring:
            self._current_monitoring.add_error(error, level)
            
        # Log the error
        if self.log_handler:
            error_data = error.to_dict()
            error_data["level"] = level.value
            error_data["timestamp"] = time.time()
            self.log_handler(error_data)
            
    def handle_warning(self, message: str, context: Optional[Dict[str, Any]] = None) -> None:
        """Handle a warning occurrence."""
        # Add to monitoring data
        if self._current_monitoring:
            self._current_monitoring.add_warning(message, context)
            
    def format_error(self, error: MistuneError) -> str:
        """Format an error message based on detail level."""
        if self.detail_level == DetailLevel.SIMPLE:
            return str(error)
        elif self.detail_level == DetailLevel.DETAILED:
            error_dict = error.to_dict()
            lines = [str(error)]
            if "surrounding" in error_dict.get("context", {}):
                lines.append("\nContext:")
                lines.append(error_dict["context"]["surrounding"])
            return "\n".join(lines)
        else:  # DEBUG
            error_dict = error.to_dict()
            return json.dumps(error_dict, indent=2, default=str)


def default_log_handler(log_data: Dict[str, Any]) -> None:
    """Default log handler that prints to console."""
    level = log_data.get("level", "error").upper()
    error_type = log_data.get("error_type", "MistuneError")
    message = log_data.get("message", "Unknown error")
    
    print(f"[{level}] {error_type}: {message}")
    
    if "line" in log_data:
        print(f"  Line: {log_data['line']}, Column: {log_data.get('column', 'N/A')}")
        
    if "context" in log_data and "surrounding" in log_data["context"]:
        print("  Context:")
        print(f"  {log_data['context']['surrounding']}")
        
    if log_data.get("traceback"):
        print("  Traceback:")
        print(f"  {log_data['traceback']}")
        
    print()