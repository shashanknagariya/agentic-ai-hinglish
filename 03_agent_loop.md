# 03 — Agent Loop: Scratch Se Banao

## Agent Loop Kya Hai

Ek simple `while` loop — jab tak tool calls aate rahe, chalta rahe.
Jab LLM bole "bas khatam" (koi tool call nahi), loop exit karo.

```python
def loop(messages):
    while True:
        # LLM ko messages bhejo
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=tools
        )

        message    = response.choices[0].message
        tool_calls = message.tool_calls

        if tool_calls:
            # LLM ne tool call kiya — execute karo, wapas bhejo
            results = handle_tool_calls(tool_calls)
            messages.append(message)
            messages.extend(results)
        else:
            # Koi tool call nahi — LLM done hai
            print(response.choices[0].message.content)
            break
```

Bas itna hi hai ek agent. Koi magic nahi.

---

## Handle Tool Calls

```python
def handle_tool_calls(tool_calls):
    results = []
    for tc in tool_calls:
        tool_name = tc.function.name
        arguments = json.loads(tc.function.arguments)
        tool_fn   = globals().get(tool_name)   # naam se function dhundo
        result    = tool_fn(**arguments)        # actually call karo
        results.append({
            "role":        "tool",
            "content":     json.dumps(result),
            "tool_call_id": tc.id
        })
    return results
```

---

## Real Example — Todo Agent

```python
from openai import OpenAI
from dotenv import load_dotenv
import json, os

load_dotenv()

client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL"),
    api_key="dummy",
    default_headers={"X-API-KEY": os.getenv("LLM_API_KEY")}
)
MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-5")

# Data store
todos     = []
completed = []

# Tools
def create_todos(descriptions: list[str]) -> str:
    todos.extend(descriptions)
    completed.extend([False] * len(descriptions))
    return f"Created {len(descriptions)} todos. Total: {len(todos)}"

def mark_complete(index: int, completion_notes: str) -> str:
    if 1 <= index <= len(todos):
        completed[index - 1] = True
        return f"Todo #{index} marked complete. Notes: {completion_notes}"
    return "Invalid index"

# Tool schemas
tools = [
    {"type": "function", "function": {
        "name": "create_todos",
        "description": "Create a list of todo steps to solve a problem",
        "parameters": {"type": "object", "properties": {
            "descriptions": {"type": "array", "items": {"type": "string"}}
        }, "required": ["descriptions"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "mark_complete",
        "description": "Mark a todo as complete after executing that step",
        "parameters": {"type": "object", "properties": {
            "index":            {"type": "integer"},
            "completion_notes": {"type": "string"}
        }, "required": ["index", "completion_notes"], "additionalProperties": False}
    }}
]

# Loop
def handle_tool_calls(tool_calls):
    results = []
    for tc in tool_calls:
        fn     = globals().get(tc.function.name)
        args   = json.loads(tc.function.arguments)
        result = fn(**args) if fn else "Tool not found"
        results.append({"role": "tool", "content": json.dumps(result), "tool_call_id": tc.id})
    return results

def loop(messages):
    while True:
        response   = client.chat.completions.create(model=MODEL, messages=messages, tools=tools)
        message    = response.choices[0].message
        tool_calls = message.tool_calls
        if tool_calls:
            results = handle_tool_calls(tool_calls)
            messages.append(message)
            messages.extend(results)
        else:
            print(message.content)
            break

# Run karo
messages = [
    {"role": "system", "content": "Solve problems by creating todos then marking each complete."},
    {"role": "user",   "content": "A train leaves Boston at 2pm at 60mph. Another leaves NYC at 3pm at 80mph. When do they meet?"}
]
loop(messages)
```

---

## Ek Bada Bug — finish_reason

> **Ye sabse common bug hai jo companies ke hosted APIs mein milta hai.**

### Problem

Original code mein yeh tha:

```python
finish_reason = response.choices[0].finish_reason

if finish_reason == "tool_calls":   # ← YAHAN BUG THA
    # tool execute karo
else:
    done = True
```

**Kya hua:** Company ka API portal `finish_reason = "stop"` return kar raha tha,
even jab tool calls present thi. Isliye loop pehli response ke baad hi exit ho gaya
aur tools kabhi execute nahi hue.

**Debug output:**
```
DEBUG finish_reason: stop          ← "stop" aa raha tha
DEBUG tool_calls: [ChatCompletionMessageToolCall(...)]  ← tool call thi!
```

### Fix

`finish_reason` check karne ki jagah, **directly `tool_calls` check karo:**

```python
# GALAT — finish_reason pe depend mat karo
if finish_reason == "tool_calls":
    ...

# SAHI — tool_calls ko directly check karo
if tool_calls:   # None hai toh falsy, list hai toh truthy
    ...
```

**Kyun yeh sahi hai:**
- `tool_calls` ya toh `None` hoga ya list hoga
- Agar list hai (chahe empty na ho) — tool execute karo
- Agar `None` hai — done

**Lesson:** `finish_reason` provider pe depend karta hai.
`tool_calls` ka presence universally reliable hai.
