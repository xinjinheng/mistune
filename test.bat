@echo off
cd /d "d:\share\part-time\aicode\mistune"
python -c "import sys; sys.path.insert(0, 'src'); import mistune; print('Mistune version:', mistune.__version__); md = mistune.create_markdown(dynamic_grammar=True); print('Markdown instance created'); print('Basic test:', md('# Test'))"
pause