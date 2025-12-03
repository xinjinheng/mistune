class MistuneError(Exception):
    """Mistune的统一异常基类"""
    def __init__(self, message: str, context: dict = None):
        super().__init__(message)
        self.context = context or {}
        self.message = message

    def __str__(self):
        base = super().__str__()
        if self.context:
            context_str = ", ".join(f"{k}={v}" for k, v in self.context.items())
            return f"{base} ({context_str})"
        return base


class MistuneParseError(MistuneError):
    """解析过程中发生的异常"""
    pass


class MistuneRenderError(MistuneError):
    """渲染过程中发生的异常"""
    pass


class MistunePluginError(MistuneError):
    """插件相关的异常"""
    pass


class MistuneTimeoutError(MistuneError):
    """解析超时异常"""
    pass


class MistuneConfigurationError(MistuneError):
    """配置错误异常"""
    pass
