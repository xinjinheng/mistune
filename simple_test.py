import sys
import os

# Add the src directory to the Python path
sys.path.insert(0, os.path.abspath('src'))

print('Python path:', sys.path)

import mistune

print('mistune imported successfully')
print('mistune version:', mistune.__version__)