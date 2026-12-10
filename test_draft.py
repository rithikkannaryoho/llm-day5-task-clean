import requests

BASE = "http://127.0.0.1:8000"

CONVOS = {
    "s1": ("formal", [
        ("user", "Hi, I'm Rahul. My order #1001 hasn't arrived yet."),
        ("assistant", "Sorry Rahul. Order #1001 shipped on Monday and is delayed at the courier hub."),
        ("user", "When will it arrive?"),
        ("assistant", "Expected delivery is within 2 days. You'll get a tracking SMS."),
    ]),
    "s2": ("friendly", [
        ("user", "Hello, this is Priya. I want a refund for order #2002, the item arrived damaged."),
        ("assistant", "So sorry Priya! Please send a photo of the damaged item."),
        ("user", "Sent it just now."),
        ("assistant", "Thanks! Refund approved, it will reach your account in 5-7 business days."),
    ]),
}

for sid, (tone, msgs) in CONVOS.items():
    for role, content in msgs:
        requests.post(f"{BASE}/sessions/{sid}/messages", json={"role": role, "content": content})
    r = requests.post(f"{BASE}/draft-email", json={"session_id": sid, "tone": tone})
    print(f"\n--- {sid} ({tone}) | status {r.status_code} ---")
    if r.ok:
        print(r.json())
        print("\n" + r.json()["subject"] + "\n\n" + r.json()["body"])
    else:
        print(r.text)