# 01 — Basics: LLM, API, Agent

## LLM Kya Hai?

LLM = Large Language Model. Basically ek **bahut padha likha banda** jo text input leta hai
aur text output deta hai.

```
Input (Prompt):  "2+2 kya hota hai?"
Output:          "4"
```

Bas itna hi. LLM ko kuch "run" nahi karna, kuch "execute" nahi karna —
sirf text in, text out.

---

## API Kya Hai?

API = us padhe likhe bande se **baat karne ka tarika**.

**Waiter analogy:**
```
Tu (code)     =  Customer
OpenAI/Anthropic  =  Kitchen (jahan LLM hai)
API           =  Waiter

Tu waiter ko order deta hai (API call)
Waiter kitchen mein jaata hai (request process)
Wapas answer laata hai (response)
Tu seedha kitchen mein nahi jaata
```

**Code mein:**
```python
from openai import OpenAI

client = OpenAI(api_key="your-key")

response = client.chat.completions.create(
    model="gpt-4",
    messages=[
        {"role": "user", "content": "2+2 kya hota hai?"}
    ]
)

print(response.choices[0].message.content)  # "4"
```

---

## Messages Format

LLM ke saath baat karna ek conversation ki tarah hota hai:

| Role | Kaun | Kab Use Karo |
|------|------|--------------|
| `system` | Tum (instructions) | Agent ka personality/rules set karo |
| `user` | User ka message | Jo user ne pucha |
| `assistant` | LLM ka response | Jo LLM ne jawab diya |
| `tool` | Tool ka result | Jab tool call hoti hai |

```python
messages = [
    {"role": "system",    "content": "Tu ek helpful assistant hai."},
    {"role": "user",      "content": "Mera naam Shashank hai."},
    {"role": "assistant", "content": "Namaste Shashank!"},
    {"role": "user",      "content": "Mera naam kya hai?"},
]
# LLM bolega: "Tumhara naam Shashank hai"
# Kyunki poori history messages list mein hai
```

---

## Agent Kya Hai?

**Teen definitions hain world mein:**
1. AI jo tumhare liye independently kaam kare — Sam Altman
2. System jisme LLM workflow control kare — Anthropic
3. **LLM jo tools loop mein run karke goal achieve kare** — Emerging definition

**Seedha baat:**

```
Calculator  ≠  Agent
  (tu input deta hai, wo result deta hai, khatam)

Employee    =  Agent
  (tu goal deta hai, wo khud plan banata hai,
   tools use karta hai, kaam complete karta hai)
```

**Formula:**

```
Agent = LLM + Tools + Loop

LLM   → sochta hai, decide karta hai
Tools → actual kaam karta hai (file read, API call, etc.)
Loop  → jab tak kaam khatam na ho, chalta rehta hai
```

---

## Sab Kuch Prompt Hi Hai

Ek important realization — **sab kuch fundamentally prompt hi hai.**

```
System message    = prompt
User message      = prompt
Tool result       = prompt (LLM ko wapas bheja)
Agent ka kaam     = better prompts banana aur manage karna
```

LLM ke liye sab text hai — teri poori "agent" sirf
text in/text out ka sophisticated arrangement hai.
