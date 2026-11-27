from fastapi import APIRouter, Depends
from fastapi.responses import Response

from app.deps import get_current_user
from app.models.user import User
from app.services.pdf import render_sample_pdf

router = APIRouter(prefix="/api/pdf", tags=["pdf"])


@router.get("/sample")
def sample_pdf(_user: User = Depends(get_current_user)):
    pdf_bytes = render_sample_pdf()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="sample-resume.pdf"'},
    )
