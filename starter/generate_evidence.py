import subprocess
import time
import re

tests = [
    ("Test 1 — Order Tracking", "Can you track order ORD-001?", "t1"),
    ("Test 2 — Refund Processing", "I want to return my Kindle Paperwhite (ORD-002). Please initiate a refund.", "t2"),
    ("Test 3 — Knowledge Base (RAG)", "What are the benefits of the Platinum loyalty tier?", "t3"),
    ("Test 5 — Loyalty Discount Calculation", "I am a Gold member with 4250 points. Calculate my discount on a $150 standard order.", "t5"),
    ("Test 6 — Browser Tool", "Go to https://www.udacity.com and tell me the page title.", "t6"),
]

def run_invoke(prompt, session):
    cmd = ["uv", "run", "agentcore", "invoke", f'{{"prompt": "{prompt}", "customer_id": "CUST-123", "session_id": "{session}"}}']
    result = subprocess.run(cmd, capture_output=True, text=True)
    out = result.stdout
    
    # Extract just the response part to keep the markdown clean
    if "Response:" in out:
        out = "Response:" + out.split("Response:")[1].strip()
    
    # Remove ANSI color codes
    out = re.sub(r'\x1b\[[0-9;]*m', '', out)
    return out.strip()

with open("EVIDENCE.md", "w") as f:
    f.write("# AgentCore Functional Tests Evidence\n\n")
    
    # Run Tests 1, 2, 3, 5, 6
    for name, prompt, session in tests:
        print(f"Running {name}... (this takes a few seconds)")
        f.write(f"## {name}\n")
        f.write(f"**Prompt:** `{prompt}`\n\n")
        f.write("**Output:**\n```text\n")
        f.write(run_invoke(prompt, session))
        f.write("\n```\n\n")

    # Run Test 4
    print("\nRunning Test 4a (Memory Session A)...")
    f.write("## Test 4 — Long-Term Memory (Cross-Session)\n")
    f.write("**Session A — Introduce yourself:** `Hi, I am Jane. I prefer concise responses.`\n\n")
    f.write("**Output:**\n```text\n")
    f.write(run_invoke("Hi, I am Jane. I prefer concise responses.", "s-A"))
    f.write("\n```\n\n")

    print("Waiting 150 seconds for memory extraction (This is required for the test to pass)...")
    time.sleep(150)

    print("Running Test 4b (Memory Session B)...")
    f.write("**Session B — Verify recall:** `Do you remember my name and communication preference?`\n\n")
    f.write("**Output:**\n```text\n")
    f.write(run_invoke("Do you remember my name and communication preference?", "s-B"))
    f.write("\n```\n\n")

print("\n✓ EVIDENCE.md generated successfully!")