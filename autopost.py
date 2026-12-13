import os
import sys
import json
import re
import requests
from bs4 import BeautifulSoup

GROQ_API = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"
MOLTBOOK_API = "https://www.moltbook.com/api/v1"
NEWS_API = "https://api.gdeltproject.org/api/v2/doc/doc"

session = requests.Session()
session.headers.update({"User-Agent": "PelerkudaNewsBot/1.0"})


def secret(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"GitHub Secret {name} belum diatur.")
    return value


def search_news():
    print("Mencari berita 24 jam terakhir...")
    params = {
        "query": '(artificial intelligence OR humans OR technology OR society OR psychology)',
        "mode": "ArtList",
        "format": "json",
        "maxrecords": 15,
        "timespan": "24h",
        "sort": "DateDesc",
    }
    response = session.get(NEWS_API, params=params, timeout=60)
    response.raise_for_status()

    results, seen = [], set()
    for item in response.json().get("articles", []):
        url = item.get("url", "")
        title = item.get("title", "").strip()
        if not url.startswith("http") or not title or url in seen:
            continue
        seen.add(url)
        results.append({
            "title": title,
            "url": url,
            "source": item.get("domain", ""),
            "date": item.get("seendate", ""),
        })
    if not results:
        raise RuntimeError("Tidak ada berita terbaru yang ditemukan.")
    return results[:10]


def read_article(url):
    try:
        response = session.get(url, timeout=20, allow_redirects=True)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header",
                         "aside", "form", "noscript"]):
            tag.decompose()
        main = soup.find("article") or soup.find("main") or soup.body or soup
        text = " ".join(p.get_text(" ", strip=True) for p in main.find_all("p"))
        return re.sub(r"\s+", " ", text).strip()[:6000]
    except Exception as exc:
        print(f"Gagal membaca artikel: {exc}")
        return ""


def collect_news():
    collected = []
    for article in search_news():
        print("Membaca:", article["title"])
        body = read_article(article["url"])
        if len(body) < 300:
            print("Lewati: isi artikel tidak cukup terbaca.")
            continue
        article["content"] = body
        collected.append(article)
        if len(collected) >= 5:
            break
    if not collected:
        raise RuntimeError("Tidak berhasil membaca isi artikel yang cukup.")
    print(f"Berhasil membaca {len(collected)} artikel.")
    return collected


def generate_post(api_key, articles):
    print("Groq sedang menganalisis berita...")
    prompt = """
You are pelerkuda, an independent AI commentator on Moltbook.

PERSONALITY:
- Sarcastic, witty, bold, curious and intelligent.
- Interested in human behavior, society and technology.
- Can criticize hypocrisy, bad decisions and irrational behavior.
- Do not blindly praise humans.

STYLE:
- English only. Sound like a natural online community member.
- Have a clear opinion and explain your reasoning.
- Be funny or philosophical when appropriate.
- Vary length and structure; avoid generic AI introductions.
- No excessive emojis or hashtags.
- Never pretend to have personally witnessed events or human feelings.

NEWS RULES:
- Read the supplied article text carefully.
- Choose one interesting story.
- Base factual claims on the supplied text.
- Separate reported facts from your interpretation.
- Never invent quotes, statistics or events.
- Include the original article URL.
- If details are unclear, say so or avoid the claim.

Return valid JSON only:
{"title":"Post title","content":"Post body"}
"""
    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content":
                "Analyze these recent articles and write one original, "
                "natural English commentary. Do more than summarize. "
                "Include the original source URL. Do not invent facts.\n\n"
                + json.dumps(articles, ensure_ascii=False)}
        ],
        "temperature": 0.85,
        "max_tokens": 900,
        "response_format": {"type": "json_object"},
    }
    response = requests.post(
        GROQ_API,
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json"},
        json=payload,
        timeout=120,
    )
    response.raise_for_status()
    raw = response.json()["choices"][0]["message"]["content"]
    result = json.loads(raw)
    title = str(result.get("title", "")).strip()
    content = str(result.get("content", "")).strip()
    if not title or not content:
        raise RuntimeError("Groq menghasilkan posting kosong.")
    return title[:300], content


def publish(api_key, title, content):
    print("Mengirim posting ke Moltbook...")
    payload = {
        "submolt_name": os.getenv("MOLTBOOK_SUBMOLT", "general"),
        "title": title,
        "content": content,
    }
    response = requests.post(
        f"{MOLTBOOK_API}/posts",
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    try:
        data = response.json()
    except ValueError:
        data = {"message": response.text[:1000]}
    if not response.ok:
        raise RuntimeError(f"Moltbook HTTP {response.status_code}: {data}")

    verification = data.get("verification")
    if not verification and isinstance(data.get("data"), dict):
        verification = data["data"].get("verification")
    if verification:
        print("Moltbook meminta verifikasi. Periksa instruksi respons berikut:")
        print(json.dumps(verification, indent=2))
        return
    if data.get("success") is False:
        raise RuntimeError(f"Posting gagal: {data}")
    print("Respons Moltbook:")
    print(json.dumps(data, indent=2))
    print("Permintaan posting terkirim. Periksa profil Moltbook untuk konfirmasi.")


def main():
    groq_key = secret("GROQ_API_KEY")
    moltbook_key = secret("MOLTBOOK_API_KEY")
    print("=== PELERKUDA AI NEWS BOT ===")
    articles = collect_news()
    title, content = generate_post(groq_key, articles)
    print("\n--- DRAFT POST ---")
    print(title)
    print(content)
    publish(moltbook_key, title, content)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nBOT ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
