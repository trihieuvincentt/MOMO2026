import os
from types import SimpleNamespace

from fastapi import APIRouter, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from backend.app.adapters.gemini_conversation import GeminiConversationExtractor
from backend.app.config import get_reputation_provider
from backend.app.services.conversation_screenshot import ConversationScreenshotService
from backend.app.services.ocr_service import validate_image_bytes
from backend.app.services.website_investigation import WebsiteInvestigationService
from backend.app.api.routes.websites import (
    get_website_investigation_service,
    website_concurrency_gate,
)

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def get_conversation_components():
    enabled = os.getenv("GEMINI_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    extractor = None
    if enabled and api_key:
        extractor = GeminiConversationExtractor(
            api_key,
            model_name=os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash",
        )

    def website_analyze(url: str) -> dict:
        service = get_website_investigation_service()
        return website_concurrency_gate.run(service.analyze, url)

    return extractor, ConversationScreenshotService(website_analyze=website_analyze)


@router.post("/analyze-screenshot")
async def analyze_conversation_screenshot(image: UploadFile = File(...)) -> dict:
    image_bytes = await image.read(MAX_UPLOAD_BYTES + 1)
    try:
        if len(image_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Image exceeds the maximum upload size")
        mime_type, _, _ = validate_image_bytes(image_bytes, max_bytes=MAX_UPLOAD_BYTES)
        declared_mime = (image.content_type or "").lower()
        if declared_mime not in {"image/png", "image/jpeg"} or declared_mime != mime_type:
            raise HTTPException(status_code=422, detail="Uploaded image media type does not match its content")
        extractor, service = get_conversation_components()
        if extractor is None:
            extraction = SimpleNamespace(
                messages=[],
                indicators=[],
                limitations=["Gemini conversation analysis is not enabled."],
                status="unavailable",
            )
        else:
            try:
                extraction = await run_in_threadpool(
                    extractor.extract,
                    image_bytes,
                    mime_type=mime_type,
                )
            except ValueError as exc:
                extraction = SimpleNamespace(
                    messages=[],
                    indicators=[],
                    limitations=["Conversation extraction returned an invalid structured response."],
                    status="degraded",
                )
        return await run_in_threadpool(service.analyze, extraction)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        if type(exc).__name__ == "GeminiProviderError":
            raise HTTPException(status_code=503, detail="Conversation analysis provider is unavailable") from exc
        raise HTTPException(status_code=503, detail="Conversation analysis could not be completed") from exc
    finally:
        await image.close()
