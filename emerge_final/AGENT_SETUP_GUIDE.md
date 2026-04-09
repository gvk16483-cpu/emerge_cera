# Agent Setup & Testing Guide

## Quick Start (Two Terminals)

### Terminal 1 - Start the AI Agent
```bash
cd C:\Users\vamkr\OneDrive\Desktop\emerge_final
.venv\Scripts\python.exe NLP_Model/agent.py
```

You should see:
```
============================================================
🚀 Starting AI Agent (Cerebras - llama3.1-8b)
============================================================
📡 Server: http://127.0.0.1:8000
📌 Health Check: http://127.0.0.1:8000/health
📌 Review Endpoint: POST http://127.0.0.1:8000/review
============================================================

🔌 Testing Cerebras API connection...
✓ Cerebras API is working!

Starting FastAPI server...
```

### Terminal 2 - Start the Flask App
```bash
cd C:\Users\vamkr\OneDrive\Desktop\emerge_final
.venv\Scripts\python.exe NLP_Model/app.py
```

You should see:
```
============================================================
🚀 Starting Flask Server (Port 5000)
============================================================
📡 Endpoint: http://127.0.0.1:5000/predict
============================================================

⏳ Checking if Agent is running...
✓ Agent connection verified!
...
Flask server starting...
```

## Logic Flow

### ✅ AGENT CALLING LOGIC (Intact)

1. **ML Model Analysis:**
   - Analyzes email with local ML model
   - Returns: `ml_risk_label` ("safe", "suspicious", or "dangerous")

2. **Agent Calling Decision:**
   ```
   IF ml_risk_label == "safe":
       → Return immediately WITHOUT calling agent
       → Explanation: "Analysis based on Machine Learning Model"
   
   ELSE (ml_risk_label is "suspicious" or "dangerous"):
       → Call agent.py at http://127.0.0.1:8000/review
       → Use agent decision to override or confirm ML decision
   ```

3. **Decision Override Rules:**
   - **ML: suspicious + Agent: safe** → Final: suspicious (ML retains warning)
   - **ML: suspicious + Agent: dangerous** → Final: dangerous
   - **ML: dangerous** → Final: agent_risk_label (Agent has priority)

## Troubleshooting

### Issue: "Agent Unavailable" Error

**Symptoms:**
- Flask app shows: `❌ AGENT CONNECTION FAILED`
- Response says: "Agent not available"

**Fixes:**
1. ✓ **Agent.py must be running first** - Start Terminal 1 before Terminal 2
2. ✓ **Check ports:**
   - Agent: http://127.0.0.1:8000/health
   - Flask: http://127.0.0.1:5000
3. ✓ **Check Cerebras API key** - Verify key in agent.py is valid
4. ✓ **Check network** - Firewall isn't blocking localhost:8000

### Issue: JSON Parsing Errors

**Symptoms:**
- Agent response says "Format Error"

**Fixes:**
1. Check agent.py logs for raw response
2. Verify system prompt returns valid JSON
3. Check max_tokens isn't too low

### Testing Agent Directly

```bash
# Test health check
curl http://127.0.0.1:8000/health

# Test with sample query
curl -X POST http://127.0.0.1:8000/review \
  -H "Content-Type: application/json" \
  -d '{"query":"Test scam email content. Money urgent."}'
```

## Debug Output

When running, watch the console logs:

**Good Flow (ML says "suspicious"):**
```
✅ ML Safe. Returning immediately.
(no agent call needed)
```

**Good Flow (ML says "suspicious"):**
```
ML suspicious. Calling Agent at http://127.0.0.1:8000/review...
DEBUG: Attempting agent request...
DEBUG: Agent response status: 200
DEBUG: Agent response: {'agent_risk_label': 'dangerous', ...}
✅ Agent: dangerous (0.85)
```

**Bad Flow (Agent unavailable):**
```
ML suspicious. Calling Agent at http://127.0.0.1:8000/review...
DEBUG: Attempting agent request...
❌ AGENT CONNECTION FAILED: Connection refused
⚠️ Make sure agent.py is running on http://127.0.0.1:8000
```

## Changes Made

1. ✅ **agent.py** - Better error handling and debugging
2. ✅ **app.py** - Detailed logging with agent connection checks
3. ✅ **Health check endpoint** - `/health` endpoint to verify agent is running
4. ✅ **Connection diagnostics** - Clear error messages when agent is unreachable
5. ✅ **Logic verified** - Agent only called when ML flags suspicious/dangerous

## Key Points

- **Agent is ONLY called when ML model returns "suspicious" or "dangerous"**
- **If ML says "safe", agent is never contacted (optimization)**
- **Agent endpoint must be responding within 15 seconds**
- **Both scripts must be running for full functionality**
- **Flask app gracefully falls back to ML-only if agent is unavailable**
