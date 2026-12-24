import os
import re
import sys
import time
import html
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone


HH_API = "https://api.hh.ru/vacancies"
TELEGRAM_API = "https://api.telegram.org/bot"
QUERIES = [
    "Продакт-менеджер",
    "Продакт-лид",
    "Product Owner",
    "Product Manager",
]


def fetch_json(url, timeout=30):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            "Accept": "application/json, text/html;q=0.9",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json_load(response)


def json_load(response):
    import json

    return json.loads(response.read().decode("utf-8"))


def hh_search(query, area):
    params = urllib.parse.urlencode(
        {
            "text": query,
            "area": area,
            "period": 1,
            "per_page": 100,
            "order_by": "publication_time",
        }
    )
    try:
        return fetch_json(f"{HH_API}?{params}")["items"]
    except Exception:
        return hh_search_html(query, area)


def hh_search_html(query, area):
    params = urllib.parse.urlencode(
        {
            "text": query,
            "area": area,
            "search_period": 1,
            "order_by": "publication_time",
        }
    )
    url = f"https://hh.ru/search/vacancy?{params}"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        page = response.read().decode("utf-8", "replace")

    vacancies = []
    seen = set()
    for vacancy_id, name in re.findall(
        r'href="/vacancy/(\d+)\?[^"]*"[^>]*>([^<]{3,200})',
        page,
    ):
        vacancy_id = vacancy_id
        name = html.unescape(name).strip()
        if vacancy_id in seen:
            continue
        seen.add(vacancy_id)
        vacancies.append(
            {
                "id": vacancy_id,
                "name": name,
                "employer": {"name": "Компания не указана в карточке"},
                "published_at": datetime.now(timezone.utc).isoformat(),
                "area": {"name": "Россия"},
                "schedule": {"name": "Формат не указан"},
                "alternate_url": f"https://hh.ru/vacancy/{vacancy_id}",
                "snippet": {"requirement": "Требования не указаны"},
            }
        )
    return vacancies


def relevant(vacancy):
    name = vacancy["name"].lower()
    forbidden = ("junior", "джуниор", "project manager", "менеджер проекта")
    if any(word in name for word in forbidden):
        return False
    return bool(
        re.search(r"продукт|product|product owner|продакт|владелец продукта", name)
    )


def collect():
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    jobs = {}

    for area in (113,):  # Russia
        for query in QUERIES:
            try:
                for vacancy in hh_search(query, area):
                    if not relevant(vacancy):
                        continue

                    published = datetime.fromisoformat(
                        vacancy["published_at"].replace("Z", "+00:00")
                    )
                    if published < cutoff:
                        continue

                    jobs[vacancy["id"]] = {
                        "name": vacancy["name"],
                        "company": vacancy["employer"]["name"],
                        "location": vacancy["area"]["name"],
                        "format": (
                            vacancy["schedule"]["name"]
                            if vacancy.get("schedule")
                            else "Не указан"
                        ),
                        "url": vacancy["alternate_url"],
                        "requirements": vacancy["snippet"].get(
                            "requirement"
                        )
                        or "Требования не указаны",
                    }
            except Exception as error:
                print(f"HH search failed for {query}: {error}", file=sys.stderr)

    return list(jobs.values())


def format_message(jobs):
    if not jobs:
        return "Свежих релевантных вакансий за последние 24 часа нет."

    lines = ["Свежие вакансии для ролей Product Management / PO · 24 часа"]
    for index, job in enumerate(jobs, start=1):
        requirements = re.sub(r"<[^>]+>", " ", job["requirements"])
        requirements = re.sub(r"\s+", " ", requirements).strip()
        lines.extend(
            [
                "",
                f"{index}. {job['name']} — {job['company']}",
                f"Формат: {job['format']}",
                f"Локация: {job['location']}",
                f"Ключевые требования: {requirements[:500]}",
                f"Ссылка: {job['url']}",
            ]
        )
    return "\n".join(lines)


def send_telegram(message):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    url = f"{TELEGRAM_API}{token}/sendMessage"

    chunks = [message[i : i + 3800] for i in range(0, len(message), 3800)]
    if not chunks:
        chunks = [message]

    for chunk in chunks:
        data = urllib.parse.urlencode(
            {
                "chat_id": chat_id,
                "text": chunk,
                "disable_web_page_preview": "true",
            }
        ).encode()
        request = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json_load(response)
        if not result.get("ok"):
            raise RuntimeError(f"Telegram send failed: {result}")
        time.sleep(1)


if __name__ == "__main__":
    jobs = collect()
    send_telegram(format_message(jobs))
