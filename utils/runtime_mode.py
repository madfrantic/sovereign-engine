"""
Which build is this -- the local production utility, or the hosted demo?

Sovereign Engine ships in two shapes from one codebase. Locally it's the real
tool: everything persists to data/sovereign_engine_tracker.db, browser automation drives a
real Chrome, and scans hit real platforms. Hosted (a class demo, a
container on someone else's server) none of that is safe -- a shared
server has no business holding one visitor's PII where the next visitor
can reach it, headed Chrome can't launch in a container at all, and a
live scan would send the audience's handles out from one shared IP that
gets rate-limited for the trouble.

Streamlit Community Cloud always uses isolated demo storage. Other
installations can opt in via SOVEREIGN_ENGINE_DEMO_MODE in the environment
or Streamlit secrets. Browser settings never select the storage policy.

Why per-session temp files rather than the ":memory:" the obvious
implementation reaches for: every store module opens a fresh
sqlite3.connect() per operation, and each connection to ":memory:" gets
its own private empty database. Writes appear to succeed and then vanish
-- verified, not assumed. A process-wide shared in-memory database would
fix the vanishing but leak records between visitors, which is worse than
the bug. A uniquely-named temp file per Streamlit session gets real
isolation, survives the sequential connections the stores actually make,
and needs no changes to the stores themselves -- they already take
db_path as an argument.
"""
import os
import tempfile
import uuid
from pathlib import Path

import config

DEMO_ENV_VAR = "SOVEREIGN_ENGINE_DEMO_MODE"
DEPLOYMENT_ENV_VAR = "DEPLOYMENT_ENV"
_TRUTHY = {"1", "true", "yes", "on"}

SESSION_DB_PREFIX = "np_session_"

# --- manual runtime override -----------------------------------------
# A presenter demoing the app needs to show how the UI adapts between the
# desktop build and the restricted cloud build without restarting the
# process under a different environment variable. The override below is
# that switch, and it is deliberately narrow: it steers only which
# *deployment shape* the UI describes (desktop vs cloud). It cannot turn
# demo mode on or off, because demo mode decides where PII is written and
# whether a shared host runs a real scan -- neither of which should ever
# be reachable from a widget in a visitor's browser.
OVERRIDE_AUTO = "auto"
OVERRIDE_DESKTOP = "desktop"
OVERRIDE_CLOUD = "cloud"

_VALID_OVERRIDES = {OVERRIDE_AUTO, OVERRIDE_DESKTOP, OVERRIDE_CLOUD}
_OVERRIDE_STATE_KEY = "runtime_override"
_EXPLICIT_STATE_KEY = "runtime_override_explicit"
_fallback_override = OVERRIDE_AUTO
_fallback_explicit = False

# --- the shape a fresh session opens in -------------------------------
# The desktop build is a separate install: it needs a local Python, a
# local Chrome for Playwright to drive, and a writable data/ directory.
# A browser arriving at this app has none of that guaranteed, so the
# honest opening position is the online build -- passive recon that works
# everywhere -- with desktop offered as a deliberate switch rather than an
# assumption. Auto-detection stays exactly as it was and is what the
# "Auto-detect" option hands control back to; this only decides which
# option a session that has chosen nothing yet starts on.
STARTUP_DEFAULT_OVERRIDE = OVERRIDE_CLOUD
_STARTUP_APPLIED_KEY = "_runtime_startup_default_applied"


def get_runtime_override() -> str:
    """Retrieve runtime override from session state, defaulting to auto."""
    import streamlit as st
    if hasattr(st, "session_state") and _OVERRIDE_STATE_KEY in st.session_state:
        return st.session_state[_OVERRIDE_STATE_KEY]
    return _fallback_override


def override_is_explicit() -> bool:
    """True when the current override came from someone picking it.

    The startup default (see apply_startup_default) also writes an
    override, and the badge must not describe that as "manually forced" --
    nobody forced anything, the session simply has not been switched off
    the shape it opened in.
    """
    import streamlit as st
    if hasattr(st, "session_state") and _EXPLICIT_STATE_KEY in st.session_state:
        return bool(st.session_state[_EXPLICIT_STATE_KEY])
    return _fallback_explicit


def set_runtime_override(mode: str, explicit: bool = True) -> None:
    """Set manual runtime override.

    `explicit=False` is for the startup default only -- it steers the same
    switch without claiming a human threw it.
    """
    global _fallback_override, _fallback_explicit
    import streamlit as st
    normalized = (mode or OVERRIDE_AUTO).strip().lower()
    if normalized not in _VALID_OVERRIDES:
        normalized = OVERRIDE_AUTO
    marked = bool(explicit) and normalized != OVERRIDE_AUTO
    if hasattr(st, "session_state"):
        st.session_state[_OVERRIDE_STATE_KEY] = normalized
        st.session_state[_EXPLICIT_STATE_KEY] = marked
    else:
        _fallback_override = normalized
        _fallback_explicit = marked


def apply_startup_default() -> str:
    """Open a new session on the online build. Returns the active override.

    Runs once per Streamlit session (and once per process without a
    runtime), so it seeds the opening position and then never fights the
    user's own choice on later reruns -- including a deliberate return to
    "Auto-detect", which must stay auto rather than being reset to cloud
    on the next widget interaction.

    Deliberately does not touch demo mode or any feature gate; like every
    other override it steers only the deployment shape the UI describes.
    """
    state = _session_state()
    if state is not None:
        if state.get(_STARTUP_APPLIED_KEY):
            return get_runtime_override()
        state[_STARTUP_APPLIED_KEY] = True
    else:
        global _startup_default_applied
        if _startup_default_applied:
            return get_runtime_override()
        _startup_default_applied = True
    set_runtime_override(STARTUP_DEFAULT_OVERRIDE, explicit=False)
    return get_runtime_override()


_startup_default_applied = False


def reset_startup_default() -> None:
    """Forget that the startup default ran. Only tests need this."""
    global _startup_default_applied
    _startup_default_applied = False
    state = _session_state()
    if state is not None:
        state.pop(_STARTUP_APPLIED_KEY, None)


def reset_runtime_override() -> None:
    """Reset override to automatic detection."""
    global _fallback_override, _fallback_explicit
    _fallback_override = OVERRIDE_AUTO
    _fallback_explicit = False
    import streamlit as st
    if hasattr(st, "session_state"):
        for key in (_OVERRIDE_STATE_KEY, _EXPLICIT_STATE_KEY):
            if key in st.session_state:
                del st.session_state[key]

def _secret(name: str) -> str | None:
    """Read a key from st.secrets, or None if there are no secrets at all.

    Accessing st.secrets with no secrets.toml present raises rather than
    returning empty, and importing streamlit is not free, so both are kept
    behind this helper and failure is treated as "not set".
    """
    try:
        import streamlit as st

        value = st.secrets.get(name)
    except Exception:
        return None
    return None if value is None else str(value)


# Community Cloud checks out this application under /mount/src.
# Use the server's source location, never a visitor-controlled Host header.
_COMMUNITY_CLOUD = Path(__file__).resolve().is_relative_to("/mount/src")


def is_demo_mode() -> bool:
    """Require isolated demo storage on shared Streamlit deployments."""
    if _COMMUNITY_CLOUD or "STREAMLIT_SHARING_MODE" in os.environ:
        return True

    raw = os.getenv(DEMO_ENV_VAR)
    if raw is None:
        raw = _secret(DEMO_ENV_VAR)
    return (raw or "false").strip().lower() in _TRUTHY

def is_cloud_deployment() -> bool:
    """Check if running in cloud/restricted mode, respecting manual override."""
    override = get_runtime_override()
    if override == OVERRIDE_DESKTOP:
        return False
    if override == OVERRIDE_CLOUD:
        return True
        
    # Automatic fallback detection
    if os.getenv("DEPLOYMENT_ENV", "").lower() in ("cloud", "web", "production"):
        return True
    if os.getenv("STREAMLIT_SHARING_MODE") is not None:
        return True
    return False


def is_local_mode() -> bool:
    """True when running locally on the user's machine."""
    return not is_cloud_deployment() and not is_demo_mode()


def _session_state():
    """Streamlit's session_state, or None when running outside a script
    run (pytest, a headless export job). Importing streamlit is cheap and
    already a hard dependency; what isn't safe is assuming a runtime
    exists, so callers get None and fall back."""
    try:
        import streamlit as st

        _ = st.session_state  # raises if there's no script run context
        return st.session_state
    except Exception:
        return None


def _restrict_private_path(path: str, *, directory: bool = False) -> str:
    """Keep demo-session files readable only by this process owner."""
    target = Path(path)
    try:
        if directory:
            target.mkdir(parents=True, exist_ok=True)
            target.chmod(0o700)
        else:
            if not target.exists():
                target.touch(mode=0o600)
            target.chmod(0o600)
    except OSError:
        pass
    return path


def new_session_db_path() -> str:
    """A fresh, uniquely-named temp database path. Public so tests can
    exercise the demo path without a Streamlit runtime."""
    name = f"{SESSION_DB_PREFIX}{uuid.uuid4().hex[:8]}.db"
    return _restrict_private_path(str(Path(tempfile.gettempdir()) / name))


def active_case():
    state = _session_state()
    return state.get("_active_case") if state is not None and not is_demo_mode() else None


def _local_path(default, filename):
    case = active_case()
    if not case:
        return default
    import readiness_store
    root = readiness_store.case_dir(case)
    if root.is_symlink() or not (root / "vault.db").is_file() or (root / filename).is_symlink():
        raise ValueError("Case storage unavailable")
    return str(root / filename)


def db_path() -> str:
    """The SQLite file every store should read and write for this
    request.

    Local mode uses the selected vault or installation database. All four of config's
    *_DB_PATH names point at that same file by design (tracker, exposure,
    profile and discovered accounts are tables, not separate databases),
    so one accessor covers every call site.

    Demo mode returns a per-visitor temp file, created once per Streamlit
    session and remembered in session_state. Without a session (tests,
    scripts) each call would otherwise hand back a different empty
    database, so the path is cached on the module instead -- correct for
    a single-threaded script, and never reached by the multi-visitor
    server path.
    """
    if not is_demo_mode():
        return _local_path(config.TRACKER_DB_PATH, "vault.db")

    state = _session_state()
    if state is not None:
        if "session_db_path" not in state:
            state["session_db_path"] = new_session_db_path()
        return state["session_db_path"]

    global _fallback_db_path
    if _fallback_db_path is None:
        _fallback_db_path = new_session_db_path()
    return _fallback_db_path


_fallback_db_path = None


def reset_fallback_db_path() -> None:
    """Drop the no-runtime cache. Only tests need this."""
    global _fallback_db_path
    _fallback_db_path = None


def _session_store_stem() -> str:
    """Shared stem for this demo session's tracker, queue, and evidence."""
    return Path(db_path()).stem


def review_queue_path() -> str:
    """SQLite file for outstanding human work.

    Local mode keeps the durable install-wide queue. Demo mode derives a
    per-session file from the same stem as `db_path()`, so two hosted
    visitors cannot read each other's CAPTCHA notes.
    """
    if not is_demo_mode():
        return _local_path(config.REVIEW_QUEUE_DB_PATH, "review_queue.db")
    return _restrict_private_path(
        str(Path(tempfile.gettempdir()) / f"{_session_store_stem()}_review.db"))


def evidence_dir() -> str:
    """Directory for hashed evidence screenshots.

    Local mode keeps `data/evidence`. Demo mode uses a per-session folder
    beside the session database so screenshots cannot leak across visitors.
    """
    if not is_demo_mode():
        return _local_path(config.EVIDENCE_DIR, "evidence")
    return _restrict_private_path(
        str(Path(tempfile.gettempdir()) / f"{_session_store_stem()}_evidence"),
        directory=True)


# --- feature gates ----------------------------------------------------
# Each of these is a thing that is genuinely unsafe or broken on a shared
# host, rather than merely different. Kept here so the reason lives in one
# place and the components just ask.

def browser_automation_enabled() -> bool:
    """Spokeo's auto-search launches a headed Chrome via Playwright. In a
    container there's no display to launch it into, so demo mode shows the
    sequence as a narrated preview instead of failing mid-presentation."""
    return not is_demo_mode()


def live_scanning_enabled() -> bool:
    """A real footprint scan sends ~50 outbound requests. From a shared
    demo host that's one IP scanning on behalf of strangers -- rate-limited
    quickly, and it puts an audience member's handle on the wire. Demo mode
    serves canned matches instead."""
    return not is_demo_mode()


def persistent_storage_enabled() -> bool:
    """Whether writes survive past this session. Drives the UI copy that
    tells a demo visitor their data disappears when they close the tab."""
    return not is_demo_mode()


def facial_recognition_enabled() -> bool:
    """Biometric face matching is off on the hosted build regardless of
    whether the DeepFace dependency happens to be installed there. A face
    photo is a more sensitive category of PII than anything else this app
    touches, and a shared demo host processing one visitor's uploaded face
    -- even transiently, even without persisting it -- is a risk this app
    takes nowhere else. Local mode is a single person's own machine
    running against their own photo; that consent boundary doesn't exist
    on a hosted container."""
    return not is_demo_mode()


def mode_badge() -> tuple[str, str]:
    """(label, help text) for the sidebar indicator."""
    # Demo mode is checked first and is never overridable: when it's on,
    # the feature gates really are off, so claiming desktop capability
    # here would be a lie the rest of the app then contradicts.
    if is_demo_mode():
        return (
            "🟡 Demo sandbox mode",
            "Records live in a per-session temporary file on this host and are "
            "not shared with other visitors. They are not guaranteed to vanish "
            "the instant the tab closes. Browser automation and live scanning "
            "are disabled on the hosted build.",
        )

    suffix = " (manually forced — not auto-detected)" if override_is_explicit() else ""
    if is_cloud_deployment():
        return (
            "☁️ WEB / CLOUD RUNTIME",
            "Passive OSINT enabled (Gravatar, PGP, CertSpotter). Heavy network sweeps "
            "disabled to prevent IP limits." + suffix,
        )
    return (
        "🖥️ DESKTOP RUNTIME",
        "Full active sweeps enabled (700+ site username checks, deep socket scans, "
        "local export packaging)." + suffix,
    )


def get_capabilities_matrix() -> dict:
    """Return a capabilities matrix showing which features are enabled/disabled."""
    if is_cloud_deployment():
        return {
            "🟢 Enabled": [
                "Gravatar/Libravatar lookup",
                "PGP key server search",
                "SSL certificate enumeration",
                "SEC filings search",
                "FEC campaign contributions",
                "Court docket lookup",
                "Data broker identification",
            ],
            "🔴 Disabled": [
                "Full username sweep (700+ sites)",
                "WhatsMyName active scanning",
                "Spokeo auto-search (browser)",
                "Biometric face matching",
                "Email notification checks",
            ],
        }
    elif is_demo_mode():
        return {
            "🟢 Enabled": [
                "Mock OSINT results (instant)",
                "Profile entry & storage",
                "Statutory letter generation",
                "Session-only data export",
            ],
            "🔴 Disabled": [
                "Live scanning",
                "Browser automation",
                "Persistent storage",
                "Biometric matching",
            ],
        }
    else:
        return {
            "🟢 Fully Enabled": [
                "Full username sweep (700+ sites)",
                "WhatsMyName active scanning",
                "Spokeo auto-search (browser)",
                "Gravatar/Libravatar lookup",
                "PGP key server search",
                "SSL certificate enumeration",
                "SEC filings search",
                "FEC campaign contributions",
                "Court docket lookup",
                "Biometric face matching",
                "Persistent local storage (SQLite)",
                "Email notification checks",
            ],
            "ℹ️ Notes": [
                "Vault and case records are stored on this machine",
                "Scans you run send the username, email or domain to outside sites",
                "Exports are created only when you ask, and go where you save or share them",
                "Can handle 700+ concurrent requests",
                "Supports desktop browser automation",
            ],
        }
