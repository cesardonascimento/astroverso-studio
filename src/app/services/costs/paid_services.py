from dataclasses import dataclass


@dataclass(frozen=True)
class PaidService:
    key: str
    label: str
    icon: str
    color: str
    prefixes: tuple[str, ...]


PAID_SERVICES = (
    PaidService("claude", "Claude (Anthropic)", "claude", "text-orange", ("claude-",)),
    PaidService("gemini", "Google Gemini", "gemini", "text-blue", ("gemini-",)),
    PaidService("elevenlabs", "ElevenLabs", "elevenlabs", "", ("eleven_",)),
)
OTHER_SERVICE = PaidService("other", "Outros", "sparkles", "text-secondary", ())


def service_of(model: str) -> PaidService:
    return next((service for service in PAID_SERVICES if model.startswith(service.prefixes)), OTHER_SERVICE)
