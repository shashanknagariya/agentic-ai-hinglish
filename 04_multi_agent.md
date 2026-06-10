# 04 — Multi-Agent: Pipeline vs True Orchestrator

## Pehle Samjho — Agent Kya Hai Ultimately

> **Agent = ek function hai jiske paas apne tools hain,
> jo ek loop mein kaam karta hai jab tak kaam khatam na ho.**

Bas itna. Koi magic nahi.

```
Orchestrator ke paas 3 tools hain → recorder_agent, analyst_agent, advisor_agent
Recorder ke paas 2 tools hain     → add_expense, set_budget
Analyst ke paas 2 tools hain      → get_summary, check_overspending

Orchestrator ke liye recorder_agent EK TOOL hai —
bilkul waise jaise recorder ke liye add_expense ek tool hai.
```

Aur kitne bhi layers bana sakte ho:

```
CEO Agent
└── tool: Manager Agent
          └── tool: Worker Agent
                    └── tool: Sub-worker Agent
                              └── tool: actual Python function
```

**Jitni layers, utna complex system — concept same rehta hai.**

---

## Version 1 — Pipeline (Python Orchestrates)

```python
# Python ne decide kiya sequence — hardcoded
recorder_output = run_agent("Recorder", recorder_messages, recorder_tools)
analyst_output  = run_agent("Analyst",  analyst_messages,  analyst_tools)
advice_output   = run_agent("Advisor",  advisor_messages,  None)
```

**Problem:** Python hardcode kar raha hai order.
LLM ko kuch nahi pata ki sequence kya hai ya kyun.
Agar Recorder fail kare — Python nahi jaanta kya karna hai.

---

## Version 2 — True Orchestrator (LLM Orchestrates)

**Key difference:** Sub-agents **tools** ban jaate hain Orchestrator ke liye.
Orchestrator LLM khud decide karta hai kab kaun sa agent call karna hai.

```python
# Sub-agents wrapped as Python functions
def recorder_agent(user_input: str) -> str:
    """Records all expenses and budgets."""
    return run_agent_loop(
        system="You are an Expense Recorder...",
        user=user_input,
        tools=recorder_tools
    )

def analyst_agent(task: str) -> str:
    """Analyses recorded expenses."""
    return run_agent_loop(
        system="You are a Budget Analyst...",
        user=task,
        tools=analyst_tools
    )

def advisor_agent(analysis: str) -> str:
    """Gives financial advice."""
    return run_agent_loop(
        system="You are a Financial Advisor...",
        user=f"Analysis:\n{analysis}",
        tools=None  # pure reasoning
    )

# Ab ye functions Orchestrator ke TOOLS hain
orchestrator_tools = [
    {"type": "function", "function": {
        "name": "recorder_agent",
        "description": "Records all expenses and budgets from user message",
        "parameters": {"type": "object", "properties": {
            "user_input": {"type": "string"}
        }, "required": ["user_input"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "analyst_agent",
        "description": "Analyses recorded expenses, returns structured report",
        "parameters": {"type": "object", "properties": {
            "task": {"type": "string"}
        }, "required": ["task"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "advisor_agent",
        "description": "Takes spending analysis and returns financial advice",
        "parameters": {"type": "object", "properties": {
            "analysis": {"type": "string"}
        }, "required": ["analysis"], "additionalProperties": False}
    }}
]
```

**Orchestrator Loop:**

```python
def run_orchestrator(user_input: str):
    messages = [
        {"role": "system", "content": """
You are an Expense Management Orchestrator.
You have three specialist agents as tools.
Call them in order: recorder → analyst → advisor.
Wait for each to complete before calling next.
"""},
        {"role": "user", "content": user_input}
    ]

    while True:
        response   = client.chat.completions.create(
            model=MODEL, messages=messages, tools=orchestrator_tools
        )
        message    = response.choices[0].message
        tool_calls = message.tool_calls

        if tool_calls:
            messages.append(message)
            for tc in tool_calls:
                agent_fn = globals().get(tc.function.name)
                args     = json.loads(tc.function.arguments)

                print(f"[Orchestrator] Calling → {tc.function.name}")

                # YE LINE BLOCKS — sub-agent finish hone tak ruka rehta hai
                result = agent_fn(**args)

                print(f"[Orchestrator] {tc.function.name} done.")
                messages.append({
                    "role": "tool", "content": json.dumps(result), "tool_call_id": tc.id
                })
        else:
            print(message.content)
            break
```

---

## Comparison

| | Pipeline | True Orchestrator |
|---|---|---|
| **Control** | Python decide karta hai | LLM decide karta hai |
| **Order** | Hardcoded | Dynamic |
| **Failure handling** | Python ka kaam | LLM retry kar sakta hai |
| **Flexibility** | Rigid | LLM situation ke hisaab se adapt kar sakta hai |
| **Complexity** | Simple | Thoda zyada boilerplate |

---

## Output Mein Kya Dikhega

```
==============================
ORCHESTRATOR — Iteration 1
==============================

[Orchestrator] Calling → recorder_agent
  ── SUB-AGENT: Expense Recorder ──
  → add_expense({"description": "groceries", "amount": 500...})
  ← Recorded ✓
  → set_budget({"category": "Food", "limit": 1000})
  ← Budget set ✓
  [Recorder] DONE

[Orchestrator] recorder_agent done. Passing result back.

==============================
ORCHESTRATOR — Iteration 2   ← LLM ne khud decide kiya next step
==============================

[Orchestrator] Calling → analyst_agent
  ...
```

**Yahi agentic behavior hai** — LLM control mein hai, Python sirf execute karta hai.
