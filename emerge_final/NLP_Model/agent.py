import os
from cerebras.cloud.sdk import Cerebras
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn
import json
import traceback
import re

# -----------------------------
# Configuration
# -----------------------------
api_key = "csk-9e9mj42yttnn6hptj9hd8yec4cn8rnrd3dffkkw8vecxck9p"
client = Cerebras(api_key=api_key)

# Use the model as requested by the user
MODEL_NAME = "llama3.1-8b" 

# -----------------------------
# FastAPI App
# -----------------------------
app = FastAPI(title="AI Scam Reviewer API")

# -----------------------------
# Models & Prompts
# -----------------------------

# EXPLICIT SCORING PROMPT
SYSTEM_PROMPT = """
Analyze content for Scam/Risk.
Output JSON ONLY.
Explanation must be concise but helpful (2-3 sentences).

SCORING RULES:
- If SAFE: Score MUST be between 0 and 15.
- If SUSPICIOUS: Score MUST be between 40 and 75.
- If DANGEROUS: Score MUST be between 80 and 100.

Format:
{
  "agent_risk_label": "safe" | "suspicious" | "dangerous", 
  "agent_score": <int>, 
  "explanation": "<reasoning>",
  "detected_patterns": ["Pattern1"]
}
"""

class ReviewRequest(BaseModel):
    query: str

def extract_json(text):
    try:
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match: return json.loads(match.group(0))
        
        cleaned = text.strip()
        if cleaned.startswith("```json"): cleaned = cleaned[7:]
        if cleaned.startswith("```"): cleaned = cleaned[3:]
        if cleaned.endswith("```"): cleaned = cleaned[:-3]
        return json.loads(cleaned.strip())
    except:
        return None

# -----------------------------
# Endpoints
# -----------------------------

@app.get("/health")
async def health_check():
    """Health check endpoint to verify agent is running."""
    return {"status": "healthy", "model": MODEL_NAME}

@app.post("/review")
async def review_content(request: ReviewRequest):
    try:
        print(f"🔄 Agent received request: {request.query[:100]}...")
        
        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": request.query
                }
            ],
            model=MODEL_NAME,
            temperature=0.4,
            max_tokens=8192
        )

        text_response = chat_completion.choices[0].message.content.strip()
        print(f"✓ Agent raw response: {text_response[:200]}...")

        response_json = extract_json(text_response)

        if response_json:
            print(f"✓ Successfully parsed JSON: {response_json}")
            return response_json
        else:
            print(f"⚠️ Failed to parse JSON from: {text_response}")
            return {
                "agent_risk_label": "suspicious",
                "agent_score": 50,
                "explanation": "Could not parse agent response format.",
                "detected_patterns": ["Format Error"]
            }

    except Exception as e:
        print(f"❌ Agent Error: {type(e).__name__}: {e}")
        traceback.print_exc()
        return {
            "error": str(e),
            "agent_risk_label": "suspicious", 
            "agent_score": 50,
            "explanation": f"Agent processing error: {str(e)[:100]}",
            "detected_patterns": ["Error"]
        }

if __name__ == "__main__":
    print("\n" + "="*60)
    print(f"🚀 Starting AI Agent (Cerebras - {MODEL_NAME})")
    print("="*60)
    print(f"📡 Server: http://127.0.0.1:8000")
    print(f"📌 Health Check: http://127.0.0.1:8000/health")
    print(f"📌 Review Endpoint: POST http://127.0.0.1:8000/review")
    print("="*60 + "\n")
    
    try:
        print("🔌 Testing Cerebras API connection...")
        chat_completion = client.chat.completions.create(
            messages=[{"role": "user", "content": "ping"}],
            model=MODEL_NAME,
            max_tokens=10
        )
        print("✓ Cerebras API is working!\n")
    except Exception as e:
        print(f"⚠️  Cerebras API test failed: {e}\n")
    
    print("Starting FastAPI server...\n")
    uvicorn.run(app, host="127.0.0.1", port=8000)
