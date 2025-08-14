# My own custom Coding Agent

## Debugging with uv + debugpy

To debug `agent.py` with breakpoints:

1. Run the task:
   **Terminal → Run Task → Run agent with uv**

2. Attach the debugger:
   **Run and Debug → Attach to Agent (uv)**

Breakpoints will now trigger as expected.

Make sure `agent.py` includes:

```python
import debugpy
debugpy.listen(("localhost", 5678))
debugpy.wait_for_client()
