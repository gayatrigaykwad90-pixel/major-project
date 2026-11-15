"""Provider-neutral mail contract and deterministic fake provider.

Real providers register an adapter factory here once a provider is selected.
Adapters must honor the passed timeout and use the event's idempotency key if
their provider supports one. No vendor credentials are read by this module.
"""

from dataclasses import dataclass
from threading import Lock
from typing import Callable, Protocol

from app.config import settings


@dataclass(frozen=True, slots=True)
class MailMessage:
    recipient: str
    subject: str
    text_body: str
    html_body: str | None = None


class MailDeliveryError(Exception):
    """Base delivery error. The provider adapter classifies retryability."""


class TransientMailError(MailDeliveryError):
    """A timeout, throttling response, or temporary provider failure."""


class PermanentMailError(MailDeliveryError):
    """A permanent rejection such as an invalid recipient or message."""


class MailProviderNotConfigured(RuntimeError):
    pass


class MailProvider(Protocol):
    def send(
        self,
        message: MailMessage,
        *,
        timeout_seconds: float,
        idempotency_key: str,
    ) -> None: ...


class FakeMailProvider:
    """In-memory provider for tests; it never performs network I/O."""

    def __init__(self, failures: list[Exception] | None = None):
        self.messages: list[MailMessage] = []
        self.idempotency_keys: list[str] = []
        self.timeouts: list[float] = []
        self.failures = list(failures or [])
        self._lock = Lock()

    def send(
        self,
        message: MailMessage,
        *,
        timeout_seconds: float,
        idempotency_key: str,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        with self._lock:
            self.idempotency_keys.append(idempotency_key)
            self.timeouts.append(timeout_seconds)
            if self.failures:
                failure = self.failures.pop(0)
                raise failure
            self.messages.append(message)


ProviderFactory = Callable[..., MailProvider]
_PROVIDER_FACTORIES: dict[str, ProviderFactory] = {}


def register_mail_provider(name: str, factory: ProviderFactory) -> None:
    """Register a provider adapter factory from its integration module."""
    normalized = name.strip().lower()
    if not normalized or normalized == "unconfigured":
        raise ValueError("A concrete provider name is required")
    _PROVIDER_FACTORIES[normalized] = factory


def create_mail_provider(name: str, **provider_options) -> MailProvider:
    """Construct the selected adapter or fail before the worker claims mail."""
    normalized = (name or "unconfigured").strip().lower()
    if normalized == "fake" and settings.app_env.strip().lower() == "production":
        raise ValueError("The fake mail provider is not permitted in production")
    factory = _PROVIDER_FACTORIES.get(normalized)
    if factory is None:
        raise MailProviderNotConfigured(
            f"No mail adapter is registered for provider {normalized!r}"
        )
    return factory(**provider_options)


register_mail_provider("fake", FakeMailProvider)

# Register the Brevo adapter when its module is imported. Importing here (after
# all names above are defined) avoids circular-import issues: brevo_provider
# only imports names already defined in this module.
from app.services import brevo_provider  # noqa: E402, F401  (registers "brevo" adapter)
