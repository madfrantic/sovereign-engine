"""Copy invariants shared by operator releases, independent of offer or seller."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONSUMER = ("site/index.html", "docs/GTM_LAUNCH_DRAFT.md")
DISCLOSURES = ("docs/PRIVACY_NOTE.md", "docs/SAFETY_BOUNDARIES.md")
TERMS = "docs/TERMS_DRAFT.md"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_launch_materials_exclude_private_location():
    paths = [ROOT / "README.md", *ROOT.glob("docs/**/*.md"), *ROOT.glob("site/**/*.html")]
    for path in paths:
        assert not re.search(r"11104|sunnyside", path.read_text(encoding="utf-8"), re.I), path


def test_consumer_copy_excludes_clinic_pitch():
    for path in CONSUMER:
        match = re.search(r"\b(clinics?|caseworkers?|legal[ -]aid|re[ -]?entry|clean[ -]slate|CPL\s+§?\s*160\.57)\b",
                          read(path), re.I)
        assert not match, f"{path}: {match.group()}"


def test_encryption_claims_identify_scope():
    copy = [(path, read(path)) for path in (*CONSUMER, *DISCLOSURES, TERMS)]
    for path in ("components/dashboard.py", "pages/1_Vault.py", "components/vault_gate.py"):
        # Parse UI strings so a line break between Python literals cannot hide a claim.
        copy.extend((path, node.value) for node in ast.walk(ast.parse(read(path)))
                    if isinstance(node, ast.Constant) and isinstance(node.value, str))
    for path, text in copy:
        for clause in re.split(r"[.!?;]", " ".join(text.split())):
            if re.search(r"\bencrypted at rest\b", clause, re.I):
                assert re.search(
                    r"\b(only|selected|certain|some)\b[^,;]*\b(fields?|identifiers?)\b|"
                    r"\b(name|email|phone|ZIP code)s?\s+(?:is|are) encrypted at rest|"
                    r"\bnot (?:all |fully )?encrypted at rest\b", clause, re.I
                ), f"{path}: unqualified encryption claim: {clause.strip()}"


def test_terms_notice_address():
    notice_lines = [line for line in read(TERMS).splitlines() if "notice address" in line.lower()]
    assert any("244 5th Ave #C273, New York, NY 10001" in line for line in notice_lines)


def test_site_works_as_a_web_root():
    site = (ROOT / "site").resolve()
    for link in re.findall(r'(?:href|src)="([^"#]+)"', read("site/index.html")):
        if not re.match(r"https?://", link):
            target = (site / link).resolve()
            assert target.is_relative_to(site) and target.is_file(), link
    # The site ships its own copy of the deck, so keep the two in step.
    deck = "Sovereign_Engine_Deck.pdf"
    assert (site / deck).read_bytes() == (ROOT / "docs/deck" / deck).read_bytes()


def test_published_docs_have_no_domain_placeholders():
    for path in ("docs/QUICKSTART.md", "docs/PRIVACY_NOTE.md"):
        assert "[PRODUCT DOMAIN]" not in read(path), path
