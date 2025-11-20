import sys
import os
sys.path.insert(0, os.path.abspath('src'))
import mistune

md = mistune.Markdown()
result = md('Hello **world**')
print(f'Result: {result}')
print('Test completed successfully!')