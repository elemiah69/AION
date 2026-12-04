"""Erreurs métier et réponses au format RFC 9457 (application/problem+json)."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import log


class AppError(Exception):
    status = 400
    code = "bad_request"
    title = "Requête invalide"

    def __init__(self, detail: str | None = None) -> None:
        super().__init__(detail or self.title)
        self.detail = detail or self.title


class NotAuthenticated(AppError):
    status, code, title = 401, "not_authenticated", "Authentification requise"


class InvalidCredentials(AppError):
    status, code, title = 401, "invalid_credentials", "Identifiants invalides"


class Forbidden(AppError):
    status, code, title = 403, "forbidden", "Accès refusé"


class NotFound(AppError):
    status, code, title = 404, "not_found", "Ressource introuvable"


class Conflict(AppError):
    status, code, title = 409, "conflict", "Conflit"


def _problem(status: int, code: str, title: str, detail: str, extra: dict | None = None):
    body = {
        "type": f"https://aion.app/errors/{code}",
        "title": title,
        "status": status,
        "detail": detail,
        "code": code,
    }
    if extra:
        body.update(extra)
    return JSONResponse(body, status_code=status, media_type="application/problem+json")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return _problem(exc.status, exc.code, exc.title, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        errors = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
        return _problem(
            422,
            "validation_error",
            "Données invalides",
            "Un ou plusieurs champs sont invalides",
            {"errors": errors},
        )

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        log.error("unhandled_error", path=request.url.path, error=type(exc).__name__)
        return _problem(
            500, "internal_error", "Erreur interne", "Une erreur inattendue est survenue"
        )
