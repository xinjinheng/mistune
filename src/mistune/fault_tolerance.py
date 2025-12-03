import re
import sys
import traceback
from typing import List, Dict, Any, Optional, Tuple

from .errors import MistuneParseError
from .core import BlockState


class FaultTolerance:
    """容错机制类，实现语法错误容错、状态恢复和资源引用检测"""

    def __init__(self,
                 enable_syntax_tolerance: bool = True,
                 enable_state_recovery: bool = True,
                 enable_resource_check: bool = True,
                 max_recovery_attempts: int = 3,
                 ):        
        self.enable_syntax_tolerance = enable_syntax_tolerance
        self.enable_state_recovery = enable_state_recovery
        self.enable_resource_check = enable_resource_check
        self.max_recovery_attempts = max_recovery_attempts
        
        # 恢复尝试计数
        self.recovery_attempts = 0

    def handle_syntax_error(self, error: Exception, s: str, state: BlockState) -> Tuple[str, BlockState]:
        """处理语法错误，提供容错性"""
        if not self.enable_syntax_tolerance:
            raise error

        # 记录错误类型和位置
        error_type = type(error).__name__
        error_msg = str(error)
        
        # 尝试简单的语法修复
        fixed_s = self.attempt_syntax_fix(s, error_msg)
        
        # 如果修复成功，重新初始化状态并返回
        if fixed_s != s:
            new_state = BlockState()
            new_state.process(fixed_s)
            return fixed_s, new_state

        # 否则，提供一个安全的默认值
        safe_s = self.provide_safe_default(s, error_msg)
        new_state = BlockState()
        new_state.process(safe_s)
        
        return safe_s, new_state

    def attempt_syntax_fix(self, s: str, error_msg: str) -> str:
        """尝试对常见语法错误进行修复"""
        fixed_s = s

        # 1. 处理未关闭的代码块
        if 'code block' in error_msg.lower() or 'fenced block' in error_msg.lower():
            # 检查是否有未关闭的代码块
            code_block_pattern = r'```[\s\S]*?$'
            if re.search(code_block_pattern, s):
                # 添加一个结束的代码块标记
                fixed_s += '\n```\n'

        # 2. 处理未关闭的引用块
        elif 'blockquote' in error_msg.lower():        
            # 检查是否有未关闭的引用块
            quote_pattern = r'>[\s\S]*?$'
            if re.search(quote_pattern, s):
                # 添加一个空行来结束引用块
                fixed_s += '\n\n'

        # 3. 处理未关闭的列表
        elif 'list' in error_msg.lower():        
            # 检查是否有未关闭的列表
            list_pattern = r'[\*\-\+\d\.]\s+[\s\S]*?$'
            if re.search(list_pattern, s):
                # 添加一个空行来结束列表
                fixed_s += '\n\n'

        # 4. 处理未转义的特殊字符
        elif 'special character' in error_msg.lower() or 'escape' in error_msg.lower():        
            # 转义常见的特殊字符
            escape_chars = ['*', '\', '`', '_', '#', '+', '-', '.', '!', '(', ')', '[', ']', '{', '}', '|', ':', ';', '<', '>', ',', '"', '\'']
            for char in escape_chars:
                fixed_s = fixed_s.replace(char, f'\\{char}')

        return fixed_s

    def provide_safe_default(self, s: str, error_msg: str) -> str:
        """提供安全的默认值，防止程序崩溃"""
        # 1. 尝试提取有效的文本内容
        safe_content = self.extract_safe_content(s)
        
        if safe_content:
            return safe_content

        # 2. 如果无法提取有效的内容，返回一个空的字符串
        return '\n'

    def extract_safe_content(self, s: str) -> str:
        """从有错误的文本中提取有效的内容"""
        # 尝试提取所有普通文本内容（不包含特殊标记）
        safe_pattern = r'(?<!\\)[^`*_#\-+\.\!()\[\]{}\|\:;\<,"\']+'
        safe_matches = re.findall(safe_pattern, s)
        
        if safe_matches:
            return ' '.join(safe_matches)

        # 如果没有找到有效的普通文本，尝试提取所有内容（去除特殊标记）
        strip_pattern = r'[`*_#\-+\.\!()\[\]{}\|\:;\<,"\']'
        stripped_content = re.sub(strip_pattern, '', s)
        
        return stripped_content.strip()

    def recover_state(self, state: BlockState) -> BlockState:
        """尝试恢复 BlockState，确保其处于有效状态"""
        if not self.enable_state_recovery:
            return state

        # 检查并修复 tokens 列表
        if not hasattr(state, 'tokens') or not isinstance(state.tokens, list):
            state.tokens = []

        # 检查并修复 src 字符串
        if not hasattr(state, 'src') or not isinstance(state.src, str):
            state.src = '\n'

        # 检查并修复 pos 位置
        if not hasattr(state, 'pos') or not isinstance(state.pos, int):
            state.pos = 0

        # 确保 pos 不会超过 src 的长度
        if state.pos > len(state.src):
            state.pos = len(state.src)

        # 检查并修复 line 计数器
        if not hasattr(state, 'line') or not isinstance(state.line, int):
            state.line = 0

        # 检查并修复 column 计数器
        if not hasattr(state, 'column') or not isinstance(state.column, int):
            state.column = 0

        return state

    def check_resource_references(self, s: str) -> List[Dict[str, Any]]:
        """检测文本中的资源引用，如链接、图片等"""
        if not self.enable_resource_check:
            return []

        resource_references = []

        # 1. 检测链接（http://, https://, ftp:// 等）
        link_pattern = r'(https?://[^\s\)]+|ftp://[^\s\)]+|mailto:[^\s\)]+)'
        link_matches = re.finditer(link_pattern, s)
        for match in link_matches:
            resource_references.append({
                'type': 'link',
                'value': match.group(),
                'start': match.start(),
                'end': match.end(),
            })

        # 2. 检测图片（![alt text](url) 格式）
        image_pattern = r'!\[([^\]]*)\]\(([^\)]+)\)'
        image_matches = re.finditer(image_pattern, s)
        for match in image_matches:
            resource_references.append({
                'type': 'image',
                'alt_text': match.group(1),
                'url': match.group(2),
                'start': match.start(),
                'end': match.end(),
            })

        # 3. 检测参考链接（[text][ref] 格式）
        reference_link_pattern = r'\[([^\]]*)\]\[([^\]]*)\]'
        reference_link_matches = re.finditer(reference_link_pattern, s)
        for match in reference_link_matches:
            resource_references.append({
                'type': 'reference_link',
                'text': match.group(1),
                'reference': match.group(2),
                'start': match.start(),
                'end': match.end(),
            })

        # 4. 检测参考图片（![alt text][ref] 格式）
        reference_image_pattern = r'!\[([^\]]*)\]\[([^\]]*)\]'
        reference_image_matches = re.finditer(reference_image_pattern, s)
        for match in reference_image_matches:
            resource_references.append({
                'type': 'reference_image',
                'alt_text': match.group(1),
                'reference': match.group(2),
                'start': match.start(),
                'end': match.end(),
            })

        return resource_references

    def validate_resource_references(self, references: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """验证资源引用的有效性"""
        if not self.enable_resource_check:
            return references

        validated_references = []

        for ref in references:
            validated_ref = ref.copy()
            validated_ref['is_valid'] = True
            validated_ref['error_message'] = ''

            if ref['type'] in ['link', 'image']:
                url = ref['url']
                
                # 检查 URL 格式是否基本有效
                if not url.startswith(('http://', 'https://', 'ftp://', 'mailto:', 'file://')):
                    validated_ref['is_valid'] = False
                    validated_ref['error_message'] = 'Invalid URL format'

            elif ref['type'] in ['reference_link', 'reference_image']:
                # 对于参考链接，我们无法在解析阶段验证其是否存在
                # 因为参考定义可能在文档的其他地方
                pass

            validated_references.append(validated_ref)

        return validated_references

    def log_recovery_attempt(self, error: Exception, recovery_action: str) -> None:
        """记录恢复尝试的日志"""
        self.recovery_attempts += 1

        # 这里可以根据需要添加更详细的日志记录
        # 例如，使用 logging 模块将恢复尝试记录到文件中
        print(f"Recovery attempt #{self.recovery_attempts}: {recovery_action}")
        print(f"Original error: {type(error).__name__}: {error}")

    def is_recovery_possible(self) -> bool:
        """检查是否还有可能进行恢复尝试"""
        return self.recovery_attempts < self.max_recovery_attempts

    def reset_recovery_counter(self) -> None:
        """重置恢复尝试计数器"""
        self.recovery_attempts = 0


# 全局容错实例
global_fault_tolerance = FaultTolerance()


def handle_parsing_error(error: Exception, s: str, state: BlockState) -> Tuple[str, BlockState]:
    """处理解析错误的便捷函数"""
    return global_fault_tolerance.handle_syntax_error(error, s, state)


def recover_parsing_state(state: BlockState) -> BlockState:
    """恢复解析状态的便捷函数"""
    return global_fault_tolerance.recover_state(state)


def check_and_validate_resources(s: str) -> List[Dict[str, Any]]:
    """检查并验证文本中的资源引用的便捷函数"""
    references = global_fault_tolerance.check_resource_references(s)
    return global_fault_tolerance.validate_resource_references(references)


def get_fault_tolerance() -> FaultTolerance:
    """获取全局容错实例"""
    return global_fault_tolerance


def set_fault_tolerance_config(**kwargs) -> None:
    """设置全局容错实例的配置"""
    ft = get_fault_tolerance()
    for key, value in kwargs.items():
        if hasattr(ft, key):
            setattr(ft, key, value)
        else:
            raise AttributeError(f"FaultTolerance has no attribute '{key}'")


# 导出所有函数和类
__all__ = [
    'FaultTolerance',
    'global_fault_tolerance',
    'handle_parsing_error',
    'recover_parsing_state',
    'check_and_validate_resources',
    'get_fault_tolerance',
    'set_fault_tolerance_config',
]
