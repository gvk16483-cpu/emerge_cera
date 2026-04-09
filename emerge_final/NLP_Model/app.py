from flask import Flask, request, jsonify
from flask_cors import CORS
from detect import predict
import os
import threading
import requests
import traceback
import time

app = Flask(__name__)
CORS(app)

MODEL_PATH = os.path.join(os.path.dirname(__file__), "clean_model.joblib")

def check_agent_health():
    """Check if the Cerebras agent is running."""
    try:
        resp = requests.get("http://127.0.0.1:8000/health", timeout=2)
        if resp.status_code == 200:
            print("✓ Agent is ONLINE and ready")
            return True
        else:
            print(f"⚠️  Agent returned status {resp.status_code}")
            return False
    except:
        print("❌ Agent is OFFLINE - Make sure agent.py is running!")
        return False

@app.route("/predict", methods=["POST"])
def predict_email():
    start_time = time.time()
    data = request.json
    print(f"DEBUG: Received Data from Extension")
    
    subject = data.get("subject", "")
    body = data.get("body", "")
    sender = data.get("from", "") 
    if not sender: sender = data.get("sender", "")
    links = data.get("links", [])
    platform = data.get("platform", "unknown")

    text = f"{subject} {body}".strip()

    try:
        # ==========================================
        # 🔹 STEP 2: LOCAL ML MODEL DECISION
        # ==========================================
        result = predict(MODEL_PATH, text, sender)
        
        ml_score = result.get("final_score", 0)
        is_hard_scam = result.get("prediction", 0) == 1
        
        ml_risk_label = "safe"
        if ml_score > 0.8: ml_risk_label = "dangerous"
        elif ml_score > 0.4: ml_risk_label = "suspicious"
        if is_hard_scam and ml_risk_label == "safe": ml_risk_label = "suspicious"

        # Defaults
        final_risk_label = ml_risk_label
        final_score = ml_score
        # 🚨 MOFIFIED: Pure ML Explanation
        explanation = "Analysis based on Machine Learning Model." 
        agent_score = None
        detected_patterns = []

        # ==========================================
        # 🔹 STEP 3: LLM AGENT ANALYSIS (Optimization)
        # ==========================================
        
        # Rule 1: If ML says "safe" → Do not call agent → Final = SAFE
        if ml_risk_label == "safe":
            final_risk_label = "safe"
            print(f"✅ ML Safe. Returning immediately.")
        
        else:
            try:
                print(f"ML {ml_risk_label}. Calling Agent at http://127.0.0.1:8000/review...")
                rich_query = f"""
                Analyze this content from {platform}. Return JSON.
                Sender: {sender}
                Subject: {subject}
                Body: {body[:2000]}
                Links: {links}
                Local ML: {ml_risk_label} ({ml_score})
                """
                
                print(f"DEBUG: Attempting agent request...")
                agent_res = requests.post(
                    "http://127.0.0.1:8000/review",
                    json={"query": rich_query},
                    timeout=15.0 
                )
                
                print(f"DEBUG: Agent response status: {agent_res.status_code}")
                
                if agent_res.status_code == 200:
                    try:
                        agent_data = agent_res.json()
                        print(f"DEBUG: Agent response: {agent_data}")
                        
                        agent_risk_label = agent_data.get("agent_risk_label", "suspicious")
                        agent_score = agent_data.get("agent_score", 0.5)
                        explanation = agent_data.get("explanation", explanation)
                        detected_patterns = agent_data.get("detected_patterns", [])
                        
                        # Normalize Agent Score (0-100 -> 0.0-1.0)
                        if agent_score is not None and agent_score > 1:
                            agent_score = agent_score / 100.0

                        print(f"✅ Agent: {agent_risk_label} ({agent_score})")

                        # ==========================================
                        # 🔹 STEP 4: DECISION OVERRIDE LOGIC
                        # ==========================================

                        # Rule 2: If ML says "suspicious" AND Agent says "safe":
                        # Final decision = SUSPICIOUS (ML retains mild warning)
                        if ml_risk_label == "suspicious" and agent_risk_label == "safe":
                            final_risk_label = "suspicious"
                            final_score = 0.45 # Set to mild suspicion score
                        
                        # Rule 3: If ML says "suspicious" AND Agent says "dangerous":
                        # Final decision = DANGEROUS
                        elif ml_risk_label == "suspicious" and agent_risk_label == "dangerous":
                            final_risk_label = "dangerous"
                            final_score = agent_score

                        # Rule 4: If ML says "dangerous":
                        elif ml_risk_label == "dangerous":
                             # Agent has higher priority
                             final_risk_label = agent_risk_label
                             
                             if agent_risk_label == "dangerous":
                                 final_score = max(ml_score, agent_score)
                             else:
                                 final_score = agent_score
                        
                        # Fallback for other cases
                        else:
                            final_risk_label = agent_risk_label
                            final_score = agent_score
                    
                    except ValueError as json_err:
                        print(f"❌ Agent response JSON parse error: {json_err}")
                        print(f"Response text: {agent_res.text}")
                        explanation = "Agent parsing error. Using ML result."

                else:
                    print(f"❌ Agent HTTP error: {agent_res.status_code}")
                    print(f"Response: {agent_res.text}")
                    explanation = f"Agent Error: HTTP {agent_res.status_code}"

            except requests.exceptions.ConnectionError as conn_err:
                print(f"❌ AGENT CONNECTION FAILED: {conn_err}")
                print("⚠️ Make sure agent.py is running on http://127.0.0.1:8000")
                explanation = "Agent not available. Check if agent.py is running."
            except requests.exceptions.Timeout:
                print("❌ AGENT TIMEOUT - Request took too long")
                explanation = "Agent analysis timed out. Using ML result."
            except Exception as e:
                print(f"❌ AGENT ERROR: {type(e).__name__}: {e}")
                traceback.print_exc()
                explanation = f"Agent error: {str(e)[:50]}"

        # ==========================================
        # 🔹 SAFETY CLAMP
        # ==========================================
        if final_risk_label == "safe":
            if final_score > 0.2:
                print(f"⚠️ CLAMPING SCORE: Safe but score was {final_score}. Resetting to 0.1")
                final_score = 0.1
        
        # Ensure Score Consistency
        if final_risk_label == "dangerous" and final_score < 0.6:
             final_score = 0.85
        if final_risk_label == "suspicious" and (final_score < 0.3 or final_score > 0.8):
             final_score = 0.45

        # ==========================================
        # 🔹 STEP 5: RESPONSE FORMAT
        # ==========================================
        scan_response = {
            "risk_label": final_risk_label,
            "final_risk_label": final_risk_label,
            "final_score": float(final_score),
            "explanation": explanation,
            "ml_score": float(ml_score),
            "agent_score": float(agent_score) if agent_score is not None else None,
            "platform": platform,
            "detected_patterns": detected_patterns
        }
        
        print(f"Sent: {final_risk_label} ({final_score})")
        return jsonify(scan_response)

    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "error": str(e), 
            "risk_label": "suspicious", 
            "explanation": f"System Error: {str(e)[:50]}"
        })

if __name__ == "__main__":
    print("\n" + "="*60)
    print("🚀 Starting Flask Server (Port 5000)")
    print("="*60)
    print("📡 Endpoint: http://127.0.0.1:5000/predict")
    print("="*60)
    
    # Check if agent is running
    print("\n⏳ Checking if Agent is running...")
    if check_agent_health():
        print("✓ Agent connection verified!")
    else:
        print("⚠️  Agent is not reachable. Will fall back to local ML model.")
        print("   Start agent.py in another terminal: python agent.py")
    
    print("\n" + "="*60)
    print("Flask server starting...\n")
    app.run(port=5000, debug=False, use_reloader=False)
