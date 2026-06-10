# 02 — Tool Calling: LLM Actually Kuch "Call" Nahi Karta

## Sabse Important Concept

> **LLM khud kuch execute nahi karta. Sirf text generate karta hai.**

Ye samajhna bahut zaroori hai. LLM tool "call" nahi karta —
wo ek special format mein **text likhta hai** jo kehta hai
"yaar, ye function call karo in arguments ke saath."

---

## Exactly Kya Hota Hai

```
Tu poochta hai: "Mera expense add karo — groceries 500 rupaye"

LLM ke dimaag mein:
"Mujhe add_expense tool use karna chahiye"

LLM ka actual output (plain JSON):
{
  "tool_call": {
    "name": "add_expense",
    "arguments": {
      "description": "groceries",
      "amount": 500,
      "category": "Food"
    }
  }
}

← BAS. LLM ka kaam khatam.
```

**Ab tera code karta hai actual kaam:**
```python
# Tera code ye JSON padhta hai
if tool_calls:
    for tc in tool_calls:
        tool_name = tc.function.name          # "add_expense"
        arguments = json.loads(tc.function.arguments)  # {description, amount, category}
        tool_fn   = globals().get(tool_name)  # actual Python function dhundho
        result    = tool_fn(**arguments)      # ACTUALLY CALL KARO
```

---

## Manager Analogy

```
Manager (LLM):
"Shashank, jaa aur GitHub pe repo ke stars check kar"

Shashank (tera code):
Actually GitHub pe jaata hai, stars dekhta hai, wapas aata hai
"Sir, 42 stars hain"

Manager (LLM):
"Client ko bolo 42 stars hain"
```

Manager ne GitHub nahi khola — **Shashank ne khola.**
Manager ne sirf instruction diya aur result interpret kiya.

---

## Tool Define Kaise Karte Hain

LLM ko tool ka pata kaise chalta hai? **JSON Schema** se —
ek structured description jo batata hai:
- Tool ka naam kya hai
- Kya karta hai (description — LLM isi se decide karta hai kab use kare)
- Kya input chahiye (parameters)

```python
add_expense_json = {
    "name": "add_expense",
    "description": "Record a new expense with amount and category",
    # ↑ YE BAHUT IMPORTANT HAI — LLM isi se decide karta hai kab use kare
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

tools = [{"type": "function", "function": add_expense_json}]
```

**Description bahut important kyun hai:**
```python
# Bura description — LLM confuse hoga
"description": "Does expense stuff."

# Accha description — LLM clearly samjhega
"description": "Record a single expense. Call once per expense mentioned by user."
```

---

## Tool Result Wapas LLM Ko

Tool run hone ke baad result wapas messages mein dalna padta hai:

```python
results.append({
    "role":        "tool",          # special role
    "content":     json.dumps(result),  # tool ka output
    "tool_call_id": tc.id           # konsi tool call ka result hai
})
```

Phir ye messages LLM ko wapas bheje jaate hain —
LLM result dekhta hai aur decide karta hai aage kya karna hai.

---

## Poora Flow Ek Baar

```
┌─────────────────────────────────────────────────────┐
│                    TOOL CALLING FLOW                 │
│                                                      │
│  messages → LLM → "add_expense call karo"            │
│                        ↓                             │
│              tera code actually call karta hai       │
│                        ↓                             │
│              result wapas messages mein              │
│                        ↓                             │
│              messages → LLM → final answer           │
└─────────────────────────────────────────────────────┘

LLM ke 2 kaam:
  1. Decide — kaunsa tool, kya arguments
  2. Final answer — tool results ko interpret karna

Actual execution — TERA CODE karta hai
```
