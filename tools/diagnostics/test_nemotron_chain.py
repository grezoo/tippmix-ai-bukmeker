import os, requests, json
from dotenv import load_dotenv

load_dotenv(".env")
nv_key = os.getenv("NVIDIA_API_KEY")
headers = {"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"}

models_to_try = [
    "nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/nemotron-3.5-lightning-30b-a3b"
]

prompt = "Te egy profi kvantitatív sportelemző vagy. Elemezd az Arsenal vs Chelsea meccset magyarul.\n" \
         "Válaszolj KIZÁRÓLAG egy érvényes JSON formátummal:\n" \
         "{\"qualitative_delta_home\": 0.05, \"injury_news\": \"Arsenal sérülések: teljes keret.\", \"h2h_summary\": \"Utolsó 3 meccsből 2 hazai győzelem.\", \"rationale\": \"Az Arsenal hazai pályán stabil és gólképes.\"}"

for m in models_to_try:
    payload = {
        "model": m,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "max_tokens": 300
    }
    try:
        r = requests.post("https://integrate.api.nvidia.com/v1/chat/completions", headers=headers, json=payload, timeout=10)
        print(f"{m} -> HTTP {r.status_code}")
        if r.status_code == 200:
            print("SIKERES NVIDIA NEMOTRON VÁLASZ:")
            print(r.json()["choices"][0]["message"]["content"])
            break
    except Exception as e:
        print(f"{m} -> Error: {e}")
