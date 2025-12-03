"""Mistune exceptions and error handling."""
import sys
import traceback
from typing import Optional, Dict, Any


class MistuneError(Exception):
    """Base exception class for all mistune errors.
    
    Attributes:
        message: Error message
        context: Additional context information about the error
        line: Line number where the error occurred (if applicable)
        column: Column number where the error occurred (if applicable)
        source: Source content where the error occurred (if applicable)
    """
    
    def __init__(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        line: Optional[int] = None,
        column: Optional[int] = None,
        source: Optional[str] = None
    ):
        super().__init__(message)
        self.message = message
        self.context = context or {}
        self.line = line
        self.column = column
        self.source = source
        
    def __str__(self) -> str:
        """Return a string representation of the error."""
        parts = [self.message]
        
        if self.line is not None:
            parts.append(f"Line {self.line}")
            if self.column is not None:
                parts[-1] += f", Column {self.column}"
        
        if self.context:
            context_str = ", ".join(f"{k}={v}" for k, v in self.context.items())
            parts.append(f"Context: {context_str}")
            
        return "; ".join(parts)
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert error to a dictionary for logging/export."""
        return {
            "error_type": self.__class__.__name__,
            "message": self.message,
            "context": self.context,
            "line": self.line,
            "column": self.column,
            "source": self.source,
            "traceback": traceback.format_exc()
        }


class MistuneParseError(MistuneError):
    """Exception raised during markdown parsing."""
    pass


class MistuneRenderError(MistuneError):
    """Exception raised during markdown rendering."""
    pass


class MistunePluginError(MistuneError):
    """Exception raised during plugin loading or execution."""
    pass


class MistuneTimeoutError(MistuneError):
    """Exception raised when parsing/rendering exceeds timeout."""
    
    def __init__(
        self,
        message: str,
        timeout: float,
        context: Optional[Dict[str, Any]] = None,
        line: Optional[int] = None,
        column: Optional[int] = None,
        source: Optional[str] = None
    ):
        super().__init__(message, context, line, column, source)
        self.timeout = timeout
        
    def __str__(self) -> str:
        """Return a string representation of the timeout error."""
        base_str = super().__str__()
        return f"{base_str}; Timeout: {self.timeout}s"
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert timeout error to a dictionary."""
        data = super().to_dict()
        data["timeout"] = self.timeout
        return data


class MistuneRecursionError(MistuneError):
    """Exception raised when maximum recursion depth is exceeded."""
    
    def __init__(
        self,
        message: str,
        max_depth: int,
        context: Optional[Dict[str, Any]] = None,
        line: Optional[int] = None,
        column: Optional[int] = None,
        source: Optional[str] = None
    ):
        super().__init__(message, context, line, column, source)
        self.max_depth = max_depth
        
    def __str__(self) -> str:
        """Return a string representation of the recursion error."""
        base_str = super().__str__()
        return f"{base_str}; Max Depth: {self.max_depth}"
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert recursion error to a dictionary."""
        data = super().to_dict()
        data["max_depth"] = self.max_depth
        return data


def get_error_context(source: str, position: int) -> Dict[str, Any]:
    """Get context information for an error at a specific position in the source.
    
    Args:
        source: The source content
        position: The character position where the error occurred
        
    Returns:
        Dictionary with line, column, and surrounding context
    """
    if position < 0 or position >= len(source):
        return {"line": 1, "column": 1, "surrounding": ""}
        
    lines = source.splitlines()
    current_line = 1
    current_pos = 0
    
    for i, line in enumerate(lines):
        line_length = len(line) + 1  # +1 for newline
        if current_pos + line_length > position:
            current_line = i + 1
            column = position - current_pos + 1
            
            # Get surrounding lines
            start = max(0, i - 2)
            end = min(len(lines), i + 3)
            surrounding = []
            
            for j in range(start, end):
                prefix = "> " if j == i else "  "
                surrounding.append(f"{prefix}{lines[j]}")
                if j == i:
                    # Add caret to show column
                    caret = "  " + " " * (column - 1) + "^"
                    surrounding.append(caret)
                    
            return {
                "line": current_line,
                "column": column,
                "surrounding": "\n".join(surrounding)
            }
            
        current_pos += line_length
        
    return {"line": len(lines), "column": 1, "surrounding": ""}


def wrap_exception(
    exc: Exception,
    message: str,
    source: Optional[str] = None,
    position: Optional[int] = None
) -> MistuneError:
    """Wrap a native exception into a mistune error.
    
    Args:
        exc: The original exception
        message: Error message
        source: Source content where the error occurred
        position: Position in the source where the error occurred
        
    Returns:
        A MistuneError subclass appropriate for the exception type
    """
    context = {}
    line = None
    column = None
    
    if source and position is not None:
        error_context = get_error_context(source, position)
        line = error_context["line"]
        column = error_context["column"]
        context.update(error_context)
        
    context["original_error"] = str(exc)
    context["original_type"] = exc.__class__.__name__
    
    if isinstance(exc, (TimeoutError,)):
        return MistuneTimeoutError(message, 5.0, context, line, column, source)
    elif isinstance(exc, RecursionError):
        return MistuneRecursionError(message, sys.getrecursionlimit(), context, line, column, source)
    elif isinstance(exc, (TypeError, ValueError, IndexError, KeyError)):
        return MistuneParseError(message, context, line, column, source)
    else:
        return MistuneError(message, context, line, column, source)