import inspect
from mcp.server.sse import SseServerTransport

print(inspect.signature(SseServerTransport.__init__))
print(inspect.signature(SseServerTransport.handle_post_message))
