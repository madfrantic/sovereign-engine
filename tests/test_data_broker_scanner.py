import asyncio

import data_broker_scanner


def test_normalize_result_preserves_tri_state_and_contact_metadata():
    result = data_broker_scanner.normalize_result({
        "broker": "Example Broker",
        "verdict": "RECORD_FOUND",
        "record_urls": ["https://example.test/record/1"],
        "http_status": 200,
        "response_time_ms": 12.5,
        "compliance_email": "privacy@example.test",
        "contact_verified": True,
    })

    assert result["platform"] == "Example Broker"
    assert result["url"].endswith("/record/1")
    assert result["exists"] is True
    assert result["metadata"]["contact_verified"] is True


def test_manual_broker_result_is_not_false_negative():
    result = data_broker_scanner.normalize_result({
        "broker": "Blocked Broker",
        "verdict": "MANUAL_CHECK",
        "search_url": "https://example.test/search",
    })

    assert result["exists"] is None
    assert result["metadata"]["verdict"] == "MANUAL_CHECK"


def test_async_scanner_normalizes_injected_probe():
    async def probe(subject, brokers=None, **kwargs):
        return [{"broker": "Example", "verdict": "NO_RECORD", "search_url": "https://example.test"}]

    results = asyncio.run(data_broker_scanner.BrokerScanner(probe).scan({"name": "Jane Doe"}))

    assert results[0]["exists"] is False
    assert results[0]["platform"] == "Example"


