from typing import Annotated

from fastapi import APIRouter, Path
from fastapi.responses import Response

from backend.services import logos as logo_service

router = APIRouter(prefix="/api/logos", tags=["logos"])

LOGO_HEADERS = {
    "Cache-Control": "public, max-age=604800",
    "Content-Security-Policy": "default-src 'none'",
    "X-Content-Type-Options": "nosniff",
}
MISSING_HEADERS = {"Cache-Control": "public, max-age=86400"}


@router.get("/{host}", response_class=Response, responses={404: {"description": "No logo for this website."}})
def company_logo(host: Annotated[str, Path(max_length=253)]) -> Response:
    logo = logo_service.find_logo(host)
    if logo is None:
        return Response(status_code=404, headers=MISSING_HEADERS)
    return Response(content=logo.content, media_type=logo.media_type, headers=LOGO_HEADERS)
