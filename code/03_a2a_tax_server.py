"""
Tax Agent — A2A Compliant Server (port 8001)

A2A endpoints:
  GET  /.well-known/agent.json  → Agent Card
  POST /tasks/send              → Task handle karo

Pehle start karo:
  python code/03_a2a_tax_server.py

Phir 04_a2a_expense_agent.py run karo.
"""

from fastapi import FastAPI
from pydantic import BaseModel
from dotenv import load_dotenv
from openai import OpenAI
import os

load_dotenv()

app    = FastAPI()
client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL"),
    api_key="dummy",
    default_headers={"X-API-KEY": os.getenv("LLM_API_KEY")}
)
MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-5")

class MessagePart(BaseModel):
    text: str

class Message(BaseModel):
    role:  str
    parts: list[MessagePart]

class TaskRequest(BaseModel):
    id:      str
    message: Message

@app.get("/.well-known/agent.json")
def agent_card():
    return {
        "name":        "Tax Calculator Agent",
        "description": "Calculates GST and income tax from expense data",
        "version":     "1.0",
        "url":         "http://localhost:8001",
        "skills": [{"id": "calculate_tax", "name": "Calculate Tax",
                    "description": "Given expenses, calculates applicable taxes"}]
    }

@app.post("/tasks/send")
def handle_task(task: TaskRequest):
    user_msg = task.message.parts[0].text
    print(f"\n[Tax Agent] Task: {user_msg[:60]}...")

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": """You are a tax expert for India.
GST rates: restaurants/services = 18%, groceries = 0%, entertainment = 18%.
Give concise breakdown: item → tax amount, then total."""},
            {"role": "user", "content": user_msg}
        ]
    )
    result = response.choices[0].message.content
    print(f"[Tax Agent] Done.")

    return {
        "id":        task.id,
        "status":    {"state": "completed"},
        "artifacts": [{"parts": [{"text": result}]}]
    }

if __name__ == "__main__":
    import uvicorn
    print("Tax Agent: http://localhost:8001")
    print("Agent Card: http://localhost:8001/.well-known/agent.json")
    uvicorn.run(app, host="0.0.0.0", port=8001)
