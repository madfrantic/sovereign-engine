"""Read the operator-owned local site registry."""
from __future__ import annotations
import json
import re
from pathlib import Path
from applog import get_logger
from wmn_dataset import NSFW_CATEGORY
_log = get_logger("site_registry")
SOURCE_WMN = "whatsmyname"
SOURCE_SHERLOCK = "sherlock"
SOURCE_MAIGRET = "maigret"

# Highest-trust first. Also the tie-break order in merge_sites().
SOURCE_PRECEDENCE = ("local", SOURCE_WMN, SOURCE_SHERLOCK, SOURCE_MAIGRET)

CHECK_STATUS = "status_code"
CHECK_MESSAGE = "message"
CHECK_RESPONSE_URL = "response_url"

REGISTRY_SCHEMA_VERSION = "1.0"

def attribution() -> str:
    return "Operator-supplied site definitions"


def ensure_registry(data_dir="data", refresh=False, timeout=60):
    path = Path(data_dir) / "sites-unified.json"
    if path.is_file():
        registry = json.loads(path.read_text())
        if not isinstance(registry.get("sites"), list):
            raise ValueError("Expected a sites list in the local registry")
        return registry, "cached"
    return {"sites": [], "sources": {}, "schema_version": REGISTRY_SCHEMA_VERSION}, "empty"


def handle_is_valid(site: dict, account: str) -> bool:
    """True when `account` can legally exist on this site.

    A site whose regex rejects the handle is not a miss -- it was never a
    candidate. Skipping it keeps the denominator honest: 40 real misses out
    of 40 real probes is a result, 40 misses out of 3000 sites that mostly
    could not have held the handle is noise dressed as a result.

    An unparseable regex is treated as "no constraint" rather than raising;
    a handful of upstream entries carry regexes that are valid in JavaScript
    but not in Python's `re`.
    """
    pattern = site.get("regex_check")
    if not pattern:
        return True
    try:
        return re.search(pattern, account) is not None
    except re.error:
        _log.debug("Unparseable regexCheck on %s: %r", site.get("name"), pattern)
        return True


def select_sites(registry: dict, include_nsfw: bool = True,
                 sources: tuple = SOURCE_PRECEDENCE,
                 categories: list | None = None,
                 account: str | None = None) -> list:
    """The site list a scan should run against.

    NSFW is INCLUDED by default. This is the maximum-coverage default and
    it is deliberate: an adult-platform account is the single most damaging
    kind of forgotten exposure, so a footprint sweep that silently skips
    that category reports a clean bill of health it did not actually earn.
    Omitting it is the surprise, not including it.

    The trade-off this accepts is that a sweep now probes adult platforms
    with the subject's real handle. That is the right default for a tool
    whose subject is its own operator, and callers scanning on someone
    else's behalf are expected to pass include_nsfw=False.

    The HTTP API does not inherit this default: api/main._select_sites
    always passes include_nsfw explicitly from ScanRequest.options, whose
    own default stays False, so a remote caller must still opt in.
    """
    # Operator-supplied local registries often omit `source`. Treat a missing
    # label as "local" so those rows stay in the default scan instead of
    # disappearing from select_sites().
    sites = [s for s in registry.get("sites", [])
             if (s.get("source") or "local") in sources]
    if not include_nsfw:
        sites = [s for s in sites if s.get("cat") != NSFW_CATEGORY]
    if categories:
        wanted = set(categories)
        sites = [s for s in sites if s.get("cat") in wanted or wanted & set(s.get("tags", []))]
    if account:
        sites = [s for s in sites if handle_is_valid(s, account)]
    return sites
