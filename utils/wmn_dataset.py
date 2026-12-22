"""Load operator-provided site definitions from disk."""
import json
from pathlib import Path
from applog import get_logger
_log = get_logger("site_dataset")
NSFW_CATEGORY = "xx NSFW xx"

# ~50 high-signal platforms for the default scan. Chosen for "accounts a
# person plausibly made and forgot", weighted toward social, gaming and
# developer platforms. Every entry verified present in wmn-data.json.
FAST_SCAN_SITES = (
    # social
    "Reddit", "X", "Instagram", "Facebook", "Pinterest", "TikTok", "tumblr",
    "Snapchat", "Telegram", "Quora",
    # gaming
    "Twitch", "Steam", "Roblox", "Xbox Gamertag", "Playstation Network",
    "Chess.com", "lichess.org",
    # coding / tech
    "GitHub (User)", "GitHub (Gists)", "GitLab", "StackOverflow", "CodePen",
    "Replit", "Kaggle", "Docker Hub (User)", "npm", "pypi", "Keybase",
    # media / creative
    "YouTube Channel", "SoundCloud", "Spotify", "Bandcamp", "Last.fm",
    "DeviantArt", "ArtStation", "Behance", "Dribbble", "Flickr", "Imgur",
    "Vimeo",
    # writing / commerce / misc
    "Medium", "Substack", "Patreon", "Etsy", "eBay", "Venmo", "about.me",
    "Strava", "Duolingo", "Hacker News", "WordPress.com (Public)",
)


def read_cache(cache_path: str) -> dict | None:
    """Parsed dataset from disk, or None if it's absent or unreadable.
    A corrupt cache is treated the same as a missing one -- the caller
    re-downloads rather than crashing a scan the user just started."""
    path = Path(cache_path)
    if not path.is_file():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        _log.warning("Unreadable WhatsMyName cache at %s: %s", cache_path, exc)
        return None


def ensure_dataset(cache_path, url=None, refresh=False, timeout=30):
    dataset = read_cache(cache_path)
    return (dataset, "cached") if dataset else ({"sites": []}, "empty")


def resolve_fast_sites(dataset: dict, names=FAST_SCAN_SITES) -> tuple[list, list]:
    """Split the curated fast list into (found_sites, missing_names).

    Returning the misses instead of swallowing them is the point: if
    upstream renames a platform, the fast scan silently shrinks, and the
    only way to notice is for something to say so.
    """
    by_name = {site["name"]: site for site in dataset.get("sites", [])}
    found = [by_name[name] for name in names if name in by_name]
    missing = [name for name in names if name not in by_name]
    if missing:
        _log.warning("Fast-scan sites not present in dataset: %s", ", ".join(missing))
    return found, missing


def select_sites(dataset: dict, deep: bool = True, include_nsfw: bool = False,
                 categories: list | None = None) -> list:
    """The site list a scan should actually run against.

    Deep (the full list) is the default. The curated fast subset stays
    available for anyone who wants a quick look, but a footprint tool
    whose default answer covers 7% of the platforms it knows about is
    reporting a floor as if it were a finding.

    NSFW stays excluded unless explicitly asked for: probing 39 adult
    sites with someone's real handle is not a surprise a compliance tool
    should spring on them, whatever the scan depth.
    """
    if not deep:
        sites, _ = resolve_fast_sites(dataset)
        return sites

    sites = list(dataset.get("sites", []))
    if not include_nsfw:
        sites = [s for s in sites if s.get("cat") != NSFW_CATEGORY]
    if categories:
        wanted = set(categories)
        sites = [s for s in sites if s.get("cat") in wanted]
        return sites
    return sites


def available_categories(dataset: dict, include_nsfw: bool = False) -> list:
    cats = {s.get("cat") for s in dataset.get("sites", []) if s.get("cat")}
    if not include_nsfw:
        cats.discard(NSFW_CATEGORY)
    return sorted(cats)


def attribution(dataset):
    return "Operator-supplied site definitions"
