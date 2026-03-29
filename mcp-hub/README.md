# mcp-hub

Semantic router + MCP hub with Docker-exec MCP servers and a minimal UI on port 8869.

- `/v1/chat/completions` — OpenAI-compatible endpoint
- `/` — UI dashboard + chat
- MCP servers invoked via `docker exec -i <container> python3 server.py`
