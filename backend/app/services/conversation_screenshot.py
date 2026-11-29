import re
from collections.abc import Callable
from urllib.parse import urlsplit

from backend.app.schemas.message import MessageScanRequest
from backend.app.services.message_scanner import analyze_message
from backend.app.services.url_scanner import parse_submitted_url

MAX_URLS_PER_SCREENSHOT = 3
_URL_CANDIDATE = re.compile(r"(?:(?:https?://)|(?:www\.))[^^\s<>\"']+", re.IGNORECASE)


class ConversationScreenshotService:
    def __init__(
        self,
        *,
        website_analyze: Callable[[str], dict] | None = None,
        message_analyze: Callable = analyze_message,
    ) -> None:
        self.website_analyze = website_analyze
        self.message_analyze = message_analyze

    def analyze(self, extraction) -> dict:
        messages = []
        candidates = []
        for message in sorted(extraction.messages, key=lambda item: item.index):
            scan = self.message_analyze(MessageScanRequest(text=message.text))
            serialized_findings = [finding.model_dump(mode="json") for finding in scan.findings]
            messages.append({
                "index": message.index,
                "sender": message.sender,
                "text": message.text,
                "findings": serialized_findings,
            })
            for raw_url in self._url_candidates(message.text, message.urls):
                candidates.append((raw_url, message.index))

        report = {
            "status": "success" if extraction.status == "success" else "degraded",
            "messages": messages,
            "indicators": [indicator.model_dump(mode="json") if hasattr(indicator, "model_dump") else vars(indicator) for indicator in extraction.indicators],
            "detected_urls": [],
            "website_investigations": [],
            "limitations": list(extraction.limitations),
            "provider_status": extraction.status,
        }
        if extraction.status != "success":
            report["limitations"].append("Conversation extraction was unavailable; linked URLs were not analyzed.")
            return report

        unique = {}
        for raw_url, message_index in candidates:
            try:
                raw_url = raw_url if raw_url.lower().startswith(("http://", "https://")) else f"https://{raw_url}"
                observation = parse_submitted_url(raw_url)
                if observation.is_local_or_private:
                    raise ValueError("unsafe target")
            except ValueError:
                report["detected_urls"].append({
                    "url": raw_url,
                    "message_indexes": [message_index],
                    "status": "invalid",
                    "reason": "URL was not safe to analyze",
                })
                continue
            entry = unique.setdefault(observation.normalized_url, {"url": observation.normalized_url, "message_indexes": []})
            if message_index not in entry["message_indexes"]:
                entry["message_indexes"].append(message_index)

        for index, entry in enumerate(unique.values()):
            if index >= MAX_URLS_PER_SCREENSHOT:
                report["detected_urls"].append({**entry, "status": "skipped", "reason": "Maximum 3 URLs per image"})
                continue
            if self.website_analyze is None:
                report["detected_urls"].append({**entry, "status": "error", "reason": "Website analysis unavailable"})
                continue
            try:
                result = self.website_analyze(entry["url"])
            except Exception:
                report["detected_urls"].append({**entry, "status": "error", "reason": "Website analysis unavailable"})
                continue
            result_status = str(result.get("status", "success")) if isinstance(result, dict) else "success"
            if result_status in {"unavailable", "error"}:
                report["detected_urls"].append({**entry, "status": result_status})
                report["website_investigations"].append({"url": entry["url"], "message_indexes": entry["message_indexes"], "status": result_status, "result": result})
            else:
                report["detected_urls"].append({**entry, "status": "analyzed"})
                report["website_investigations"].append({"url": entry["url"], "message_indexes": entry["message_indexes"], "status": "analyzed", "result": result})
        if len(unique) > MAX_URLS_PER_SCREENSHOT:
            report["limitations"].append("Some valid URLs were skipped because the maximum is 3 URLs per image.")
        return report

    @staticmethod
    def _url_candidates(text: str, declared_urls: list[str]) -> list[str]:
        values = list(declared_urls) + _URL_CANDIDATE.findall(text)
        result = []
        seen = set()
        for value in values:
            cleaned = value.rstrip(".,!?;:)]}")
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                result.append(cleaned)
        return result
