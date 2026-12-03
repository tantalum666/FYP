"""Project public voice startup errors from a refused WebSocket upgrade.

Only the HTTP status and known error codes leave this module. A provider body
may echo credentials or private input.
"""

from websockets.exceptions import InvalidStatus

from .store import DomainError
from .openai_transport import rejection_reason


def failure_code(error, *, openai):
    if isinstance(error, DomainError):
        return error.code
    if not openai or not isinstance(error, InvalidStatus):
        return "VOICE_CONNECTION_FAILED"
    response = error.response
    code = rejection_reason(response.body)
    if code == "unsupported_country_region_territory":
        return "OPENAI_REGION_UNSUPPORTED"
    if code in ("insufficient_quota", "billing_hard_limit_reached"):
        return "VOICE_PROVIDER_QUOTA"
    return {
        400: "VOICE_CONFIGURATION_REJECTED",
        401: "VOICE_PROVIDER_AUTH",
        403: "VOICE_MODEL_ACCESS_DENIED",
        404: "VOICE_MODEL_ACCESS_DENIED",
        429: "VOICE_PROVIDER_RATE_LIMIT",
    }.get(response.status_code, "VOICE_CONNECTION_FAILED")
