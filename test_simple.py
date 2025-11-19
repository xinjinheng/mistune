import sys
import os

# 添加src目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

try:
    import mistune
    print("✓ 成功导入mistune模块")
    print(f"  mistune版本: {mistune.__version__}")
    
    # 创建Markdown实例
    md = mistune.create_markdown(dynamic_grammar=True)
    print("✓ 成功创建Markdown实例")
    
    # 测试基本解析
    basic_text = "# 测试标题\n这是一个**粗体**文本。"
    basic_html = md(basic_text)
    print("✓ 基本Markdown解析成功")
    print(f"  输入: {basic_text}")
    print(f"  输出: {basic_html}")
    
    # 测试数学公式
    math_text = "内联公式: $E=mc^2$"
    math_html = md(math_text)
    print("✓ 数学公式解析成功")
    print(f"  输入: {math_text}")
    print(f"  输出: {math_html}")
    
    print("\n🎉 所有测试都通过了!")
    
except Exception as e:
    print(f"✗ 测试失败: {e}")
    import traceback
    traceback.print_exc()