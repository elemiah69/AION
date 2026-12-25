"""Logs structurés JSON (structlog). Aucun secret ne doit être passé aux logs."""

import logging

import structlog

_REDACTED_KEYS = {"password", "token", "refresh_token", "access_token", "secret", "code"}


def _redact(_logger: object, _method: str, event_dict: dict) -> dict:
    for key in list(event_dict):
        if key.lower() in _REDACTED_KEYS:
            event_dict[key] = "[masqué]"
    return event_dict


def configure_logging(json_output: bool = True) -> None:
    logging.basicConfig(format="%(message)s", level=logging.INFO)
    # Ces bibliothèques journalisent l'adresse complète de chaque appel, qui peut contenir une
    # recherche Gmail ou une adresse e-mail
    for name in ("httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _redact,
            structlog.processors.JSONRenderer() if json_output else structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )


log = structlog.get_logger()
