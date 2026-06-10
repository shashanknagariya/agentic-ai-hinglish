"""
Simple Agent — Scratch Se

Ye sabse basic agent hai:
- 2 tools: add_expense, get_summary
- ek loop: jab tak tool calls aate rahe
- verbose logging: har step pe kya ho raha hai

Run karo:
  python code/01_simple_agent.py
"""

from dotenv import load_dotenv
from openai import OpenAI
import json, os

load_dotenv()

client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL"),
    api_key="dummy",
    default_headers={"X-API-KEY": os.getenv("LLM_API_KEY")}
)
MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-5")

# ── Data store ────────────────────────────────────────────────
expenses = []

# ── Tools ─────────────────────────────────────────────────────
def add_expense(description: str, amount: float, category: str) -> str:
    expenses.append({"description": description, "amount": amount, "category": category})
    return f"Recorded: {description} — ₹{amount} [{category}]"

def get_summary() -> str:
    if not expenses:
        return "No expenses yet."
    totals = {}
    for e in expenses:
        totals[e["category"]] = totals.get(e["category"], 0) + e["amount"]
    lines = ["Summary:"]
    for cat, total in totals.items():
        lines.append(f"  {cat}: ₹{total}")
    lines.append(f"  TOTAL: ₹{sum(totals.values())}")
    return "\n".join(lines)

# ── Tool Schemas ───────────────────────────────────────────────
tools = [
    {"type": "function", "function": {
        "name": "add_expense",
        "description": "Record a new expense. Call once per expense.",
        "parameters": {"type": "object", "properties": {
            "description": {"type": "string"},
            "amount":      {"type": "number"},
            "category":    {"type": "string", "description": "Food, Transport, Entertainment, etc."}
        }, "required": ["description", "amount", "category"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "get_summary",
        "description": "Get category-wise expense summary",
        "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}
    }}
]

# ── Agent Loop ─────────────────────────────────────────────────
def handle_tool_calls(tool_calls):
    results = []
    for tc in tool_calls:
        fn     = globals().get(tc.function.name)
        args   = json.loads(tc.function.arguments)
        result = fn(**args) if fn else "Tool not found"
        print(f"  ← {result}")
        results.append({"role": "tool", "content": json.dumps(result), "tool_call_id": tc.id})
    return results

def run(user_input: str):
    messages   = [
        {"role": "system", "content": "Record each expense with add_expense, then call get_summary. Don't ask questions."},
        {"role": "user",   "content": user_input}
    ]
    iteration  = 0

    while True:
        iteration += 1
        print(f"\n[Iteration {iteration}]")

        response   = client.chat.completions.create(model=MODEL, messages=messages, tools=tools)
        message    = response.choices[0].message
        tool_calls = message.tool_calls

        if tool_calls:
            for tc in tool_calls:
                print(f"  → {tc.function.name}({tc.function.arguments})")
            results = handle_tool_calls(tool_calls)
            messages.append(message)
            messages.extend(results)
        else:
            print(f"\nFINAL:\n{message.content}")
            break

if __name__ == "__main__":
    expenses.clear()
    run("Today: groceries 500, auto 150, lunch 800, movie 300. Give me summary.")
