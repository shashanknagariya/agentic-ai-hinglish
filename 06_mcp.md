# 06 — MCP: Model Context Protocol

## Problem Kya Tha

Har agent apne tools khud likhta tha. 100 agents = 100 baar same GitHub tool likhna.

```
Bina MCP:
──────────
Agent A  →  apna GitHub tool likha
Agent B  →  apna GitHub tool likha  (duplicate!)
Agent C  →  apna GitHub tool likha  (phir duplicate!)
```

---

## MCP Kya Hai

> **MCP = ek standard tarika hai tools ko share karne ka.**
> Ek baar tool banao — koi bhi agent use kare.

**USB analogy:**
```
Pehle: har device ka apna connector (printer alag, mouse alag, keyboard alag)
USB:   ek standard — koi bhi device, koi bhi computer

MCP wahi USB hai AI agents ke liye.

MCP Server = USB Device  (GitHub, filesystem, database)
MCP Client = USB Port    (Claude, tera agent, koi bhi LLM app)
```

---

## MCP vs "API Docs Approach"

**Tera original idea (valid tha!):**
```
1. Endpoint banao jo docs return kare
2. LLM docs padhe
3. LLM bole "is URL pe call karo"
4. Python call kare
5. Response LLM ko
```

**Problems:**
1. LLM docs galat padh sakta hai (prose ambiguous hoti hai)
2. Auth token LLM context mein jaata hai — security risk
3. Har baar docs padhna — slow aur expensive
4. Har service ka format alag — no standardization

**MCP ne kya kiya:**
> Tera hi idea liya, bas **structured JSON format** mein de diya.
> Prose docs ki jagah exact function signatures.

| Tera Approach | MCP |
|---|---|
| LLM prose docs padhta hai | LLM structured JSON schema padhta hai |
| URL + format guess karta hai | Exact function signature milti hai |
| Auth context mein jaata hai | Auth tera code handle karta hai |
| Har service ke liye alag logic | Ek standard — sab same |

---

## MCP Actually Kaise Kaam Karta Hai — HTTP Level

MCP = **JSON-RPC** protocol. Mapping:

**Normal REST API:**
```
URL:     https://api.github.com/repos/user/repo
Method:  GET
Headers: Authorization: Bearer token123
Body:    (empty)

Response: {"name": "my-repo", "stars": 42}
```

**MCP equivalent:**
```
URL:     https://github-mcp-server.com   ← EK HI URL sab ke liye
Method:  POST                            ← HAMESHA POST
Headers: Authorization: Bearer token123  ← same auth
Body: {
  "jsonrpc": "2.0",
  "method":  "tools/call",              ← endpoint yahan body mein
  "params": {
    "name":      "get_repository",      ← tool ka naam
    "arguments": {                      ← tera request body
      "owner": "shashank",
      "repo":  "agents"
    }
  }
}

Response: {
  "jsonrpc": "2.0",
  "result": {
    "content": [{"type": "text", "text": "{'name': 'agents', 'stars': 42}"}]
  }
}
```

---

## Discovery — Ye REST Mein Nahi Hota

MCP mein ek extra step hai — **agent khud poochta hai "kya available hai?"**

```python
# Agent → MCP Server
{"jsonrpc": "2.0", "method": "tools/list"}

# MCP Server → Agent
{
  "result": {
    "tools": [
      {
        "name":        "get_repository",
        "description": "Get repo details",
        "inputSchema": { ... }   # exactly wahi JSON schema jo tune likha tha!
      },
      {
        "name": "create_pr",
        ...
      }
    ]
  }
}
```

Visiting card jaisa — "mere paas ye tools hain, in formats mein baat karo."
REST mein ye Swagger docs manually dekhni padti hain.

---

## MCP Server Ke 2 Types

### Type 1 — stdio (Local, same machine)

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "python",
      "args": ["filesystem_mcp_server.py"]
    }
  }
}
```

```
Claude Desktop → python filesystem_mcp_server.py start kiya
                 (alag process)
              ↕ stdin/stdout pipe se baat
                (koi HTTP nahi, koi port nahi)
```

**stdio kya hota hai:**
```bash
# Ye pipe hai:
ls | grep agents
#  ls ka stdout → grep ka stdin

# MCP mein:
Agent stdout → MCP Server stdin   (request)
MCP Server stdout → Agent stdin   (response)
```

Bilkul do log ek hi room mein baat kar rahe hain — koi phone nahi chahiye.

### Type 2 — HTTP + SSE (Remote server)

```json
{
  "mcpServers": {
    "github": {
      "url": "https://github-mcp.company.com/mcp",
      "headers": {"Authorization": "Bearer token123"}
    }
  }
}
```

Normal HTTP call — koi alien protocol nahi.
SSE (Server-Sent Events) isliye ki connection khula rahe jab tool time le.

---

## MCP Server Andar Kya Hota Hai

```python
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types

server = Server("filesystem")

# Step 1: Tools define karo
@server.list_tools()
async def list_tools():
    return [
        types.Tool(
            name="read_file",
            description="Read contents of a file",
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {"type": "string"}
                },
                "required": ["path"]
            }
        )
    ]

# Step 2: Tool call aane pe actual kaam karo
@server.call_tool()
async def call_tool(name: str, arguments: dict):
    if name == "read_file":
        with open(arguments["path"], "r") as f:
            content = f.read()
        return [types.TextContent(type="text", text=content)]

# Step 3: Stdio pe sun
async def main():
    async with stdio_server() as (read, write):
        await server.run(read, write)

import asyncio
asyncio.run(main())
```

**Bilkul wahi pattern jo tune expense_tracker mein kiya:**
```
Tune kiya:                    MCP Server:
──────────                    ───────────
tool functions define kiye    @server.list_tools() define kiye
handle_tool_calls()           @server.call_tool() handle kiya
while True loop               stdio_server() ne handle kiya
```

---

## Security — Yahi Asli Value Hai

```
Terminal approach:        MCP approach:
──────────────────        ────────────────
rm -rf /   ✓ (danger!)    rm -rf /   ✗ (tool hi nahi hai)
cat file   ✓              read_file  ✓
curl ...   ✓ (danger!)    write_file ✓
```

> MCP mein tu exactly control karta hai — LLM kya kar sakta hai, kya nahi.
> LLM ko raw terminal access dena = loaded gun haath mein dena.
