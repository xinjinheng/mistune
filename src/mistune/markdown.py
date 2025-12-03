from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Union
import traceback
import time

from .block_parser import BlockParser
from .core import BaseRenderer, BlockState
from .inline_parser import InlineParser
from .plugins import Plugin
from .errors import (
    MistuneError, MistuneParseError, MistuneRenderError, 
    MistunePluginError, MistuneConfigurationError
)
from .monitoring import Monitor, get_monitor
from .timeout import TimeoutController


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
        parse_timeout: float = 5.0,
        monitor: Optional[Monitor] = None,
        error_handler: Optional[Callable[[Exception], Any]] = None,
        max_recursion_depth: int = 100,
    ):
        if block is None:
            block = BlockParser()

        if inline is None:
            inline = InlineParser()

        self.renderer = renderer
        self.block: BlockParser = block
        self.inline: InlineParser = inline
        self.before_parse_hooks: List[Callable[["Markdown", BlockState], None]] = []
        self.before_render_hooks: List[Callable[["Markdown", BlockState], Any]] = []
        self.after_render_hooks: List[
            Callable[["Markdown", Union[str, List[Dict[str, Any]]], BlockState], Union[str, List[Dict[str, Any]]]]
        ] = []
        
        # 新添加的配置
        self.parse_timeout = parse_timeout
        self.monitor = monitor or get_monitor()
        self.error_handler = error_handler
        self.max_recursion_depth = max_recursion_depth
        
        # 插件加载处理
        if plugins:
            for plugin in plugins:
                try:
                    plugin(self)
                except Exception as e:
                    raise MistunePluginError(
                        f"插件加载失败: {type(plugin).__name__}",
                        context={"plugin_name": type(plugin).__name__, "error": str(e)}
                    ) from e

    def use(self, plugin: Plugin) -> None:
        try:
            plugin(self)
        except Exception as e:
            raise MistunePluginError(
                f"插件加载失败: {type(plugin).__name__}",
                context={"plugin_name": type(plugin).__name__, "error": str(e)}
            ) from e

    def render_state(self, state: BlockState) -> Union[str, List[Dict[str, Any]]]:
        self.monitor.start_timer("render")
        try:
            data = self._iter_render(state.tokens, state)
            if self.renderer:
                return self.renderer(data, state)
            return list(data)
        except Exception as e:
            # 记录渲染错误
            self.monitor.record_error(e, {
                "operation": "render",
                "token_count": len(state.tokens),
                "current_cursor": state.cursor
            })
            
            # 转换为MistuneRenderError
            if not isinstance(e, MistuneError):
                raise MistuneRenderError(
                    f"渲染过程中发生错误: {str(e)}",
                    context={"original_error": type(e).__name__}
                ) from e
            raise
        finally:
            self.monitor.stop_timer("render")

    def _iter_render(self, tokens: Iterable[Dict[str, Any]], state: BlockState, depth: int = 0) -> Iterable[Dict[str, Any]]:
        # 检查递归深度
        if depth > self.max_recursion_depth:
            raise MistuneRenderError(
                "渲染递归深度超出限制",
                context={"max_depth": self.max_recursion_depth, "current_depth": depth}
            )
        
        for tok in tokens:
            try:
                if "children" in tok:
                    children = self._iter_render(tok["children"], state, depth + 1)
                    tok["children"] = list(children)
                elif "text" in tok:
                    text = tok.pop("text")
                    # process inline text
                    # avoid striping emsp or other unicode spaces
                    try:
                        tok["children"] = self.inline(text.strip(" \r\n\t\f"), state.env)
                    except Exception as e:
                        # 内联解析错误处理
                        self.monitor.record_error(e, {
                            "operation": "inline_parse",
                            "text": text[:100] + "..." if len(text) > 100 else text,
                            "token_type": tok.get("type", "unknown")
                        })
                        # 降级处理：将文本原样保留
                        tok["children"] = [{"type": "text", "raw": text}]
                yield tok
            except Exception as e:
                # 记录单个token渲染错误
                self.monitor.record_error(e, {
                    "operation": "token_render",
                    "token_type": tok.get("type", "unknown"),
                    "token": str(tok)[:200],
                    "recursion_depth": depth
                })
                # 容错处理：跳过错误的token，继续处理下一个
                continue

    def parse(self, s: str, state: Optional[BlockState] = None) -> Tuple[Union[str, List[Dict[str, Any]]], BlockState]:
        """Parse and convert the given markdown string. If renderer is None,
        the returned **result** will be parsed markdown tokens.

        :param s: markdown string
        :param state: instance of BlockState
        :returns: result, state
        """
        self.monitor.reset()
        self.monitor.metrics.start_time = self.monitor._timers.get("parse", time.time())
        
        try:
            if state is None:
                state = self.block.state_cls()

            # normalize line separator
            s = s.replace("\r\n", "\n")
            s = s.replace("\r", "\n")
            if not s.endswith("\n"):
                s += "\n"

            state.process(s)
            
            # 记录内容统计信息
            self.monitor.update_content_stats(
                total_chars=len(s),
                block_count=0,  # 后续会更新
                inline_count=0,  # 后续会更新
                token_count=0   # 后续会更新
            )

            # 执行before_parse钩子
            for hook in self.before_parse_hooks:
                try:
                    hook(self, state)
                except Exception as e:
                    self.monitor.record_error(e, {"hook_name": hook.__name__, "hook_type": "before_parse"})
                    if self.error_handler:
                        self.error_handler(e)

            # 块解析超时控制
            controller = TimeoutController(self.parse_timeout)
            with controller.timeout_context("block_parse"):
                self.monitor.start_timer("block_parse")
                try:
                    self.block.parse(state)
                finally:
                    self.monitor.stop_timer("block_parse")

            # 更新内容统计信息
            self.monitor.update_content_stats(
                total_chars=len(s),
                block_count=len([t for t in state.tokens if t.get("type") not in ["text", "inline"]]),
                inline_count=len([t for t in state.tokens if t.get("type") == "inline"]),
                token_count=len(state.tokens)
            )

            # 执行before_render钩子
            for hook2 in self.before_render_hooks:
                try:
                    hook2(self, state)
                except Exception as e:
                    self.monitor.record_error(e, {"hook_name": hook2.__name__, "hook_type": "before_render"})
                    if self.error_handler:
                        self.error_handler(e)

            result = self.render_state(state)

            # 执行after_render钩子
            for hook3 in self.after_render_hooks:
                try:
                    result = hook3(self, result, state)
                except Exception as e:
                    self.monitor.record_error(e, {"hook_name": hook3.__name__, "hook_type": "after_render"})
                    if self.error_handler:
                        self.error_handler(e)
                        
            self.monitor.metrics.end_time = time.time()
            return result, state
            
        except Exception as e:
            self.monitor.metrics.end_time = time.time()
            
            # 记录解析错误
            self.monitor.record_error(e, {
                "operation": "parse",
                "input_length": len(s) if 's' in locals() else 0,
                "current_state": state.__dict__ if 'state' in locals() and state else {}
            })
            
            # 转换为MistuneParseError
            if not isinstance(e, MistuneError):
                raise MistuneParseError(
                    f"解析过程中发生错误: {str(e)}",
                    context={"original_error": type(e).__name__}
                ) from e
            
            # 如果有自定义错误处理器，调用它
            if self.error_handler:
                self.error_handler(e)
            
            raise

    def read(
        self, filepath: str, encoding: str = "utf-8", state: Optional[BlockState] = None
    ) -> Tuple[Union[str, List[Dict[str, Any]]], BlockState]:
        try:
            if state is None:
                state = self.block.state_cls()

            state.env["__file__"] = filepath
            with open(filepath, "rb") as f:
                s = f.read()

            s2 = s.decode(encoding)
            return self.parse(s2, state)
        except Exception as e:
            # 记录文件读取错误
            self.monitor.record_error(e, {
                "operation": "read_file",
                "filepath": filepath,
                "encoding": encoding
            })
            
            # 转换为MistuneError
            if not isinstance(e, MistuneError):
                raise MistuneParseError(
                    f"读取文件失败: {str(e)}",
                    context={"filepath": filepath, "encoding": encoding, "original_error": type(e).__name__}
                ) from e
            
            # 如果有自定义错误处理器，调用它
            if self.error_handler:
                self.error_handler(e)
            
            raise

    def __call__(self, s: str) -> Union[str, List[Dict[str, Any]]]:
        self.monitor.start_timer("parse")
        try:
            if s is None:
                s = "\n"
            return self.parse(s)[0]
        finally:
            self.monitor.stop_timer("parse")
