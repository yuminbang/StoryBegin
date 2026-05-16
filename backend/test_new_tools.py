
import sys
import os

# Add the current directory to sys.path so we can import app
sys.path.append(os.getcwd())

try:
    from app.services.agent.tools import ALL_TOOLS, STYLE_TOOLS, INSPIRATION_TOOLS
    print("Successfully imported ALL_TOOLS")
    print(f"Number of tools: {len(ALL_TOOLS)}")
    print(f"Number of style tools: {len(STYLE_TOOLS)}")
    print(f"Number of inspiration tools: {len(INSPIRATION_TOOLS)}")
except Exception as e:
    print(f"Failed to import tools: {e}")
    sys.exit(1)
