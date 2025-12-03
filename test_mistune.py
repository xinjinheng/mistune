import sys
import os

# Add the src directory to the Python path
sys.path.insert(0, os.path.abspath('src'))

import mistune

# Test basic markdown parsing
md = mistune.create_markdown()
result = md('# Hello, World!')
print(result)

# Test monitoring data
monitoring_data = md.get_monitoring_data()
if monitoring_data:
    print('Monitoring data:', monitoring_data.to_dict())