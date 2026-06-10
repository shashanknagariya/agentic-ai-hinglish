# 08 — Claude Code Skills aur Memory

## Memory Kya Hai

Memory = persistent knowledge jo Claude future sessions mein yaad rakhta hai.

```
~/.claude/projects/<project>/memory/
├── MEMORY.md                    ← index file
├── reference_company_api.md     ← company API ka pattern
├── user_preferences.md          ← user ka style
└── project_context.md           ← project ke baare mein
```

**Example — Company API Memory:**

```markdown
---
name: reference_company_llm_api
description: Company-hosted LLM API — auth pattern aur env vars
metadata:
  type: reference
---

Company ka portal X-API-KEY header se authenticate karta hai.

Client setup:
```python
client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL"),
    api_key="dummy",          # OpenAI SDK ko value chahiye, but ignored
    default_headers={"X-API-KEY": os.getenv("LLM_API_KEY")}
)
```

Env vars: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL
```

Ab Claude ko baar baar explain nahi karna padega company API ke baare mein.

---

## Skills Kya Hain

Skills = slash commands jo Claude Code execute kar sakta hai.

**Built-in skills:** `/code-review`, `/run`, `/security-review` etc.

**Custom skills:** Tum khud bana sakte ho.

```
.claude/
  commands/
    my-skill.md    ← /my-skill command ban jaata hai
```

**Example — Hinglish Explainer Skill:**

```markdown
# .claude/commands/hinglish-explain.md

Explain the following code in Hinglish (Hindi + English mix).
Use desi analogies. Keep it casual like a friend explaining over chai.

Technical terms (LLM, agent, tool, API) always stay in English.

Code: $ARGUMENTS
```

Use: `/hinglish-explain def loop(messages):`

---

## Memory vs Skill vs Custom Command

| | Memory | Built-in Skill | Custom Command |
|---|---|---|---|
| **Kya hai** | Persistent fact | Pre-built workflow | Tumhara workflow |
| **Kahan save** | `memory/*.md` | Claude Code mein | `.claude/commands/` |
| **Kaise trigger** | Automatic | `/skill-name` | `/command-name` |
| **Example** | Company API pattern | `/code-review` | `/hinglish-explain` |
| **Purpose** | Claude ko yaad dilana | Ready-made kaam | Baar baar kaam |

---

## SKILL.md Format (Advanced Skills)

Koi ne ek aur convention banaya — `~/.claude/skills/<name>/SKILL.md`:

```markdown
# Skill Name

description: Kya karta hai, trigger phrases

## When to invoke
- User says "trigger phrase 1" → Setup flow
- User says "trigger phrase 2" → Stop flow

## Setup flow
1. Step 1 — exact command
2. Step 2 — exact command

## Files in this skill
~/.claude/skills/skill-name/
├── SKILL.md
└── scripts/
    └── helper.py
```

Ye built-in feature nahi hai exactly — ek community convention hai
jahan detailed instructions file mein rakhi jaati hain
taaki ek complex workflow reusable ho sake.

---

## Company API Ko Sahi Tarike Se Use Karna

Company ka portal standard Bearer token nahi use karta —
`X-API-KEY` header se authenticate karta hai:

```python
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL"),
    api_key="dummy",                              # required by SDK, ignored by server
    default_headers={"X-API-KEY": os.getenv("LLM_API_KEY")}
)

MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-5")
```

**.env file:**
```
LLM_BASE_URL=https://your-company-portal/v1
LLM_API_KEY=your-actual-key
LLM_MODEL=claude-sonnet-4-5
```

**Aur ek common bug:** `finish_reason` company portals mein alag hota hai.
```python
# GALAT
if finish_reason == "tool_calls":

# SAHI — tool_calls directly check karo
if tool_calls:
```
