"""Public branding for a white-label Team Hub: the name, colours and logos the web app shows.

Each business runs its own Team Hub, so these come from server settings (see config.py), not from the
database. Nothing here is secret: it is what anyone sees on the sign-in page.
"""

import base64
import logging

from fastapi import APIRouter, Response

from ..config import get_settings

router = APIRouter(prefix="/api/public", tags=["branding"])
log = logging.getLogger(__name__)

MAX_LOGO_BYTES = 300 * 1024
TYPES = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg"}


def _data_uri(path) -> str | None:
    """A configured logo as a data: URI (the web app's content policy allows data: images, so every
    deployment works without changing it). None when the file is missing, too large or not PNG/JPEG."""
    try:
        raw = path.read_bytes()
    except OSError:
        log.warning("brand logo %s cannot be read", path)
        return None
    if len(raw) > MAX_LOGO_BYTES:
        log.warning("brand logo %s is larger than %d bytes", path, MAX_LOGO_BYTES)
        return None
    kind = next((t for magic, t in TYPES.items() if raw.startswith(magic)), None)
    if not kind:
        log.warning("brand logo %s is not a PNG or JPEG", path)
        return None
    return f"data:{kind};base64,{base64.b64encode(raw).decode()}"


@router.get("/branding")
def branding(response: Response) -> dict:
    s = get_settings()
    response.headers["Cache-Control"] = "public, max-age=300"
    custom = s.brand_custom_logos
    return {
        "product_name": s.product_name,
        "company_name": s.company_name,
        "legal_name": s.company_legal_name,
        "support_email": s.support_email,
        "features": {
            "proposals": s.feature_proposals,
            "integrations": s.feature_integrations,
            "volunteer_tasks": s.feature_volunteer_tasks,
        },
        "colors": {"primary": s.brand_primary, "primary_hover": s.brand_primary_hover, "navy": s.brand_navy},
        # Null means "use the logos built into the app" (SaxsProjects), so the default answer stays small.
        "logo_full": _data_uri(s.logo_full_file) if custom and s.brand_logo_full_path else None,
        "logo_mark": _data_uri(s.logo_mark_file) if custom and s.brand_logo_mark_path else None,
    }
