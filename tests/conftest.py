import sys
import os

# Add root directory to python path for pytest module loading
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
