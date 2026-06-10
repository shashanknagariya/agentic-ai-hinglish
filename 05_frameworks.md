# 05 — Frameworks: Boilerplate Chhupa Dete Hain

## Frameworks Kyun Exist Karte Hain

Jo humne manually likha — wahi kaam frameworks karte hain, bas automatically.

**Jo humne manually likha:**

```python
# 1. Agent loop khud likhna pada
while True:
    response = client.chat.completions.create(...)
    tool_calls = message.tool_calls
    if tool_calls:
        results = handle_tool_calls(tool_calls)
        messages.append(...)
        messages.extend(...)
    else:
        break

# 2. Tool JSON schema manually likhna pada
add_expense_json = {
    "name": "add_expense",
    "description": "Record a new expense",
    "parameters": {
        "type": "object",
        "properties": {
            "description": {"type": "string"},
            "amount":      {"type": "number"},
            "category":    {"type": "string"}
        },
        "required": ["description", "amount", "category"],
        "additionalProperties": False
    }
}

# 3. handle_tool_calls khud likhna pada
def handle_tool_calls(tool_calls):
    results = []
    for tc in tool_calls:
        tool_name = tc.function.name
        arguments = json.loads(tc.function.arguments)
        tool_fn   = globals().get(tool_name)
        result    = tool_fn(**arguments) if tool_fn else {}
        results.append({...})
    return results

# 4. Agent as tool manually banana pada
def recorder_agent(user_input: str) -> str:
    # poora loop andar likhna pada
    ...
```

---

## OpenAI Agents SDK Mein Yahi Kaam

```python
from agents import Agent, Runner, function_tool

# 1. Loop? SDK karta hai — Runner.run()
# 2. JSON schema? @function_tool decorator karta hai
# 3. handle_tool_calls? SDK karta hai
# 4. Agent as tool? .as_tool() ek line

@function_tool
def add_expense(description: str, amount: float, category: str) -> str:
    """Record a new expense with amount and category."""
    # ↑ docstring se description aata hai JSON schema mein
    expenses.append({"description": description, "amount": amount, "category": category})
    return f"Recorded: {description} ₹{amount}"

# Agent banao
recorder = Agent(
    name="Expense Recorder",
    instructions="Record all expenses mentioned by user.",
    tools=[add_expense, set_budget]  # direct functions, no JSON needed
)

# Agent ko tool banao — ek line!
recorder_tool = recorder.as_tool(
    tool_name="recorder_agent",
    tool_description="Records all expenses from user message"
)

# Orchestrator
orchestrator = Agent(
    name="Orchestrator",
    instructions="Coordinate expense recording and analysis.",
    tools=[recorder_tool, analyst_tool, advisor_tool]
)

# Run — loop SDK chalata hai
result = await Runner.run(orchestrator, user_message)
print(result.final_output)
```

---

## @function_tool Decorator Kaise Kaam Karta Hai

Decorator teen jagah se information uthata hai:

```python
@function_tool
def add_expense(description: str, amount: float, category: str) -> str:
    """Record a new expense with amount and category."""
    ...
```

```
Function naam     → "name": "add_expense"
Docstring         → "description": "Record a new expense with amount and category."
Type hints        → parameters ka schema:
  description: str   → "type": "string"
  amount: float      → "type": "number"
  category: str      → "type": "string"
```

**Automatically yahi JSON ban jaata hai:**

```json
{
    "name": "add_expense",
    "description": "Record a new expense with amount and category.",
    "parameters": {
        "type": "object",
        "properties": {
            "description": {"type": "string"},
            "amount":      {"type": "number"},
            "category":    {"type": "string"}
        },
        "required": ["description", "amount", "category"]
    }
}
```

---

## Frameworks Ka Summary

| Jo Tune Manually Kiya | Framework Karta Hai |
|-----------------------|---------------------|
| `while True` loop | Automatically (Runner.run) |
| Tool JSON schema likhna | `@function_tool` decorator |
| `handle_tool_calls()` | Automatically |
| Agent as tool banana | `.as_tool()` ek line |
| Messages manage karna | Automatically |
| Error handling | Built-in |
| Tracing/debugging | `trace()` context manager |

---

## Kab Kya Use Karo

```
Sikhna hai / Experiment karna hai
→ Raw API use karo (jaise humne kiya)
  Har cheez clear dikhti hai

Production mein banana hai
→ Framework use karo (OpenAI SDK, LangGraph, CrewAI)
  Less code, more features

Concept clear hone ke baad framework use karna easy lagta hai
kyunki tujhe pata hai "andar kya chal raha hai"
```

**Isliye 1_foundations mein raw API se shuru kiya** — framework magic lagti
agar seedha wahan se shuru karte. Ab Runner.run() dekhoge toh samjhoge
ki andar wahi `while True` loop chal rahi hai jo tune khud likhi thi.
