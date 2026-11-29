from types import SimpleNamespace

from backend.app.services.conversation_screenshot import ConversationScreenshotService


def extraction(messages):
    return SimpleNamespace(
        status="success",
        messages=[SimpleNamespace(index=index, sender="Person A", text=text, urls=[]) for index, text in enumerate(messages)],
        indicators=[],
        limitations=[],
    )


def test_service_analyzes_three_unique_safe_urls_and_marks_later_urls_skipped():
    calls = []

    def website_analyze(url):
        calls.append(url)
        return {"snapshot": {"final_url": url}, "fusion": {"category": "caution"}}

    report = ConversationScreenshotService(website_analyze=website_analyze).analyze(
        extraction([
            "First https://example.com/ and https://example.org/?a=1",
            "Duplicate https://example.com/ and fourth https://example.net/",
            "Fifth https://iana.org/",
        ])
    )

    assert calls == ["https://example.com/", "https://example.org/?a=1", "https://example.net/"]
    assert [item["status"] for item in report["detected_urls"]] == ["analyzed", "analyzed", "analyzed", "skipped"]
    assert report["detected_urls"][3]["reason"] == "Maximum 3 URLs per image"
    assert report["detected_urls"][0]["message_indexes"] == [0, 1]
    assert len(report["website_investigations"]) == 3


def test_service_rejects_unsafe_urls_without_calling_website_analysis():
    calls = []
    report = ConversationScreenshotService(website_analyze=lambda url: calls.append(url)).analyze(
        extraction([
            "http://127.0.0.1/admin https://user:pass@example.com/login not-a-url",
            "https://example.com/",
        ])
    )

    assert calls == ["https://example.com/"]
    statuses = {item["url"]: item["status"] for item in report["detected_urls"]}
    assert statuses["http://127.0.0.1/admin"] == "invalid"
    assert statuses["https://user:pass@example.com/login"] == "invalid"
    assert statuses["https://example.com/"] == "analyzed"


def test_service_preserves_message_findings_and_isolates_website_failures():
    def website_analyze(url):
        if "bad.example" in url:
            raise RuntimeError("provider details must not escape")
        return {"snapshot": {"final_url": url}}

    report = ConversationScreenshotService(website_analyze=website_analyze).analyze(
        extraction(["Pay a verification fee at https://bad.example/", "Try https://example.com/"])
    )

    assert report["messages"][0]["findings"]
    assert report["detected_urls"][0]["status"] == "error"
    assert report["detected_urls"][0]["reason"] == "Website analysis unavailable"
    assert report["website_investigations"][0]["url"] == "https://example.com/"
    assert "provider details" not in str(report)


def test_service_extracts_https_url_from_message_text_when_gemini_declares_none():
    calls = []
    report = ConversationScreenshotService(
        website_analyze=lambda url: calls.append(url) or {"fusion": {"category": "no_known_signal_found", "score": 0}}
    ).analyze(extraction(["Bạn có thể truy cập vào đây nhé: https://choigamedonclub.vip/"]))

    assert calls == ["https://choigamedonclub.vip/"]
    assert report["detected_urls"][0]["url"] == "https://choigamedonclub.vip/"
    assert report["detected_urls"][0]["status"] == "analyzed"


def test_service_adds_high_caution_assessment_for_unsolicited_gambling_login_link():
    extraction_result = SimpleNamespace(
        status="success",
        messages=[SimpleNamespace(index=0, sender="Person A", text="Visit https://example.com/", urls=[])],
        indicators=[
            SimpleNamespace(category="unsolicited_link", description="Unsolicited link", confidence=0.85, message_indexes=[0]),
            SimpleNamespace(category="social_engineering_lure", description="Click lure", confidence=0.8, message_indexes=[0]),
        ],
        limitations=[],
    )

    report = ConversationScreenshotService(
        website_analyze=lambda url: {
            "fusion": {"category": "caution", "score": 16},
            "visual": {
                "status": "success",
                "site_type": "gambling",
                "sensitive_data_requested": ["username", "password"],
            },
        }
    ).analyze(extraction_result)

    assert report["overall_assessment"] == "high_caution"
    assert "credentials" in report["action_warning"].lower()
    assert report["website_investigations"][0]["overall_assessment"] == "high_caution"


def test_service_normalizes_human_readable_indicator_categories_for_assessment():
    extraction_result = SimpleNamespace(
        status="success",
        messages=[SimpleNamespace(index=0, sender="Person A", text="Visit https://example.com/", urls=[])],
        indicators=[
            SimpleNamespace(category="Social Engineering", description="Click lure", confidence=0.8, message_indexes=[0]),
            SimpleNamespace(category="Suspicious Link", description="Suspicious domain", confidence=0.88, message_indexes=[0]),
        ],
        limitations=[],
    )

    report = ConversationScreenshotService(
        website_analyze=lambda url: {
            "fusion": {"category": "caution", "score": 16},
            "visual": {"status": "success", "site_type": "gambling", "sensitive_data_requested": ["username", "password"]},
        }
    ).analyze(extraction_result)

    assert report["overall_assessment"] == "high_caution"
    assert report["website_investigations"][0]["overall_assessment"] == "high_caution"


def test_service_marks_sensitive_site_categories_high_caution_with_credentials_and_suspicious_link():
    for site_type in ("banking", "crypto", "government", "email"):
        extraction_result = SimpleNamespace(
            status="success",
            messages=[SimpleNamespace(index=0, sender="Person A", text="Visit https://example.com/", urls=[])],
            indicators=[SimpleNamespace(category="Suspicious Link", description="Suspicious link", confidence=0.9, message_indexes=[0])],
            limitations=[],
        )
        report = ConversationScreenshotService(
            website_analyze=lambda url, category=site_type: {
                "fusion": {"category": "caution", "score": 16},
                "visual": {"status": "success", "site_type": category, "sensitive_data_requested": ["password"]},
            }
        ).analyze(extraction_result)

        assert report["overall_assessment"] == "high_caution"


def test_service_does_not_analyze_when_extraction_is_degraded():
    calls = []
    degraded = extraction(["https://example.com/"])
    degraded.status = "unavailable"

    report = ConversationScreenshotService(website_analyze=lambda url: calls.append(url)).analyze(degraded)

    assert calls == []
    assert report["status"] == "degraded"
    assert report["website_investigations"] == []
