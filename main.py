import html
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv


HH_API_URL = "https://api.hh.ru/vacancies"
TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"
SENT_JOBS_FILE = Path("sent_jobs.json")
DEFAULT_HH_USER_AGENT = "r3nvio-job-bot/1.0 (contact: r3nvio@mail.ru)"
HH_FORBIDDEN_SEEN = False

SEARCH_QUERIES = [
    "рилсмейкер удаленно",
    "монтажер reels удаленно",
    "монтажер shorts удаленно",
    "видеомонтажер удаленно",
    "монтаж коротких видео",
    "монтажер TikTok",
    "нарезка подкастов shorts",
    "контент мейкер reels",
    "junior видеомонтажер",
    "видеомонтажер без опыта удаленно",
]

FALLBACK_SEARCH_LINKS = [
    ("Рилсмейкер удаленно", "рилсмейкер удаленно"),
    ("Монтажер Reels удаленно", "монтажер reels удаленно"),
    ("Монтажер Shorts удаленно", "монтажер shorts удаленно"),
    ("Видеомонтажер удаленно", "видеомонтажер удаленно"),
    ("Монтаж коротких видео", "монтаж коротких видео"),
    ("Монтажер TikTok", "монтажер TikTok"),
    ("Нарезка подкастов Shorts", "нарезка подкастов shorts"),
    ("Контент мейкер Reels", "контент мейкер reels"),
    ("Junior видеомонтажер", "junior видеомонтажер"),
    ("Видеомонтажер без опыта удаленно", "видеомонтажер без опыта удаленно"),
]

POSITIVE_KEYWORDS = [
    "reels",
    "shorts",
    "tiktok",
    "рилс",
    "рилсы",
    "короткие видео",
    "видеомонтаж",
    "монтаж",
    "субтитры",
    "b-roll",
    "b roll",
    "sfx",
    "подкаст",
    "говорящая голова",
    "удаленно",
    "удалённо",
    "junior",
    "начинающий",
    "без опыта",
    "частичная занятость",
    "проектная работа",
]

NEGATIVE_KEYWORDS = [
    "только в офисе",
    "работа в офисе",
    "офисный формат",
    "выездные съемки",
    "выездные съёмки",
    "выездная съемка",
    "выездная съёмка",
    "оператор",
    "senior",
    "middle+",
    "3 года опыта",
    "от 3 лет",
    "5 лет опыта",
    "от 5 лет",
    "3d",
    "blender",
    "cinema 4d",
    "сложный motion design",
    "сложная motion графика",
    "сложная моушн графика",
    "полный цикл smm",
    "ведение аккаунта",
    "таргет",
    "таргетолог",
    "продажи",
    "сторисмейкер без монтажа",
]

SCORING_RULES = [
    (["удаленно", "удалённо", "remote"], 2, "есть удаленный формат"),
    (["reels", "shorts", "tiktok", "рилс", "рилсы"], 2, "подходит под Reels / Shorts / TikTok"),
    (["короткие видео", "коротких видео", "short video"], 2, "нужен монтаж коротких видео"),
    (["субтитры"], 1, "упоминаются субтитры"),
    (["b-roll", "b roll"], 1, "есть B-roll"),
    (["sfx"], 1, "есть SFX"),
    (["подкаст", "подкасты"], 1, "может подойти опыт с нарезкой подкастов"),
    (["junior", "начинающий", "без опыта"], 2, "подходит начинающему специалисту"),
    (["частичная занятость", "неполный день"], 1, "возможна частичная занятость"),
    (["проектная работа", "проектно", "разовый проект"], 1, "есть проектный формат"),
]

PENALTY_RULES = [
    (["офис", "только в офисе"], -2),
    (["выезд", "выездная", "выездные"], -2),
    (["senior"], -3),
    (["3 года опыта", "от 3 лет", "5 лет опыта", "от 5 лет"], -3),
    (["полный цикл smm", "ведение аккаунта"], -2),
    (["съемка", "съёмка", "снимать"], -1),
    (["продажи"], -2),
    (["3d", "blender", "cinema 4d"], -3),
]


def clean_html(raw_html: str | None) -> str:
    if not raw_html:
        return ""
    without_tags = re.sub(r"<[^>]+>", " ", raw_html)
    return html.unescape(re.sub(r"\s+", " ", without_tags)).strip()


def normalize(text: str | None) -> str:
    return (text or "").lower().replace("ё", "е")


def contains_any(text: str, keywords: list[str]) -> bool:
    normalized = normalize(text)
    return any(normalize(keyword) in normalized for keyword in keywords)


def load_sent_jobs() -> set[str]:
    if not SENT_JOBS_FILE.exists():
        return set()

    try:
        with SENT_JOBS_FILE.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (json.JSONDecodeError, OSError) as error:
        print(f"Could not read {SENT_JOBS_FILE}: {error}", file=sys.stderr)
        return set()

    if isinstance(data, list):
        return {str(job_id) for job_id in data}

    print(f"{SENT_JOBS_FILE} should contain a JSON list. Starting with an empty list.", file=sys.stderr)
    return set()


def save_sent_jobs(sent_jobs: set[str]) -> None:
    with SENT_JOBS_FILE.open("w", encoding="utf-8") as file:
        json.dump(sorted(sent_jobs), file, ensure_ascii=False, indent=2)
        file.write("\n")


def format_salary(salary: dict[str, Any] | None) -> str:
    if not salary:
        return "Не указана"

    salary_from = salary.get("from")
    salary_to = salary.get("to")
    currency = salary.get("currency") or ""

    if salary_from and salary_to:
        return f"{salary_from} - {salary_to} {currency}".strip()
    if salary_from:
        return f"от {salary_from} {currency}".strip()
    if salary_to:
        return f"до {salary_to} {currency}".strip()
    return "Не указана"


def format_work_format(vacancy: dict[str, Any]) -> str:
    parts = []
    for field in ("schedule", "employment", "experience"):
        value = vacancy.get(field)
        if isinstance(value, dict) and value.get("name"):
            parts.append(value["name"])
    return ", ".join(parts) if parts else "Не указан"


def hh_headers() -> dict[str, str]:
    hh_user_agent = os.getenv("HH_USER_AGENT", DEFAULT_HH_USER_AGENT).strip() or DEFAULT_HH_USER_AGENT
    return {
        "HH-User-Agent": hh_user_agent,
    }


def log_hh_error(context: str, response: requests.Response | None, error: Exception | None = None) -> None:
    global HH_FORBIDDEN_SEEN

    if error:
        print(f"{context}: {error}", file=sys.stderr)

    if response is None:
        return

    if response.status_code == 403:
        HH_FORBIDDEN_SEEN = True

    print(f"{context}: status_code={response.status_code}", file=sys.stderr)
    print(f"{context}: url={response.url}", file=sys.stderr)
    print(f"{context}: response_text={response.text[:1000]}", file=sys.stderr)


def request_hh_json(url: str, context: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    try:
        with requests.Session() as session:
            session.headers.clear()
            response = session.get(url, params=params, headers=hh_headers(), timeout=20)
    except requests.RequestException as error:
        log_hh_error(context, None, error)
        return None

    if not response.ok:
        log_hh_error(context, response)
        return None

    try:
        return response.json()
    except ValueError as error:
        log_hh_error(f"{context}: invalid JSON", response, error)
        return None


def search_vacancies(query: str) -> list[dict[str, Any]]:
    base_params = {
        "text": query,
        "per_page": 20,
        "page": 0,
        "search_field": "name",
        "area": 113,
    }
    fallback_params = [
        base_params,
        {key: value for key, value in base_params.items() if key != "search_field"},
        {key: value for key, value in base_params.items() if key not in ("search_field", "area")},
    ]

    for attempt_number, params in enumerate(fallback_params, start=1):
        data = request_hh_json(HH_API_URL, f"HeadHunter search failed for query '{query}' attempt {attempt_number}", params)
        if data is not None:
            return data.get("items", [])

    return []


def get_vacancy_details(vacancy_id: str) -> dict[str, Any] | None:
    return request_hh_json(f"{HH_API_URL}/{vacancy_id}", f"Could not load vacancy {vacancy_id}")


def build_text_for_matching(vacancy: dict[str, Any]) -> str:
    snippets = [
        vacancy.get("name", ""),
        vacancy.get("description", ""),
        vacancy.get("responsibility", ""),
        vacancy.get("requirement", ""),
    ]

    snippet = vacancy.get("snippet")
    if isinstance(snippet, dict):
        snippets.extend([snippet.get("responsibility", ""), snippet.get("requirement", "")])

    return clean_html(" ".join(part for part in snippets if part))


def score_vacancy(vacancy: dict[str, Any]) -> tuple[int, list[str], list[str]]:
    text = build_text_for_matching(vacancy)
    title = vacancy.get("name", "")
    combined = f"{title} {text}"

    if not contains_any(combined, POSITIVE_KEYWORDS):
        return 0, [], ["нет ключевых тем из профиля"]

    strong_negative_matches = [keyword for keyword in NEGATIVE_KEYWORDS if contains_any(combined, [keyword])]
    if strong_negative_matches:
        return 0, [], [f"явный минус: {', '.join(strong_negative_matches[:3])}"]

    score = 0
    reasons = []
    penalties = []

    for keywords, points, reason in SCORING_RULES:
        if contains_any(combined, keywords):
            score += points
            reasons.append(reason)

    for keywords, points in PENALTY_RULES:
        if contains_any(combined, keywords):
            score += points
            penalties.append(f"минус за: {', '.join(keywords[:2])}")

    return max(0, min(10, score)), reasons[:6], penalties


def build_reply_template(vacancy: dict[str, Any]) -> str:
    text = build_text_for_matching(vacancy)
    extra_lines = []

    if contains_any(text, ["подкаст", "подкасты"]):
        extra_lines.append("Также могу нарезать сильные фрагменты из подкастов и длинных видео.")

    if contains_any(text, ["reels", "shorts", "tiktok", "рилс", "рилсы"]):
        extra_lines.append(
            "Понимаю формат коротких роликов: важен хук в начале, ритм, субтитры и удержание внимания."
        )

    extra_block = "\n\n".join(extra_lines)
    if extra_block:
        extra_block = f"\n\n{extra_block}"

    return (
        "Здравствуйте.\n\n"
        "Готов взяться за монтаж коротких роликов Reels / Shorts / TikTok. "
        "Делаю динамичный монтаж, хуки, субтитры, SFX, B-roll и аккуратную визуальную подачу.\n\n"
        "Могу начать с тестового ролика или небольшого объема."
        f"{extra_block}\n\n"
        "Портфолио:\n"
        "https://r3nvio-portfolio.vercel.app\n\n"
        "Telegram:\n"
        "@r3nvio"
    )


def build_telegram_message(vacancy: dict[str, Any], score: int, reasons: list[str]) -> str:
    employer = vacancy.get("employer") or {}
    company = employer.get("name", "Не указана") if isinstance(employer, dict) else "Не указана"
    url = vacancy.get("alternate_url") or vacancy.get("url") or "Ссылка не указана"
    reasons_text = "\n".join(f"- {reason}" for reason in reasons) if reasons else "- совпадает с профилем"

    return (
        "🔥 Вакансия под тебя\n\n"
        f"Название: {vacancy.get('name', 'Без названия')}\n"
        f"Компания: {company}\n"
        f"Зарплата: {format_salary(vacancy.get('salary'))}\n"
        f"Формат: {format_work_format(vacancy)}\n"
        f"Оценка: {score}/10\n\n"
        "Почему подходит:\n"
        f"{reasons_text}\n\n"
        "Ссылка:\n"
        f"{url}\n\n"
        "Готовый отклик:\n"
        f"{build_reply_template(vacancy)}"
    )


def send_telegram_message(token: str, chat_id: str, message: str) -> bool:
    url = TELEGRAM_API_URL.format(token=token)
    payload = {
        "chat_id": chat_id,
        "text": message,
        "disable_web_page_preview": True,
    }

    try:
        response = requests.post(url, json=payload, timeout=20)
        response.raise_for_status()
        return True
    except requests.RequestException as error:
        print(f"Telegram send failed: {error}", file=sys.stderr)
        if getattr(error, "response", None) is not None:
            print(f"Telegram response: {error.response.text}", file=sys.stderr)
        return False


def use_hh_api() -> bool:
    return os.getenv("USE_HH_API", "false").strip().lower() in ("1", "true", "yes", "y", "on")


def build_hh_search_url(query: str) -> str:
    return f"https://hh.ru/search/vacancy?{urlencode({'text': query, 'area': 113})}"


def build_fallback_links_message() -> str:
    links = []
    for index, (title, query) in enumerate(FALLBACK_SEARCH_LINKS, start=1):
        links.append(f"{index}. {title}\n{build_hh_search_url(query)}")
    links_text = "\n\n".join(links)

    return (
        "🔥 Проверка вакансий на сегодня\n\n"
        "HH API сейчас отключен, потому что возвращает 403. Вот быстрые ссылки для ручной проверки:\n\n"
        f"{links_text}\n\n"
        "Готовый отклик:\n\n"
        "Здравствуйте.\n\n"
        "Готов взяться за монтаж коротких роликов Reels / Shorts / TikTok. "
        "Делаю динамичный монтаж, хуки, субтитры, SFX, B-roll и аккуратную визуальную подачу.\n\n"
        "Могу начать с тестового ролика или небольшого объема.\n\n"
        "Портфолио:\n"
        "https://r3nvio-portfolio.vercel.app\n\n"
        "Telegram:\n"
        "@r3nvio"
    )


def collect_unique_vacancies() -> dict[str, dict[str, Any]]:
    vacancies = {}

    for query in SEARCH_QUERIES:
        print(f"Searching HeadHunter: {query}")
        for vacancy in search_vacancies(query):
            vacancy_id = str(vacancy.get("id", "")).strip()
            if vacancy_id:
                vacancies[vacancy_id] = vacancy
        time.sleep(0.4)

    return vacancies


def main() -> int:
    load_dotenv()

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print(
            "Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID. "
            "Set them in .env locally or in GitHub Secrets.",
            file=sys.stderr,
        )
        return 1

    if not use_hh_api():
        if send_telegram_message(token, chat_id, build_fallback_links_message()):
            print("Sent fallback HH search links message.")
        return 0

    sent_jobs = load_sent_jobs()
    found_vacancies = collect_unique_vacancies()
    new_sent_count = 0
    hh_forbidden_notified = False

    if HH_FORBIDDEN_SEEN:
        send_telegram_message(
            token,
            chat_id,
            "HH API сейчас вернул 403, вакансии не получены. Проверь лог GitHub Actions.",
        )
        hh_forbidden_notified = True

    print(f"Found {len(found_vacancies)} unique vacancies before filtering.")

    for vacancy_id, vacancy_preview in found_vacancies.items():
        if vacancy_id in sent_jobs:
            continue

        details = get_vacancy_details(vacancy_id)
        if not details:
            continue

        score, reasons, penalties = score_vacancy(details)
        if score < 5:
            print(f"Skip {vacancy_id}: score {score}/10; {', '.join(penalties) or 'not enough matches'}")
            continue

        message = build_telegram_message(details, score, reasons)
        if send_telegram_message(token, chat_id, message):
            sent_jobs.add(vacancy_id)
            new_sent_count += 1
            print(f"Sent vacancy {vacancy_id}: {details.get('name', 'Без названия')} ({score}/10)")
            time.sleep(0.8)

    if HH_FORBIDDEN_SEEN and not hh_forbidden_notified:
        send_telegram_message(
            token,
            chat_id,
            "HH API сейчас вернул 403, вакансии не получены. Проверь лог GitHub Actions.",
        )

    if new_sent_count:
        save_sent_jobs(sent_jobs)
        print(f"Saved {new_sent_count} new sent vacancy ids to {SENT_JOBS_FILE}.")
    else:
        print("No new matching vacancies to send.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
