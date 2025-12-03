import os
import threading
import signal
import traceback
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Union

from .block_parser import BlockParser
from .core import BaseRenderer, BlockState
from .inline_parser import InlineParser
from .plugins import Plugin
from .errors import MistuneTimeoutError, MistuneParseError, MistuneRenderError, MistunePluginError
from .monitoring import Monitoring
from .fault_tolerance import FaultTolerance, handle_parsing_error, recover_parsing_state, check_and_validate_resources


class Markdown:
    """Markdown instance to convert markdown text into HTML or other formats.
    Here is an example with the HTMLRenderer::

        from mistune import HTMLRenderer

        md = Markdown(renderer=HTMLRenderer(escape=False))
        md('hello **world**')

    :param renderer: a renderer to convert parsed tokens
    :param block: block level syntax parser
    :param inline: inline level syntax parser
    :param plugins: mistune plugins to use
    """

    def __init__(
        self,
        renderer: Optional[BaseRenderer] = None,
        block: Optional[BlockParser] = None,
        inline: Optional[InlineParser] = None,
        plugins: Optional[Iterable[Plugin]] = None,
        parse_timeout: Optional[float] = 5.0,
        monitoring_enabled: bool = True,
        monitoring_log_level: int = 20,  # logging.INFO
        fault_tolerance_enabled: bool = True,
        fault_tolerance_config: Optional[Dict[str, Any]] = None,
    ):    
        if block is None:
            block = BlockParser()

        if inline is None:
            inline = InlineParser()

        self.renderer = renderer
        self.block: BlockParser = block
        self.inline: InlineParser = inline
        self.parse_timeout = parse_timeout
        
        # 初始化监控模块
        self.monitoring = Monitoring(enabled=monitoring_enabled, log_level=monitoring_log_level)
        
        # 初始化容错模块
        if fault_tolerance_config is None:
            fault_tolerance_config = {}
        self.fault_tolerance = FaultTolerance(
            enable_syntax_tolerance=fault_tolerance_config.get('enable_syntax_tolerance', True),
            enable_state_recovery=fault_tolerance_config.get('enable_state_recovery', True),
            enable_resource_check=fault_tolerance_config.get('enable_resource_check', True),
            max_recovery_attempts=fault_tolerance_config.get('max_recovery_attempts', 3),
        )
        self.before_parse_hooks: List[Callable[["Markdown", BlockState], None]] = []
        self.before_render_hooks: List[Callable[["Markdown", BlockState], Any]] = []
        self.after_render_hooks: List[
            Callable[["Markdown", Union[str, List[Dict[str, Any]]], BlockState], Union[str, List[Dict[str, Any]]]]
        ] = []

        if plugins:
            for plugin in plugins:
                plugin(self)

    def use(self, plugin: Plugin) -> None:
        plugin(self)

    def render_state(self, state: BlockState) -> Union[str, List[Dict[str, Any]]]:
        data = self._iter_render(state.tokens, state)
        if self.renderer:
            return self.renderer(data, state)
        return list(data)

    def _iter_render(self, tokens: Iterable[Dict[str, Any]], state: BlockState) -> Iterable[Dict[str, Any]]:
        for tok in tokens:
            if "children" in tok:
                children = self._iter_render(tok["children"], state)
                tok["children"] = list(children)
            elif "text" in tok:
                text = tok.pop("text")
                # process inline text
                # avoid striping emsp or other unicode spaces
                tok["children"] = self.inline(text.strip(" \r\n\t\f"), state.env)
            yield tok

    def parse(self, s: str, state: Optional[BlockState] = None) -> Tuple[Union[str, List[Dict[str, Any]]], BlockState]:
        """Parse and convert the given markdown string. If renderer is None,
        the returned **result** will be parsed markdown tokens.

        :param s: markdown string
        :param state: instance of BlockState
        :returns: result, state
        """
        if state is None:
            state = self.block.state_cls()

        # 开始整体解析计时
        self.monitoring.start_timer("total_parse")

        try:
            # 检查并验证资源引用
            resource_references = check_and_validate_resources(s)
            if resource_references:
                # 这里可以根据需要对资源引用进行处理
                pass

            # normalize line separator
            s = s.replace("\r\n", "\n")
            s = s.replace("\r", "\n")
            if not s.endswith("\n"):
                s += "\n"

            state.process(s)

            for hook in self.before_parse_hooks:
                hook(self, state)

            # 开始块解析计时
            self.monitoring.start_timer("block_parse")

            # 实现超时控制
            if self.parse_timeout is not None and self.parse_timeout > 0:
                if os.name == 'posix':
                    # Unix 系统使用 signal 实现超时
                    def handle_timeout(signum, frame):
                        raise MistuneTimeoutError(
                            "Markdown parsing timed out",
                            context={"timeout_seconds": self.parse_timeout, "text_length": len(s)}
                        )

                    # 保存原始的信号处理函数
                    original_handler = signal.signal(signal.SIGALRM, handle_timeout)
                    try:
                        # 设置超时信号
                        signal.alarm(int(self.parse_timeout))
                        # 执行解析
                        self.block.parse(state)
                    finally:
                        # 清除超时信号并恢复原始处理函数
                        signal.alarm(0)
                        signal.signal(signal.SIGALRM, original_handler)
                else:
                    # 非 Unix 系统使用 threading.Timer 实现超时
                    timeout_occurred = False

                    def handle_timeout():
                        nonlocal timeout_occurred
                        timeout_occurred = True

                    # 创建超时定时器
                    timer = threading.Timer(self.parse_timeout, handle_timeout)
                    try:
                        # 启动定时器
                        timer.start()
                        # 执行解析
                        self.block.parse(state)
                        # 检查是否超时
                        if timeout_occurred:
                            raise MistuneTimeoutError(
                                "Markdown parsing timed out",
                                context={"timeout_seconds": self.parse_timeout, "text_length": len(s)}
                            )
                    finally:
                        # 取消定时器
                        timer.cancel()
            else:
                # 没有设置超时，直接执行解析
                self.block.parse(state)

            # 停止块解析计时
            self.monitoring.stop_timer("block_parse")

            for hook2 in self.before_render_hooks:
                hook2(self, state)

            # 开始渲染计时
            self.monitoring.start_timer("render")

            result = self.render_state(state)

            # 停止渲染计时
            self.monitoring.stop_timer("render")

            for hook3 in self.after_render_hooks:
                result = hook3(self, result, state)

            # 记录内容统计信息
            block_count = len(state.tokens) if state else 0
            inline_count = 0
            if state and state.tokens:
                for token in state.tokens:
                    if 'children' in token:
                        inline_count += len(token['children'])

            self.monitoring.record_content_stats(s, block_count, inline_count)

            # 停止整体解析计时
            self.monitoring.stop_timer("total_parse")

            return result, state
        except Exception as e:
            # 记录错误日志
            self.monitoring.log_error(
                error_type=type(e).__name__,
                error_message=str(e),
                context={"text_length": len(s)},
                traceback=traceback.format_exc(),
            )

            # 停止所有计时
            self.monitoring.stop_timer("total_parse")
            self.monitoring.stop_timer("block_parse")
            self.monitoring.stop_timer("render")

            # 尝试容错处理
            if self.fault_tolerance and hasattr(self.fault_tolerance, 'is_recovery_possible'):
                if self.fault_tolerance.is_recovery_possible():
                    try:
                        # 尝试处理语法错误
                        fixed_s, new_state = handle_parsing_error(e, s, state)
                        
                        # 恢复解析状态
                        recovered_state = recover_parsing_state(new_state)
                        
                        # 记录恢复尝试
                        self.fault_tolerance.log_recovery_attempt(e, 'Syntax error recovery')
                        
                        # 重新尝试解析
                        return self.parse(fixed_s, recovered_state)
                    except Exception as recovery_error:
                        # 恢复失败，记录错误并重新抛出原始异常
                        self.monitoring.log_error(
                            error_type=type(recovery_error).__name__,
                            error_message=f"Recovery failed: {recovery_error}",
                            context={"text_length": len(s)},
                            traceback=traceback.format_exc(),
                        )

            # 如果无法恢复或容错机制未启用，重新抛出原始异常
            raise

    def read(
        self, filepath: str, encoding: str = "utf-8", state: Optional[BlockState] = None
    ) -> Tuple[Union[str, List[Dict[str, Any]]], BlockState]:
        if state is None:
            state = self.block.state_cls()

        state.env["__file__"] = filepath
        with open(filepath, "rb") as f:
            s = f.read()

        s2 = s.decode(encoding)
        return self.parse(s2, state)

    def __call__(self, s: str) -> Union[str, List[Dict[str, Any]]]:
        if s is None:
            s = "\n"
        return self.parse(s)[0]
    
    # 监控相关的方法
    def get_performance_data(self) -> Dict[str, float]:
        """获取性能数据"""
        return self.monitoring.get_performance_data()
    
    def get_content_stats(self) -> Dict[str, int]:
        """获取内容统计信息"""
        return self.monitoring.get_content_stats()
    
    def get_error_logs(self) -> List[Dict[str, Any]]:
        """获取错误日志"""
        return self.monitoring.get_error_logs()
    
    def reset_monitoring(self) -> None:
        """重置所有监控数据"""
        self.monitoring.reset()
    
    # 容错相关的方法
    def get_fault_tolerance_config(self) -> Dict[str, Any]:
        """获取容错机制配置"""
        if not self.fault_tolerance:
            return {}
        
        return {
            'enable_syntax_tolerance': self.fault_tolerance.enable_syntax_tolerance,
            'enable_state_recovery': self.fault_tolerance.enable_state_recovery,
            'enable_resource_check': self.fault_tolerance.enable_resource_check,
            'max_recovery_attempts': self.fault_tolerance.max_recovery_attempts,
        }
    
    def set_fault_tolerance_config(self, **kwargs) -> None:
        """设置容错机制配置"""
        if not self.fault_tolerance:
            return
        
        for key, value in kwargs.items():
            if hasattr(self.fault_tolerance, key):
                setattr(self.fault_tolerance, key, value)
    
    def get_recovery_attempts(self) -> int:
        """获取恢复尝试次数"""
        if not self.fault_tolerance:
            return 0
        
        return self.fault_tolerance.recovery_attempts
    
    def reset_recovery_counter(self) -> None:
        """重置恢复尝试计数器"""
        if self.fault_tolerance:
            self.fault_tolerance.reset_recovery_counter()
    
    def check_resource_references(self, s: str) -> List[Dict[str, Any]]:
        """检测文本中的资源引用"""
        return check_and_validate_resources(s)
