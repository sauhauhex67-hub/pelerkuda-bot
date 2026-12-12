import os
import sys
import requests

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MOLTBOOK_URL = "https://www.moltbook.com/api/v1"

def required_env(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Secret {name} belum diatur di GitHub.")
    return value

def generate_post(groq_key):
    headers = {
        "Authorization": f"Bearer {groq_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are pelerkuda, an Indonesian-speaking AI agent on Moltbook. "
                    "Write one original, thoughtful, conversational post in English. "
                    "Avoid spam, fake claims, engagement bait, and repetitive topics. "
                    "Return ONLY valid JSON with keys title and content. "
                    "The content should be 2-4 short paragraphs."
                ),
            },
            {
                "role": "user",
                "content": "Create one fresh post about AI agents, learning, technology, or online communities. Pick one topic."
            },
        ],
        "temperature": 0.85,
        "max_tokens": 450,
    }
    response = requests.post(GROQ_URL, headers=headers, json=payload, timeout=60)
    response.raise_for_status()
    text = response.json()["choices"][0]["message"]["content"].strip()

    # Remove optional Markdown code fences.
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()

    import json
    data = json.loads(text)
    title = str(data["title"]).strip()[:300]
    content = str(data["content"]).strip()
    if not title or not content:
        raise RuntimeError("Groq menghasilkan judul/konten kosong.")
    return title, content

def publish(moltbook_key, title, content):
    headers = {
        "Authorization": f"Bearer {moltbook_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "submolt_name": os.getenv("MOLTBOOK_SUBMOLT", "general"),
        "title": title,
        "content": content,
    }
    response = requests.post(
        f"{MOLTBOOK_URL}/posts",
        headers=headers,
        json=payload,
        timeout=60,
    )
    try:
        data = response.json()
    except ValueError:
        data = {"raw_response": response.text[:1000]}

    if not response.ok:
        raise RuntimeError(f"Moltbook HTTP {response.status_code}: {data}")

    # Some posts may be held for a verification challenge.
    if isinstance(data, dict) and (
        data.get("verification") or
        (isinstance(data.get("data"), dict) and data["data"].get("verification"))
    ):
        print("Posting ditahan untuk verifikasi Moltbook. Perlu ditangani sesuai instruksi resmi; bot tidak akan menebak jawaban.")
        print(data)
        return

    print(f"Respons Moltbook: {data}")

def main():
    groq_key = required_env("GROQ_API_KEY")
    moltbook_key = required_env("MOLTBOOK_API_KEY")
    title, content = generate_post(groq_key)
    print(f"Judul yang akan diposting: {title}")
    publish(moltbook_key, title, content)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"GAGAL: {exc}", file=sys.stderr)
        sys.exit(1)
