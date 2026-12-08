import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

WATCHLIST_PATH = Path("watchlist.json")
STATE_PATH = Path("state/last_seen.json")
ONESIGNAL_ENDPOINT = "https://api.onesignal.com/notifications"

SOURCES = {
    "EdFringe": "https://www.edfringe.com",
    "Pleasance": "https://www.pleasance.co.uk",
    "Monkey Barrel": "https://www.monkeybarrelcomedy.com",
    "Underbelly": "https://www.underbellyedinburgh.co.uk",
    "Assembly": "https://www.assemblyfestival.com",
    "Summerhall": "https://www.summerhall.co.uk",
    "Traverse": "https://www.traverse.co.uk",
}


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def extract_search_phrases(title: str) -> list[str]:
    """Return specific phrases from a watchlist title to look for on box office pages."""
    cleaned = normalize_text(title)
    parts = [p.strip() for p in re.split(r"[/|–—-]+", cleaned) if p.strip()]
    phrases = [cleaned] if len(cleaned) >= 5 else []
    for part in parts:
        # Ignore overly generic single words like "previews" or "headliners"
        if len(part.split()) >= 2 and len(part) >= 8:
            phrases.append(part)
    # Deduplicate while preserving order
    return list(dict.fromkeys(phrases))


def venue_matches_source(show_venue: str, source_name: str) -> bool:
    if not show_venue:
        return True
    sv = show_venue.lower()
    sn = source_name.lower()
    return sn in sv or sv in sn or sn == "edfringe"


def find_watchlist_matches(html_text: str, source_name: str, shows: list[dict]) -> list[str]:
    """Check whether any watchlist show titles appear on a 2027-mentioning page."""
    normalized_html = normalize_text(html_text)
    if "2027" not in normalized_html:
        return []

    matches: list[str] = []
    for show in shows:
        title = str(show.get("title", "")).strip()
        venue = str(show.get("venue", "")).strip()
        if not title or not venue_matches_source(venue, source_name):
            continue
        phrases = extract_search_phrases(title)
        if any(phrase in normalized_html for phrase in phrases):
            matches.append(title)
    return matches


def send_onesignal_notification(title: str, message: str, url: str) -> bool:
    """Send a Web Push notification via OneSignal REST API."""
    app_id = os.environ.get("ONESIGNAL_APP_ID", "").strip()
    api_key = os.environ.get("ONESIGNAL_REST_API_KEY", "").strip()

    if not app_id or not api_key:
        print(f"  [OneSignal] Skipped push (ONESIGNAL_APP_ID / ONESIGNAL_REST_API_KEY not set): {title}")
        return False

    payload = {
        "app_id": app_id,
        "included_segments": ["Total Subscriptions"],
        "headings": {"en": title},
        "contents": {"en": message},
        "url": url,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        ONESIGNAL_ENDPOINT,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Key {api_key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            print(f"  [OneSignal] Push sent (HTTP {resp.status}): {title} | {body[:160]}")
            return True
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        print(f"  [OneSignal] HTTP Error {e.code}: {err_body[:200]}")
        return False
    except Exception as e:
        print(f"  [OneSignal] Failed to send push: {e}")
        return False


def main() -> None:
    watchlist = json.loads(WATCHLIST_PATH.read_text(encoding="utf-8")) if WATCHLIST_PATH.exists() else {}
    state = json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {}
    shows = watchlist.get("shows", [])

    now_iso = datetime.now(timezone.utc).isoformat()
    print(f"[{now_iso}] Loaded {len(shows)} tracked items.")

    alerts_triggered = 0

    for name, url in SOURCES.items():
        prev = state.get(name, {}) if isinstance(state.get(name), dict) else {}
        prev_mentions_2027 = bool(prev.get("mentions_2027", False))
        prev_matches = set(prev.get("matched_shows", []))

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
                has_2027 = "2027" in html.lower()
                matched_shows = find_watchlist_matches(html, name, shows)

                print(
                    f"- {name}: HTTP {resp.status} | Mentions 2027: {has_2027}"
                    + (f" | Matches: {matched_shows}" if matched_shows else "")
                )

                newly_mentions_2027 = has_2027 and not prev_mentions_2027
                new_matches = [m for m in matched_shows if m not in prev_matches]

                if newly_mentions_2027 or new_matches:
                    alerts_triggered += 1
                    if new_matches and newly_mentions_2027:
                        push_title = f"Fringe 2027 Alert: {name} Live + Watchlist Match!"
                        push_msg = f"{name} now lists 2027 info and matched: {', '.join(new_matches)}."
                    elif new_matches:
                        push_title = f"Fringe 2027 Watchlist Match on {name}!"
                        push_msg = f"Newly detected on {name}: {', '.join(new_matches)}."
                    else:
                        push_title = f"Fringe 2027 Update: {name} Mentions 2027!"
                        push_msg = f"{name} now mentions 2027 on its official site. Check for early ticket releases."

                    print(f"  [ALERT] {push_title} -> {push_msg}")
                    send_onesignal_notification(push_title, push_msg, url)

                updated_entry = {
                    **prev,
                    "url": url,
                    "http_status": resp.status,
                    "last_checked": datetime.now(timezone.utc).isoformat(),
                    "mentions_2027": has_2027,
                    "matched_shows": sorted(set(matched_shows)),
                }
                if newly_mentions_2027 or new_matches:
                    updated_entry["last_alerted"] = datetime.now(timezone.utc).isoformat()
                state[name] = updated_entry

        except Exception as e:
            print(f"- {name}: Error ({e})")

    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(f"Scan complete. New alerts triggered: {alerts_triggered}.")


if __name__ == "__main__":
    main()
