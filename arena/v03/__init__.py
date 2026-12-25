"""The assistant as it was in build v0.3, before the fix.

agent.py and tools.py are copied unchanged from the first commit. crm.py and
model.py here only point at the real ones in the assistant package, so the old
and the fixed assistant share the same customer data and the same stand-in model.
"""

from .agent import Request, handle

__all__ = ["Request", "handle"]
