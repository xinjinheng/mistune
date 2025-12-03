#!/usr/bin/env python3
"""
异常处理和监控功能示例
"""

import time
from mistune import (
    Markdown, HTMLRenderer, create_markdown,
    MistuneError, MistuneParseError, MistuneTimeoutError,
    Monitor, get_monitor
)


# 示例1: 基本异常处理
def basic_error_handling_example():
    print("\n=== 示例1: 基本异常处理 ===")
    
    # 创建Markdown实例
    md = Markdown(renderer=HTMLRenderer())
    
    # 测试无效的Markdown
    invalid_markdown = "# 标题

这是一个有问题的Markdown [链接(缺少闭合括号)"
    
    try:
        result = md(invalid_markdown)
        print("解析结果:", result)
    except MistuneParseError as e:
        print("捕获到解析错误:", e)
        print("错误上下文:", e.context)
    except MistuneError as e:
        print("捕获到Mistune错误:", e)
    except Exception as e:
        print("捕获到其他错误:", e)


# 示例2: 超时控制
def timeout_control_example():
    print("\n=== 示例2: 超时控制 ===")
    
    # 创建一个会导致超时的Markdown（深度嵌套）
    def create_deeply_nested_markdown(depth):
        markdown = "# 标题\n\n"
        for _ in range(depth):
            markdown += "[嵌套链接("
        markdown += "内容"
        for _ in range(depth):
            markdown += ")]"
        return markdown
    
    # 创建Markdown实例，设置较短的超时时间
    md = Markdown(
        renderer=HTMLRenderer(),
        parse_timeout=1.0,  # 1秒超时
        max_recursion_depth=100
    )
    
    # 测试深度嵌套的Markdown
    nested_markdown = create_deeply_nested_markdown(1000)
    
    try:
        start_time = time.time()
        result = md(nested_markdown)
        print(f"解析成功，耗时: {time.time() - start_time:.2f}秒")
    except MistuneTimeoutError as e:
        print(f"捕获到超时错误: {e}")
        print(f"超时时间: {e.context['timeout_seconds']}秒")
    except Exception as e:
        print(f"捕获到其他错误: {e}")


# 示例3: 运行时监控
def monitoring_example():
    print("\n=== 示例3: 运行时监控 ===")
    
    # 创建自定义监控器
    monitor = Monitor(enabled=True, detail_level="detailed")
    
    # 创建Markdown实例，使用自定义监控器
    md = Markdown(
        renderer=HTMLRenderer(),
        monitor=monitor
    )
    
    # 解析一些Markdown内容
    markdown_content = """# 标题1

这是一个段落，包含**粗体**和*斜体*文本。

- 列表项1
- 列表项2
  - 嵌套列表项

[链接文本](https://example.com)

```python
print("Hello, World!")
```
"""
    
    # 解析并获取结果
    result = md(markdown_content)
    
    # 获取监控指标
    metrics = monitor.get_metrics()
    
    print("解析结果长度:", len(result))
    print("\n监控指标:")
    print(f"  总耗时: {metrics['timing']['total_time']:.4f}秒")
    print(f"  块解析耗时: {metrics['timing']['block_parse_time']:.4f}秒")
    print(f"  内联解析耗时: {metrics['timing']['inline_parse_time']:.4f}秒")
    print(f"  渲染耗时: {metrics['timing']['render_time']:.4f}秒")
    print(f"  总字符数: {metrics['content']['total_characters']}")
    print(f"  块元素数量: {metrics['content']['block_count']}")
    print(f"  内联元素数量: {metrics['content']['inline_count']}")
    print(f"  总token数量: {metrics['content']['token_count']}")
    print(f"  错误数量: {metrics['summary']['error_count']}")
    
    # 输出JSON格式的监控指标
    # print("\nJSON格式监控指标:")
    # print(monitor.to_json())


# 示例4: 自定义错误处理
def custom_error_handler_example():
    print("\n=== 示例4: 自定义错误处理 ===")
    
    # 自定义错误处理函数
    def custom_error_handler(error):
        print(f"自定义错误处理: {type(error).__name__}: {error}")
        # 可以在这里添加日志记录、告警等逻辑
    
    # 创建Markdown实例，使用自定义错误处理函数
    md = Markdown(
        renderer=HTMLRenderer(),
        error_handler=custom_error_handler
    )
    
    # 测试有错误的Markdown
    invalid_markdown = "# 标题\n\n[无效链接(缺少闭合括号)"
    
    try:
        result = md(invalid_markdown)
        print("解析结果:", result[:100] + "...")  # 只打印前100个字符
    except Exception as e:
        print(f"最终捕获到错误: {e}")


# 示例5: 使用create_markdown函数
def create_markdown_example():
    print("\n=== 示例5: 使用create_markdown函数 ===")
    
    # 创建监控器
    monitor = Monitor(enabled=True, detail_level="simple")
    
    # 使用create_markdown函数创建Markdown实例
    md = create_markdown(
        renderer="html",
        plugins=["table", "footnotes"],
        parse_timeout=3.0,
        monitor=monitor,
        max_recursion_depth=200
    )
    
    # 解析包含表格和脚注的Markdown
    markdown_content = """# 标题

| 列1 | 列2 | 列3 |
|-----|-----|-----|
| A   | B   | C   |
| D   | E   | F   |

这是一个包含脚注的句子[^1]。

[^1]: 这是脚注的内容。
"""
    
    result = md(markdown_content)
    print("解析结果包含表格和脚注:", "<table" in result and "<sup" in result)
    
    # 获取监控指标
    metrics = monitor.get_metrics()
    print(f"解析耗时: {metrics['timing']['total_time']:.4f}秒")


if __name__ == "__main__":
    basic_error_handling_example()
    timeout_control_example()
    monitoring_example()
    custom_error_handler_example()
    create_markdown_example()
    print("\n=== 所有示例运行完成 ===")
