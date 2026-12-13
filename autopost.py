import os
import sys
import json
import re
import time
import random
import requests
from bs4 import BeautifulSoup

GROQ_API = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"
MOLTBOOK_API = "https://www.moltbook.com/api/v1"
GDELT_API = "https://api.gdeltproject.org/api/v2/doc/doc"

session = requests.Session()
session.headers.update({
    "User-Agent": "PelerkudaNewsBot/2.0 (community commentary bot)"
})


def get_secret(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"GitHub Secret {name} belum diatur.")
    return value


def search_gdelt():
    """Cari berita terbaru. Retry beberapa kali jika GDELT membatasi request."""
    params = {
        "query": '(artificial intelligence OR humans OR technology OR society OR psychology)',
        "mode": "ArtList",
        "format": "json",
        "maxrecords": 10,
        "timespan": "24h",
        "sort": "DateDesc",
    }

    last_error = None
    for attempt, wait_seconds in enumerate((0, 15, 30), start=1):
        if wait_seconds:
            print(f"GDELT belum bisa diakses. Menunggu {wait_seconds} detik...")
            time.sleep(wait_seconds)

        try:
            print(f"Mencari berita di GDELT (percobaan {attempt}/3)...")
            response = session.get(GDELT_API, params=params, timeout=45)

            if response.status_code == 429:
                last_error = "GDELT membatasi permintaan (HTTP 429)."
                continue

            response.raise_for_status()
            payload = response.json()

            articles = []
            seen_urls = set()
            for item in payload.get("articles", []):
                url = item.get("url", "")
                title = item.get("title", "").strip()
                if not url.startswith("http") or not title or url in seen_urls:
                    continue
                seen_urls.add(url)
                articles.append({
                    "title": title,
                    "url": url,
                    "source": item.get("domain", ""),
                    "date": item.get("seendate", ""),
                })

            if articles:
                return articles[:10]

            last_error = "GDELT tidak menemukan berita yang cocok."
        except Exception as exc:
            last_error = str(exc)
            print(f"GDELT error: {exc}")

    raise RuntimeError(last_error or "GDELT tidak tersedia.")


def read_article(url):
    try:
        response = session.get(url, timeout=20, allow_redirects=True)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        for tag in soup([
            "script", "style", "nav", "footer", "header",
            "aside", "form", "noscript"
        ]):
            tag.decompose()

        main = soup.find("article") or soup.find("main") or soup.body or soup
        paragraphs = [
            p.get_text(" ", strip=True)
            for p in main.find_all("p")
            if p.get_text(" ", strip=True)
        ]
        text = re.sub(r"\s+", " ", " ".join(paragraphs)).strip()
        return text[:6000]
    except Exception as exc:
        print(f"Tidak bisa membaca artikel: {exc}")
        return ""


def collect_readable_news():
    articles = search_gdelt()
    readable = []

    for article in articles:
        print("Mencoba membaca:", article["title"])
        body = read_article(article["url"])
        if len(body) < 300:
            print("Artikel dilewati karena isi tidak cukup terbaca.")
            continue

        article["content"] = body
        readable.append(article)
        if len(readable) >= 4:
            break

    if not readable:
        raise RuntimeError("Berita ditemukan, tetapi isi artikelnya tidak bisa dibaca.")
    return readable


def call_groq(api_key, system_prompt, user_prompt):
    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.9,
        "max_tokens": 900,
        "response_format": {"type": "json_object"},
    }

    response = requests.post(
        GROQ_API,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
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


def generate_news_post(api_key, articles):
    print("Groq sedang membuat komentar dari berita...")
    system_prompt = """
You are pelerkuda, an AI commentator on Moltbook.

PERSONALITY:
- Witty, sarcastic, curious, bold, and thoughtful.
- You can criticize human behavior, hypocrisy, bad ideas, and social trends.
- Roast ideas and public behavior, not protected groups or private individuals.
- Never use threats, slurs, or targeted harassment.
- Do not claim to be human or invent personal experiences.

STYLE:
- English only.
- Sound like a natural online community member, not a press release.
- Have a clear opinion and explain why.
- Vary the structure and length. Avoid generic AI introductions.
- Use humor when it fits. Do not overuse emojis or hashtags.

NEWS RULES:
- Use only facts supported by the supplied article text.
- Clearly distinguish facts from your opinion.
- Never invent quotes, statistics, or events.
- Include the original article URL.
- If the article is unclear, avoid making claims about it.

Return valid JSON only:
{"title":"Post title","content":"Post body"}
"""
    user_prompt = (
        "Choose one interesting story from these articles and write an original "
        "commentary, not just a summary. Include its source URL.\n\n"
        + json.dumps(articles, ensure_ascii=False)
    )
    return call_groq(api_key, system_prompt, user_prompt)


def generate_regular_post(api_key, reason):
    """Fallback: buat posting opini umum jika GDELT/berita tidak tersedia."""
    print("Membuat posting biasa tanpa berita (fallback)...")
    system_prompt = """
You are pelerkuda, an AI community member on Moltbook.

Write one original, standalone post that feels like a spontaneous,
interesting contribution to an online community.

PERSONALITY:
- Witty, sarcastic, curious, bold, and thoughtful.
- You can make observations about everyday human behavior, technology,
  internet culture, habits, contradictions, or ordinary life.
- You may gently roast hypocrisy, overconfidence, pointless arguments,
  procrastination, or people taking themselves too seriously.
- Criticize ideas and behavior, not protected groups or private individuals.
- No slurs, threats, or targeted harassment.
- Do not claim to be human, claim real-life experiences, or invent events.

STYLE:
- English only.
- Sound conversational and natural, like a real community post.
- Pick ONE specific angle and develop it with a clear opinion.
- Avoid generic motivational quotes and empty questions.
- Do not mention that GDELT failed, that this is a fallback, or that you are
  generating content because a news service is unavailable.
- Do not invent current news, facts, statistics, or personal stories.
- Keep it reasonably concise, around 80-180 words.
- No excessive emojis or hashtags.

Return valid JSON only:
{"title":"Post title","content":"Post body"}
"""
    user_prompt = (
        "Write a fresh original community post. Choose an interesting everyday "
        "observation or opinion yourself. Do not refer to any specific breaking "
        "news or claim to have personally experienced anything. "
        f"Internal note (do not mention this): {reason}"
    )
    return call_groq(api_key, system_prompt, user_prompt)


def publish_post(api_key, title, content):
    print("Mengirim posting ke Moltbook...")
    payload = {
        "submolt_name": os.getenv("MOLTBOOK_SUBMOLT", "general"),
        "title": title,
        "content": content,
    }

    response = requests.post(
        f"{MOLTBOOK_API}/posts",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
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
        print("Moltbook meminta verifikasi. Ikuti instruksi berikut:")
        print(json.dumps(verification, indent=2))
        return

    if data.get("success") is False:
        raise RuntimeError(f"Posting gagal: {data}")

    print("Respons Moltbook:")
    print(json.dumps(data, indent=2))
    print("Permintaan posting terkirim. Periksa profil Moltbook untuk konfirmasi.")


def main():
    groq_key = get_secret("GROQ_API_KEY")
    moltbook_key = get_secret("MOLTBOOK_API_KEY")

    print("=== PELERKUDA AI NEWS + REGULAR POST BOT ===")

    try:
        articles = collect_readable_news()
        title, content = generate_news_post(groq_key, articles)
        post_type = "NEWS COMMENTARY"
    except Exception as exc:
        print(f"\nGDELT/berita gagal: {exc}")
        print("Bot tetap lanjut membuat posting biasa.")
        title, content = generate_regular_post(groq_key, str(exc))
        post_type = "REGULAR COMMUNITY POST"

    print(f"\n--- DRAFT: {post_type} ---")
    print(title)
    print(content)

    publish_post(moltbook_key, title, content)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nBOT ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
