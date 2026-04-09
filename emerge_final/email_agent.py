from cerebras.cloud.sdk import Cerebras
from input_email import email_text   # 👈 import from separate file

client = Cerebras(
    api_key="csk-9e9mj42yttnn6hptj9hd8yec4cn8rnrd3dffkkw8vecxck9p"
)

chat_completion = client.chat.completions.create(
    messages=[
        {
            "role": "user",
            "content": """You are an assistant that reads an email message and returns JSON describing whether it is a scam or risky.
Respond with a JSON object only, with keys: `risk_label`, `risk_score`, and `explanation`.
- `risk_label` should be either "safe", "suspicious", or "dangerous".
- `risk_score` should be a number between 0 and 1.
- `explanation` should be a brief rationale.

Do not include any extra text outside the JSON object.
"""
        },
        {
            "role": "user",
            "content": email_text   # 👈 using external input
        }
    ],
    model="llama3.1-8b",
)

print(chat_completion.choices[0].message.content)