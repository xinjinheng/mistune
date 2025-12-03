import sys
import traceback

sys.path.insert(0, 'src')

try:
    import mistune
    print('mistune imported successfully')
except Exception as e:
    print(f'Error importing mistune: {e}')
    traceback.print_exc()
