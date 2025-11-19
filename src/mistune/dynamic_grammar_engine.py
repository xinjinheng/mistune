import re
from typing import (Any, Callable, Dict, List, Match, MutableMapping, Optional, Pattern, Tuple, Union)
from .core import Parser, BlockState, InlineState
from .block_parser import BlockParser
from .inline_parser import InlineParser
from .markdown import Markdown


class DynamicGrammarEngine:
    """Dynamic grammar engine for mistune that supports context-aware syntax parsing."""
    
    def __init__(self, md: Markdown):
        self.md = md
        self.block_parser = md.block
        self.inline_parser = md.inline
        
        # Dynamic grammar rules
        self.dynamic_rules = {"block": {}, "inline": {}}
        
        # Context-aware triggers
        self.context_triggers = {"block": [], "inline": []}
        
        # Rule priority cache
        self.priority_cache = {}
        
        # Domain-specific rules loaded from metadata
        self.domain_rules = {}
        
        # Multi-modal semantic mapping
        self.semantic_mappings = {}
        
        # Initialize the engine
        self._setup()
    
    def _setup(self):
        """Setup the dynamic grammar engine."""
        # Add hooks to process metadata and context
        self.md.before_parse_hooks.append(self._process_metadata)
        self.md.before_render_hooks.append(self._process_semantic_mappings)
    
    def _process_metadata(self, md: Markdown, state: BlockState):
        """Process metadata at the beginning of the document."""
        # Check for YAML front matter
        if state.src.startswith("---"):
            end_pos = state.src.find("---", 3)
            if end_pos != -1:
                metadata_str = state.src[3:end_pos]
                metadata = self._parse_yaml_metadata(metadata_str)
                state.env["metadata"] = metadata
                
                # Load domain-specific rules based on metadata
                self._load_domain_rules(metadata)
                
                # 也支持HTML注释形式的元数据
                # <!-- type: math -->
        elif state.src.startswith("<!--"):
            comment_end = state.src.find("-->")
            if comment_end != -1:
                comment_content = state.src[4:comment_end].strip()
                metadata = self._parse_comment_metadata(comment_content)
                if metadata:
                    state.env["metadata"] = metadata
                    self._load_domain_rules(metadata)
    
    def _parse_yaml_metadata(self, metadata_str: str) -> Dict[str, Any]:
        """Parse YAML metadata string into a dictionary."""
        metadata = {}
        for line in metadata_str.strip().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue  # 跳过空行和注释
            if ":" in line:
                key, value = line.split(":", 1)
                value = value.strip()
                # 处理布尔值
                if value.lower() in ["true", "false"]:
                    value = value.lower() == "true"
                # 处理数字
                elif value.isdigit():
                    value = int(value)
                elif "." in value and value.replace(".", "").isdigit():
                    value = float(value)
                metadata[key.strip()] = value
        return metadata
    
    def _parse_comment_metadata(self, comment_str: str) -> Dict[str, Any]:
        """Parse HTML comment metadata string into a dictionary."""
        metadata = {}
        for line in comment_str.splitlines():
            line = line.strip()
            if ":" in line:
                key, value = line.split(":", 1)
                metadata[key.strip()] = value.strip()
        return metadata
    
    def _load_domain_rules(self, metadata: Dict[str, Any]):
        """Load domain-specific rules based on document metadata."""
        # Example: Load math rules if metadata contains "type: math"
        if metadata.get("type") == "math":
            self._load_math_rules()
        
        # Example: Load flowchart rules if metadata contains "type: diagram"
        if metadata.get("type") == "diagram":
            self._load_flowchart_rules()
    
    def _load_math_rules(self):
        """Load mathematical formula rules."""
        # Block math: $$ ... $$ with support for multi-line
        block_math_pattern = r"^\s*\$\$(.*?)^\s*\$\$\s*$"  # 使用多行匹配
        def parse_block_math(parser: BlockParser, m: Match[str], state: BlockState) -> int:
            math_content = m.group(1).strip()
            state.append_token({
                "type": "block_math",
                "raw": math_content
            })
            return m.end()
        
        self.register_block_rule("block_math", block_math_pattern, parse_block_math, before="paragraph")
        
        # Inline math: $ ... $ with support for escaped $ inside
        inline_math_pattern = r"\$(?!\$)([^\\\$]*)(?:\\(?:.|\r?\n)[^\\\$]*)*[^\\]\$"
        def parse_inline_math(parser: InlineParser, m: Match[str], state: InlineState) -> int:
            math_content = m.group(0)[1:-1].strip()  # 移除前后的$
            # 处理转义的$
            math_content = re.sub(r"\\\$", "$", math_content)
            state.append_token({
                "type": "inline_math",
                "raw": math_content
            })
            return m.end()
        
        self.register_inline_rule("inline_math", inline_math_pattern, parse_inline_math, before="link")
    
    def _load_flowchart_rules(self):
        """Load flowchart rules."""
        # 支持flowchart和mermaid两种语法
        flowchart_pattern = r"^```(flowchart|mermaid)\n(.*?)^```"
        def parse_flowchart(parser: BlockParser, m: Match[str], state: BlockState) -> int:
            chart_type = m.group(1)
            flowchart_content = m.group(2).strip()
            # Generate chart structure tree
            chart_tree = self._parse_flowchart_content(flowchart_content)
            state.append_token({
                "type": "flowchart",
                "raw": flowchart_content,
                "attrs": {"tree": chart_tree, "type": chart_type}
            })
            return m.end()
        
        self.register_block_rule("flowchart", flowchart_pattern, parse_flowchart, before="paragraph")
    
    def _parse_flowchart_content(self, content: str) -> Dict[str, Any]:
        """Parse flowchart content into a structure tree."""
        tree = {"nodes": [], "edges": [], "directive": ""}
        for line in content.strip().splitlines():
            line = line.strip()
            if not line or line.startswith("//") or line.startswith("#"):
                continue  # 跳过空行和注释
            
            if line.startswith("graph") or line.startswith("flowchart"):
                tree["directive"] = line
                continue
            
            if "-->":
                src, dst = line.split("-->", 1)
                # 提取节点和边的样式
                src_node = src.strip()
                dst_node = dst.strip()
                edge_style = ""
                
                # 处理有样式的边，如 -->|label|
                if "|" in dst_node:
                    dst_node, edge_style = dst_node.split("|", 1)
                    edge_style = edge_style.rstrip(";")
                
                tree["edges"].append({
                    "src": src_node,
                    "dst": dst_node.rstrip(";")
                })
            elif ":" in line and not line.startswith("title") and not line.startswith("class"):
                # 处理节点定义，如 A[Start]
                node_id, node_label = line.split(":", 1)
                tree["nodes"].append({"id": node_id.strip(), "label": node_label.rstrip(";")})
            else:
                tree["nodes"].append(line.rstrip(";",))
        return tree
    
    def register_block_rule(
        self, 
        name: str, 
        pattern: str, 
        func: Callable[[BlockParser, Match[str], BlockState], Optional[int]],
        before: Optional[str] = None
    ):
        """Register a dynamic block rule."""
        self.dynamic_rules["block"][name] = (pattern, func, before)
        self.block_parser.register(name, pattern, func, before)
    
    def register_inline_rule(
        self, 
        name: str, 
        pattern: str, 
        func: Callable[[InlineParser, Match[str], InlineState], Optional[int]],
        before: Optional[str] = None
    ):
        """Register a dynamic inline rule."""
        self.dynamic_rules["inline"][name] = (pattern, func, before)
        self.inline_parser.register(name, pattern, func, before)
    
    def add_context_trigger(
        self, 
        scope: str, 
        trigger_pattern: str, 
        action: Callable[[Any, Any], None]
    ):
        """Add a context trigger that activates based on a pattern."""
        self.context_triggers[scope].append((re.compile(trigger_pattern), action))
    
    def _process_semantic_mappings(self, md: Markdown, state: BlockState):
        """Process semantic mappings between different modalities."""
        # Example: Link equations with text descriptions
        tokens = state.tokens
        for i, token in enumerate(tokens):
            if token["type"] == "paragraph" and "children" in token:
                for child in token["children"]:
                    if child["type"] == "text" and "energy formula" in child["raw"]:
                        # Find the next block math token
                        for j in range(i+1, len(tokens)):
                            if tokens[j]["type"] == "block_math" and "E=mc²" in tokens[j]["raw"]:
                                # Create a semantic mapping
                                self.semantic_mappings["energy_formula"] = {
                                    "text_pos": (i, child["raw"].index("energy formula")),
                                    "math_pos": j,
                                    "equation": tokens[j]["raw"]
                                }
                                break
    
    def adjust_rule_priority(self, scope: str, rule_name: str, new_priority: int):
        """Adjust the priority of a specific rule."""
        if scope not in ["block", "inline"]:
            raise ValueError(f"Invalid scope: {scope}")
        
        parser = self.block_parser if scope == "block" else self.inline_parser
        if rule_name not in parser.rules:
            raise ValueError(f"Rule not found: {rule_name}")
        
        # Remove and reinsert the rule to adjust priority
        parser.rules.remove(rule_name)
        parser.rules.insert(new_priority, rule_name)
        
        # Clear the compiled regex cache
        parser._Parser__sc = {}
    
    def resolve_conflicts(self, scope: str, context: Dict[str, Any]) -> List[str]:
        """Resolve rule conflicts based on context."""
        # Simple conflict resolution based on context
        parser = self.block_parser if scope == "block" else self.inline_parser
        rules = parser.rules.copy()
        
        # Example: Lower text formatting rules in code blocks
        if context.get("in_code_block"):
            for rule in ["emphasis", "strong", "strikethrough"]:
                if rule in rules:
                    rules.append(rules.pop(rules.index(rule)))
        
        return rules


def init_dynamic_grammar_engine(md: Markdown):
    """Initialize the dynamic grammar engine for a Markdown instance."""
    md.dynamic_grammar_engine = DynamicGrammarEngine(md)
    return md
