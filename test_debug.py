import sys
import os
import traceback

# 确保src目录在Python路径中
current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.join(current_dir, 'src')
sys.path.insert(0, src_dir)

print(f"Python版本: {sys.version}")
print(f"当前目录: {current_dir}")
print(f"src目录: {src_dir}")

# 测试导入
print("\n1. 测试导入mistune...")
try:
    import mistune
    print(f"   导入成功")
    print(f"   mistune版本: {mistune.__version__}")
    print(f"   mistune路径: {mistune.__file__}")
except Exception as e:
    print(f"   导入失败: {e}")
    traceback.print_exc()
    sys.exit(1)

# 测试创建Markdown实例
print("\n2. 测试创建Markdown实例...")
try:
    md = mistune.create_markdown(dynamic_grammar=True)
    print(f"   创建成功")
    print(f"   实例类型: {type(md)}")
except Exception as e:
    print(f"   创建失败: {e}")
    traceback.print_exc()
    sys.exit(1)

# 测试基本解析
print("\n3. 测试基本解析...")
try:
    result = md('Hello **world**!')
    print(f"   解析成功")
    print(f"   输入: Hello **world**!")
    print(f"   输出: {result}")
except Exception as e:
    print(f"   解析失败: {e}")
    traceback.print_exc()
    sys.exit(1)

print("\n所有测试成功完成!")