"""
Expense Agent — A2A se Tax Agent ko call karta hai

Pehle Tax Agent start karo:
  python code/03_a2a_tax_server.py

Phir ye run karo:
  python code/04_a2a_expense_agent.py
"""

from dotenv import load_dotenv
from openai import OpenAI
import requests, json, uuid, os

load_dotenv()

client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL"),
    api_key="dummy",
    default_headers={"X-API-KEY": os.getenv("LLM_API_KEY")}
)
MODEL         = os.getenv("LLM_MODEL", "claude-sonnet-4-5")
TAX_AGENT_URL = "http://localhost:8001"

# ── Step 1: Tax Agent discover karo ──────────────────────────
def discover_tax_agent():
    card = requests.get(f"{TAX_AGENT_URL}/.well-known/agent.json").json()
    print(f"Connected: {card['name']} at {card['url']}")
    return card

# ── Step 2: A2A call helper ───────────────────────────────────
def call_tax_agent(expense_text: str) -> str:
    print(f"\n[A2A] Expense Agent → Tax Agent")
    task = {
        "id":      str(uuid.uuid4()),
        "message": {"role": "user", "parts": [{"text": expense_text}]}
    }
    response = requests.post(f"{TAX_AGENT_URL}/tasks/send", json=task)
    result   = response.json()["artifacts"][0]["parts"][0]["text"]
    print(f"[A2A] Tax Agent → Expense Agent (result received)")
    return result

# ── Tools ─────────────────────────────────────────────────────
expenses = []

def add_expense(description: str, amount: float, category: str) -> str:
    expenses.append({"description": description, "amount": amount, "category": category})
    return f"Recorded: {description} ₹{amount} [{category}]"

def get_tax_calculation() -> str:
    """A2A call — Tax Agent se tax calculate karwao."""
    if not expenses:
        return "No expenses recorded."
    text = "Calculate tax for:\n"
    for e in expenses:
        text += f"- {e['description']}: ₹{e['amount']} ({e['category']})\n"
    return call_tax_agent(text)  # ← yahan A2A call hoti hai

tools = [
    {"type": "function", "function": {
        "name": "add_expense",
        "description": "Record a single expense. Call once per expense.",
        "parameters": {"type": "object", "properties": {
            "description": {"type": "string"},
            "amount":      {"type": "number"},
            "category":    {"type": "string"}
        }, "required": ["description","amount","category"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "get_tax_calculation",
        "description": "Send all recorded expenses to Tax Agent via A2A and get tax breakdown",
        "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}
    }}
]

# ── Agent Loop ─────────────────────────────────────────────────
def handle_tool_calls(tool_calls):
    results = []
    for tc in tool_calls:
        fn     = globals().get(tc.function.name)
        args   = json.loads(tc.function.arguments)
        result = fn(**args) if fn else "Not found"
        results.append({"role": "tool", "content": json.dumps(result), "tool_call_id": tc.id})
    return results

def run(user_input: str):
    messages  = [
        {"role": "system", "content": "Record expenses with add_expense, then call get_tax_calculation for tax breakdown."},
        {"role": "user",   "content": user_input}
    ]
    iteration = 0
    while True:
        iteration += 1
        print(f"\n[Expense Agent] Iteration {iteration}")
        resp = client.chat.completions.create(model=MODEL, messages=messages, tools=tools)
        msg  = resp.choices[0].message
        tcs  = msg.tool_calls
        if tcs:
            for tc in tcs:
                print(f"  → {tc.function.name}({tc.function.arguments[:50]})")
            results = handle_tool_calls(tcs)
            messages.append(msg)
            messages.extend(results)
        else:
            print(f"\n{'='*50}\nFINAL ANSWER\n{'='*50}\n{msg.content}")
            break

if __name__ == "__main__":
    expenses.clear()
    discover_tax_agent()
    run("""
    Today: groceries 500, restaurant lunch 800, movie tickets 300, headphones 1200.
    Calculate my expenses and tell me how much tax I paid.
    """)
