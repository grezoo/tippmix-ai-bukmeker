import os, requests, json
from dotenv import load_dotenv

load_dotenv(".env")
nv_key = os.getenv("NVIDIA_API_KEY")
headers = {"Authorization": f"Bearer {nv_key}", "Content-Type": "application/json"}

prompt = "Te egy profi kvantitatív sportelemző vagy. Elemezd az Arsenal vs Chelsea rangadót magyarul.\n" \
         "Válaszolj egy JSON objektummal:\n" \
         "{\"qualitative_delta_home\": 0.05, \"injury_news\": \"Arsenal teljes kerettel készül.\", \"h2h_summary\": \"Utolsó 3 meccsen hazai győzelem.\", \"rationale\": \"Az Arsenal hazai pályán domináns támadófocit játszik.\"}"

payload = {
    "model": "nvidia/nemotron-3-ultra-550b-a55b",
    "messages": [{"role": "user", "content": prompt}],
    "temperature": 0.2,
    "max_tokens": 250
}

r = requests.post("https://integrate.api.nvidia.com/v1/chat/completions", headers=headers, json=payload, timeout=15)
print("Status:", r.status_code)
if r.status_code == 200:
    print("Nemotron 550B Elemzés:")
    print(r.json()["choices"][0]["message"]["content"])
