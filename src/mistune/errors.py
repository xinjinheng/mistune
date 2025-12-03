class MistuneError(Exception):
    """Mistune 统一异常基类"""
    def __init__(self, message: str = "", context: dict | None = None):
        super().__init__(message)
        self.message = message
        self.context = context or {}

class MistuneParseError(MistuneError):
    """解析过程中发生的异常"""
    def __init__(self, message: str = "解析错误", context: dict | None = None):
        super().__init__(message, context)

class MistuneRenderError(MistuneError):
    """渲染过程中发生的异常"""
    def __init__(self, message: str = "渲染错误", context: dict | None = None):
        super().__init__(message, context)

class MistunePluginError(MistuneError):
    """插件相关异常"""
    def __init__(self, message: str = "插件错误", context: dict | None = None):
        super().__init__(message, context)

class MistuneTimeoutError(MistuneError):
    """解析超时异常"""
    def __init__(self, message: str = "解析超时", context: dict | None = None):
        super().__init__(message, context)