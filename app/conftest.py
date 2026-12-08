# Empty on purpose: its presence makes pytest add this directory (the app's import root — see
# lambda_handler.py's docstring) to sys.path during test collection, so `from main import app` and
# other root-relative imports in tests/ resolve the same way they do under uvicorn and Lambda.
