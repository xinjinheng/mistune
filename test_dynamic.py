import sys
import os

# 添加src目录到Python路径
current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.join(current_dir, 'src')
sys.path.insert(0, src_dir)

import mistune

print("Testing Mistune dynamic grammar engine...")
print("Mistune version:", mistune.__version__)
print("Mistune path:", mistune.__file__)

# 测试基本功能
test_text = "Hello **world**!"
md = mistune.create_markdown(dynamic_grammar=True)
result = md(test_text)
print("\n1. Basic Markdown parsing:")
print("Input:", test_text)
print("Output:", result)

# 测试数学公式解析
math_text = """
---
type: math
---

This is a math document with inline formula $E=mc²$ and block formula:

$$
f(x) = \int_{-∞}^∞ e^{-x²} dx
$$
"""

md_math = mistune.create_markdown(dynamic_grammar=True)
result_math = md_math(math_text)
print("\n2. Math formula parsing:")
print("Output:", result_math)

# 测试流程图解析
flowchart_text = """
```flowchart
graph TD;
    A-->B;
    A-->C;
    B-->D;
    C-->D;
```
"""

md_flowchart = mistune.create_markdown(dynamic_grammar=True)
result_flowchart = md_flowchart(flowchart_text)
print("\n3. Flowchart parsing:")
print("Output:", result_flowchart)

print("\nAll tests completed!")