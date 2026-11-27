from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models.user import User
from app.schemas.settings import LlmSettingsResponse, LlmSettingsTestRequest, LlmSettingsUpdate
from app.services.llm import test_llm_connection
from app.services.llm_settings import delete_llm_settings, get_llm_settings_response, upsert_llm_settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/llm", response_model=LlmSettingsResponse)
def get_llm_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_llm_settings_response(db, user.id)


@router.put("/llm", response_model=LlmSettingsResponse)
def update_llm_settings(
    body: LlmSettingsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return upsert_llm_settings(db, user.id, body)


@router.delete("/llm", response_model=LlmSettingsResponse)
def reset_llm_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return delete_llm_settings(db, user.id)


@router.post("/llm/test")
def test_llm_settings(
    body: LlmSettingsTestRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        model = test_llm_connection(db, user.id, body)
        return {"ok": True, "model": model, "message": "اتصال به مدل با موفقیت برقرار شد."}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"اتصال به سرویس مدل ناموفق بود: {exc}",
        ) from exc
