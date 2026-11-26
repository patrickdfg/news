# 전기 뉴스 RSS를 읽어 최근 12주 기사와 수집 결과를 저장합니다.
import json
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

KST = timezone(timedelta(hours=9))
OUTPUT = Path(__file__).resolve().parents[1] / "site" / "articles.json"
TOPICS = {
    "grid": ("전력망", "송전", "배전", "변전소", "변압기", "HVDC", "전력계통"),
    "renewable": ("태양광", "풍력발전", "재생에너지", "신재생에너지"),
    "battery": ("배터리", "에너지저장장치", "ESS", "이차전지", "전기차 충전"),
    "career": ("전기기능사", "전기기사 자격증", "전기과 취업", "전기설비 안전", "전기안전점검", "전기안전관리"),
}
FEEDS = [("electimes", "https://www.electimes.com/rss/allArticle.xml")]
for topic, keywords in TOPICS.items():
    query = " OR ".join(f'"{keyword}"' for keyword in keywords)
    params = {"q": f"({query}) when:8d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"}
    FEEDS.append((topic, "https://news.google.com/rss/search?" + urlencode(params)))


def match_topic(title):
    for topic, keywords in TOPICS.items():
        for keyword in keywords:
            if keyword.isascii():
                if re.search(rf"(?<![a-zA-Z]){keyword}(?![a-zA-Z])", title, re.I):
                    return topic
            elif keyword in title:
                return topic
    return None


def title_key(title):
    return "".join(char for char in unicodedata.normalize("NFKC", title).casefold() if char.isalnum())


def read_feed(feed, now):
    topic, url = feed
    request = Request(url, headers={"User-Agent": "ElectricalStudyNews/1.0", "Accept": "application/rss+xml, application/xml"})
    with urlopen(request, timeout=20) as response:
        payload = response.read(2_000_001)
    if len(payload) > 2_000_000:
        raise ValueError("피드 크기 제한 초과")

    channel = ElementTree.fromstring(payload).find("channel")
    if channel is None:
        raise ValueError("RSS 채널 없음")

    articles = []
    for item in channel.findall("item"):
        title = " ".join(item.findtext("title", "").split())
        source = "전기신문" if topic == "electimes" else item.findtext("source", "").strip()
        link = item.findtext("link", "").strip()
        if not title or not source or urlsplit(link).scheme != "https" or not urlsplit(link).hostname:
            continue
        if title.endswith(" - " + source):
            title = title[: -(len(source) + 3)].strip()
        category = match_topic(title)
        if not category:
            continue

        raw_date = item.findtext("pubDate", "")
        try:
            if topic == "electimes":
                published = datetime.strptime(raw_date, "%Y-%m-%d %H:%M:%S").replace(tzinfo=KST)
            else:
                published = parsedate_to_datetime(raw_date)
                if published.tzinfo is None:
                    published = published.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError, OverflowError):
            continue
        if not now - timedelta(days=8) <= published <= now:
            continue

        articles.append({
            "title": title, "source": source, "url": link,
            "published": published.astimezone(KST).isoformat(), "topic": category,
        })
    return sorted(articles, key=lambda article: article["published"], reverse=True)


def collect():
    now = datetime.now(KST).replace(microsecond=0)
    previous = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {"articles": []}
    found, failures = [], []
    # 피드 결과를 설정 순서로 합쳐 동일 제목이면 언론사 직접 링크를 먼저 사용합니다.
    with ThreadPoolExecutor(max_workers=len(FEEDS)) as pool:
        requests = [pool.submit(read_feed, feed, now) for feed in FEEDS]
        for (name, _), request in zip(FEEDS, requests):
            try:
                articles = request.result()
                print(f"{name}: {len(articles)}건 확인")
                found.extend(articles)
            except (OSError, ValueError, ElementTree.ParseError) as error:
                failures.append(name)
                print(f"{name}: 수집 실패 ({error})", file=sys.stderr)
    if len(failures) == len(FEEDS):
        raise SystemExit("모든 피드 수집 실패. 이전 데이터를 유지합니다.")

    seen_titles, seen_links, merged = set(), set(), []
    cutoff = now - timedelta(weeks=12)
    for article in found + previous["articles"]:
        key = title_key(article["title"])
        if key in seen_titles or article["url"] in seen_links:
            continue
        if datetime.fromisoformat(article["published"]) < cutoff:
            continue
        seen_titles.add(key)
        seen_links.add(article["url"])
        merged.append(article)
    merged.sort(key=lambda article: article["published"], reverse=True)

    result = {"updated": now.isoformat(), "feeds": len(FEEDS) - len(failures), "totalFeeds": len(FEEDS), "articles": merged}
    temporary = OUTPUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(OUTPUT)
    print(f"최근 12주 기사 {len(merged)}건 저장")


if __name__ == "__main__":
    collect()
