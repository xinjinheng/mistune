"""
mistune
~~~~~~~

A fast yet powerful Python Markdown parser with renderers and
plugins, compatible with sane CommonMark rules.

Documentation: https://mistune.lepture.com/
"""

from typing import Any, Dict, Iterable, List, Optional, Tuple, Union, Literal
from .block_parser import BlockParser
from .core import BaseRenderer, BlockState, InlineState
from .inline_parser import InlineParser
from .markdown import Markdown
from .plugins import Plugin, PluginRef, import_plugin
from .renderers.html import HTMLRenderer
from .util import escape, escape_url, safe_entity, unikey
from .errors import MistuneError, MistuneParseError, MistuneRenderError, MistunePluginError, MistuneTimeoutError
from .monitoring import Monitoring
from .fault_tolerance import FaultTolerance, global_fault_tolerance, handle_parsing_error, recover_parsing_state, check_and_validate_resources, get_fault_tolerance, set_fault_tolerance_config

RendererRef = Union[Literal["html", "ast"], BaseRenderer]


def create_markdown(
    escape: bool = True,
    hard_wrap: bool = False,
    renderer: Optional[RendererRef] = "html",
    plugins: Optional[Iterable[PluginRef]] = None,
    parse_timeout: Optional[float] = 5.0,
    monitoring_enabled: bool = True,
    monitoring_log_level: int = 20,  # logging.INFO
    fault_tolerance_enabled: bool = True,
    fault_tolerance_config: Optional[Dict[str, Any]] = None,
) -> Markdown:
    """Create a Markdown instance based on the given condition.

    :param escape: Boolean. If using html renderer, escape html.
    :param hard_wrap: Boolean. Break every new line into ``<br>``.
    :param renderer: renderer instance, default is HTMLRenderer.
    :param plugins: List of plugins.
    :param parse_timeout: Timeout for parsing in seconds.
    :param monitoring_enabled: Whether to enable monitoring.
    :param monitoring_log_level: Log level for monitoring.
    :param fault_tolerance_enabled: Whether to enable fault tolerance.
    :param fault_tolerance_config: Configuration for fault tolerance.

    This method is used when you want to re-use a Markdown instance::

        markdown = create_markdown(
            escape=False,
            hard_wrap=True,
        )
        # re-use markdown function
        markdown('.... your text ...')
    """
    if renderer == "ast":
        # explicit and more similar to 2.x's API
        renderer = None
    elif renderer == "html":
        renderer = HTMLRenderer(escape=escape)

    inline = InlineParser(hard_wrap=hard_wrap)
    real_plugins: Optional[Iterable[Plugin]] = None
    if plugins is not None:
        real_plugins = [import_plugin(n) for n in plugins]
    return Markdown(
        renderer=renderer,
        inline=inline,
        plugins=real_plugins,
        parse_timeout=parse_timeout,
        monitoring_enabled=monitoring_enabled,
        monitoring_log_level=monitoring_log_level,
        fault_tolerance_enabled=fault_tolerance_enabled,
        fault_tolerance_config=fault_tolerance_config,
    )


html: Markdown = create_markdown(
    escape=False,
    plugins=["strikethrough", "footnotes", "table", "speedup"],
    parse_timeout=5.0,
    monitoring_enabled=True,
    monitoring_log_level=20,
    fault_tolerance_enabled=True,
    fault_tolerance_config={},
)


__cached_parsers: Dict[Tuple[bool, Optional[RendererRef], Optional[Iterable[Any]]], Markdown] = {}


def markdown(
    text: str,
    escape: bool = True,
    renderer: Optional[RendererRef] = "html",
    plugins: Optional[Iterable[Any]] = None,
    parse_timeout: Optional[float] = 5.0,
    monitoring_enabled: bool = True,
    monitoring_log_level: int = 20,  # logging.INFO
    fault_tolerance_enabled: bool = True,
    fault_tolerance_config: Optional[Dict[str, Any]] = None,
) -> Union[str, List[Dict[str, Any]]]: 
    if renderer == "ast":
        # explicit and more similar to 2.x's API
        renderer = None
    key = (escape, renderer, plugins, parse_timeout, monitoring_enabled, monitoring_log_level, fault_tolerance_enabled, fault_tolerance_config)
    if key in __cached_parsers:
        return __cached_parsers[key](text)

    md = create_markdown(
        escape=escape,
        renderer=renderer,
        plugins=plugins,
        parse_timeout=parse_timeout,
        monitoring_enabled=monitoring_enabled,
        monitoring_log_level=monitoring_log_level,
        fault_tolerance_enabled=fault_tolerance_enabled,
        fault_tolerance_config=fault_tolerance_config,
    )
    # improve the speed for markdown parser creation
    __cached_parsers[key] = md
    return md(text)


__all__ = [
    "Markdown",
    "HTMLRenderer",
    "BlockParser",
    "BlockState",
    "BaseRenderer",
    "InlineParser",
    "InlineState",
    "escape",
    "escape_url",
    "safe_entity",
    "unikey",
    "html",
    "create_markdown",
    "markdown",
    "Monitoring",
    "FaultTolerance",
    "global_fault_tolerance",
    "handle_parsing_error",
    "recover_parsing_state",
    "check_and_validate_resources",
    "get_fault_tolerance",
    "set_fault_tolerance_config",
    "MistuneError",
    "MistuneParseError",
    "MistuneRenderError",
    "MistunePluginError",
    "MistuneTimeoutError",
]

__version__ = "3.1.4"
__homepage__ = "https://mistune.lepture.com/"
