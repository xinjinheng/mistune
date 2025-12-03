import time
import threading
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Union

from .block_parser import BlockParser
from .core import BaseRenderer, BlockState
from .inline_parser import InlineParser
from .plugins import Plugin
from .errors import (
    MistuneError, MistuneParseError, MistuneRenderError, 
    MistunePluginError, MistuneTimeoutError, MistuneRecursionError,
    wrap_exception
)
from .monitoring import (
    MonitoringData, Timer, TimeoutManager, RecursionGuard,
    ErrorHandler, LogLevel, DetailLevel, default_log_handler
)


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
    :param parse_timeout: timeout for parsing in seconds (default: 5.0)
    :param max_recursion_depth: maximum recursion depth for parsing (default: 100)
    :param error_handler: custom error handler
    :param monitoring_enabled: enable performance monitoring (default: True)
    :param detail_level: detail level for error messages (default: DetailLevel.DETAILED)
    """

    def __init__(
        self,
        renderer: Optional[BaseRenderer] = None,
        block: Optional[BlockParser] = None,
        inline: Optional[InlineParser] = None,
        plugins: Optional[Iterable[Plugin]] = None,
        parse_timeout: float = 5.0,
        max_recursion_depth: int = 100,
        error_handler: Optional[ErrorHandler] = None,
        monitoring_enabled: bool = True,
        detail_level: DetailLevel = DetailLevel.DETAILED,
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

        # Configuration
        self.parse_timeout = parse_timeout
        self.max_recursion_depth = max_recursion_depth
        self.monitoring_enabled = monitoring_enabled
        self.detail_level = detail_level
        
        # Error handling
        if error_handler is None:
            error_handler = ErrorHandler(
                detail_level=detail_level,
                monitoring_enabled=monitoring_enabled,
                log_handler=default_log_handler
            )
        self.error_handler = error_handler
        
        # Thread-local storage for monitoring data
        self._thread_local = threading.local()
        
        # Load plugins with error handling
        if plugins:
            for plugin in plugins:
                self._load_plugin(plugin)

    def use(self, plugin: Plugin) -> None:
        """Load a plugin with error handling."""
        self._load_plugin(plugin)
        
    def _load_plugin(self, plugin: Plugin) -> None:
        """Load a plugin with proper error handling."""
        try:
            plugin(self)
        except Exception as e:
            error = MistunePluginError(
                f"Failed to load plugin: {plugin}",
                context={"original_error": str(e)}
            )
            self.error_handler.handle_error(error, LogLevel.ERROR)
            raise

    def render_state(self, state: BlockState) -> Union[str, List[Dict[str, Any]]]:
        """Render parsed tokens with monitoring and error handling."""
        monitoring = self._get_current_monitoring()
        
        with Timer("render", monitoring.stats if monitoring else None):
            try:
                data = self._iter_render(state.tokens, state)
                if self.renderer:
                    return self.renderer(data, state)
                return list(data)
            except Exception as e:
                error = wrap_exception(
                    e, "Rendering failed", state.src, state.cursor
                )
                self.error_handler.handle_error(error, LogLevel.ERROR)
                raise MistuneRenderError(f"Rendering failed: {e}") from e

    def _iter_render(self, tokens: Iterable[Dict[str, Any]], state: BlockState) -> Iterable[Dict[str, Any]]:
        """Iterate through tokens with recursion guard and error handling."""
        monitoring = self._get_current_monitoring()
        
        with RecursionGuard(self.max_recursion_depth):
            for tok in tokens:
                try:
                    if "children" in tok:
                        children = self._iter_render(tok["children"], state)
                        tok["children"] = list(children)
                    elif "text" in tok:
                        text = tok.pop("text")
                        # process inline text
                        # avoid striping emsp or other unicode spaces
                        with Timer("inline_parse", monitoring.stats if monitoring else None):
                            tok["children"] = self.inline(text.strip(" \r\n\t\f"), state.env)
                    
                    if monitoring:
                        monitoring.stats.inline_count += 1
                        
                    yield tok
                except Exception as e:
                    error = wrap_exception(
                        e, f"Error rendering token {tok.get('type', 'unknown')}", 
                        state.src, state.cursor
                    )
                    self.error_handler.handle_error(error, LogLevel.WARNING)
                    # Skip this token and continue
                    continue

    def parse(self, s: str, state: Optional[BlockState] = None) -> Tuple[Union[str, List[Dict[str, Any]]], BlockState]:
        """Parse and convert the given markdown string. If renderer is None,
        the returned **result** will be parsed markdown tokens.

        :param s: markdown string
        :param state: instance of BlockState
        :returns: result, state
        """
        if state is None:
            state = self.block.state_cls()

        # normalize line separator
        s = s.replace("\r\n", "\n")
        s = s.replace("\r", "\n")
        if not s.endswith("\n"):
            s += "\n"

        state.process(s)
        
        # Initialize monitoring
        monitoring = self.error_handler.start_monitoring()
        if monitoring:
            monitoring.stats.char_count = len(s)
            self._set_current_monitoring(monitoring)
        
        try:
            # Apply timeout
            with TimeoutManager(self.parse_timeout):
                # Before parse hooks
                for hook in self.before_parse_hooks:
                    try:
                        hook(self, state)
                    except Exception as e:
                        error = wrap_exception(e, "Before parse hook failed", s, state.cursor)
                        self.error_handler.handle_error(error, LogLevel.WARNING)
                
                # Block parsing
                with Timer("block_parse", monitoring.stats if monitoring else None):
                    try:
                        self.block.parse(state)
                        if monitoring:
                            monitoring.stats.block_count = len(state.tokens)
                    except Exception as e:
                        error = wrap_exception(e, "Block parsing failed", s, state.cursor)
                        self.error_handler.handle_error(error, LogLevel.ERROR)
                        raise MistuneParseError(f"Block parsing failed: {e}") from e
                
                # Before render hooks
                for hook2 in self.before_render_hooks:
                    try:
                        hook2(self, state)
                    except Exception as e:
                        error = wrap_exception(e, "Before render hook failed", s, state.cursor)
                        self.error_handler.handle_error(error, LogLevel.WARNING)
                
                # Render
                result = self.render_state(state)
                
                # After render hooks
                for hook3 in self.after_render_hooks:
                    try:
                        result = hook3(self, result, state)
                    except Exception as e:
                        error = wrap_exception(e, "After render hook failed", s, state.cursor)
                        self.error_handler.handle_error(error, LogLevel.WARNING)
                
                return result, state
                
        except TimeoutError as e:
            error = MistuneTimeoutError(
                f"Parsing timed out after {self.parse_timeout} seconds",
                self.parse_timeout,
                context={"source_length": len(s), "parsed_tokens": len(state.tokens) if state else 0}
            )
            self.error_handler.handle_error(error, LogLevel.CRITICAL)
            raise
        
        except RecursionError as e:
            error = MistuneRecursionError(
                f"Maximum recursion depth exceeded ({self.max_recursion_depth})",
                self.max_recursion_depth,
                context={"source_length": len(s)}
            )
            self.error_handler.handle_error(error, LogLevel.CRITICAL)
            raise
            
        finally:
            # Clean up monitoring
            self._set_current_monitoring(None)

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
        
    def _get_current_monitoring(self) -> Optional[MonitoringData]:
        """Get current monitoring data for this thread."""
        return getattr(self._thread_local, 'monitoring', None)
        
    def _set_current_monitoring(self, monitoring: Optional[MonitoringData]) -> None:
        """Set current monitoring data for this thread."""
        self._thread_local.monitoring = monitoring
        
    def get_monitoring_data(self) -> Optional[MonitoringData]:
        """Get the latest monitoring data.
        
        Note: This should be called immediately after parsing to get accurate data.
        """
        return self._get_current_monitoring()
        
    def reset_monitoring(self) -> None:
        """Reset monitoring data."""
        self._set_current_monitoring()
