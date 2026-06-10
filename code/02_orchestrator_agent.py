"""
Orchestrator Agent — LLM Controls the Flow

3 sub-agents as tools:
  recorder_agent  → expenses record karta hai
  analyst_agent   → analysis karta hai
  advisor_agent   → advice deta hai (no tools)

Orchestrator LLM decide karta hai kab kaun sa agent call karna hai.
Python sirf loop chalata hai.

Run karo:
  python code/02_orchestrator_agent.py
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

expenses = []
budgets  = {}

# ── Level 1: Actual tool functions ───────────────────────────
def add_expense(description: str, amount: float, category: str) -> str:
    expenses.append({"description": description, "amount": amount, "category": category})
    return f"Recorded: {description} ₹{amount} [{category}]"

def set_budget(category: str, limit: float) -> str:
    budgets[category] = limit
    return f"Budget: {category} = ₹{limit}"

def get_summary() -> str:
    totals = {}
    for e in expenses:
        totals[e["category"]] = totals.get(e["category"], 0) + e["amount"]
    lines = ["Spending:"]
    for cat, total in totals.items():
        lines.append(f"  {cat}: ₹{total}")
    lines.append(f"  TOTAL: ₹{sum(totals.values())}")
    return "\n".join(lines)

def check_overspending() -> str:
    totals = {}
    for e in expenses:
        totals[e["category"]] = totals.get(e["category"], 0) + e["amount"]
    lines = ["Budget Check:"]
    for cat, limit in budgets.items():
        spent  = totals.get(cat, 0)
        status = "OVER" if spent > limit else "OK"
        lines.append(f"  {cat}: ₹{spent}/₹{limit} [{status}]")
    return "\n".join(lines)

# ── Level 2: Sub-agents (full loops, wrapped as functions) ────
def run_agent_loop(name, system, user, tools_json):
    print(f"\n  {'─'*45}")
    print(f"  SUB-AGENT: {name}")
    print(f"  {'─'*45}")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    kwargs   = {"model": MODEL, "messages": messages}
    if tools_json:
        kwargs["tools"] = tools_json
    while True:
        resp  = client.chat.completions.create(**kwargs)
        msg   = resp.choices[0].message
        tcs   = msg.tool_calls
        if tcs:
            for tc in tcs:
                fn     = globals().get(tc.function.name)
                args   = json.loads(tc.function.arguments)
                result = fn(**args) if fn else "Not found"
                print(f"    [{name}] → {tc.function.name} → {result}")
                messages.append(msg)
                messages.append({"role": "tool", "content": json.dumps(result), "tool_call_id": tc.id})
                kwargs["messages"] = messages
        else:
            final = msg.content
            print(f"    [{name}] DONE")
            return final

def recorder_agent(user_input: str) -> str:
    return run_agent_loop("Recorder", "Record all expenses and budgets. Just record.", user_input,
        [{"type": "function", "function": {"name": "add_expense", "description": "Record expense",
          "parameters": {"type": "object", "properties": {
              "description": {"type": "string"}, "amount": {"type": "number"}, "category": {"type": "string"}
          }, "required": ["description","amount","category"], "additionalProperties": False}}},
         {"type": "function", "function": {"name": "set_budget", "description": "Set budget limit",
          "parameters": {"type": "object", "properties": {
              "category": {"type": "string"}, "limit": {"type": "number"}
          }, "required": ["category","limit"], "additionalProperties": False}}}])

def analyst_agent(task: str) -> str:
    return run_agent_loop("Analyst", "Call get_summary then check_overspending. Return facts only.", task,
        [{"type": "function", "function": {"name": "get_summary", "description": "Expense summary",
          "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}}},
         {"type": "function", "function": {"name": "check_overspending", "description": "Budget check",
          "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}}}])

def advisor_agent(analysis: str) -> str:
    return run_agent_loop("Advisor", "Give 2-3 practical money-saving tips.", f"Analysis:\n{analysis}", None)

# ── Level 3: Orchestrator (LLM controls flow) ─────────────────
orchestrator_tools = [
    {"type": "function", "function": {"name": "recorder_agent",
     "description": "Records all expenses and budgets from user message",
     "parameters": {"type": "object", "properties": {"user_input": {"type": "string"}},
                    "required": ["user_input"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "analyst_agent",
     "description": "Analyses recorded expenses, returns structured report",
     "parameters": {"type": "object", "properties": {"task": {"type": "string"}},
                    "required": ["task"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "advisor_agent",
     "description": "Takes analysis and gives financial advice",
     "parameters": {"type": "object", "properties": {"analysis": {"type": "string"}},
                    "required": ["analysis"], "additionalProperties": False}}}
]

def run_orchestrator(user_input: str):
    messages  = [
        {"role": "system", "content": "Coordinate: 1) recorder_agent 2) analyst_agent 3) advisor_agent. Wait for each before calling next."},
        {"role": "user",   "content": user_input}
    ]
    iteration = 0
    while True:
        iteration += 1
        print(f"\n{'='*55}\nORCHESTRATOR — Iteration {iteration}\n{'='*55}")
        resp = client.chat.completions.create(model=MODEL, messages=messages, tools=orchestrator_tools)
        msg  = resp.choices[0].message
        tcs  = msg.tool_calls
        if tcs:
            messages.append(msg)
            for tc in tcs:
                fn     = globals().get(tc.function.name)
                args   = json.loads(tc.function.arguments)
                print(f"\n[Orchestrator] → {tc.function.name}")
                result = fn(**args)   # blocks until sub-agent done
                print(f"\n[Orchestrator] ← {tc.function.name} done")
                messages.append({"role": "tool", "content": json.dumps(result), "tool_call_id": tc.id})
        else:
            print(f"\n{'='*55}\nFINAL REPORT\n{'='*55}\n{msg.content}")
            break

if __name__ == "__main__":
    expenses.clear()
    budgets.clear()
    run_orchestrator("""
    Today: groceries 500, auto 150, team lunch 800, movie 300, headphones 1200.
    Food budget 1000, transport 200, entertainment 500.
    Give complete report with advice.
    """)
