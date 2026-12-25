"""Client Google : autorisation OAuth 2.0 (code + PKCE), Agenda et Gmail, en lecture seule.

Seules des méthodes GET sont appelées sur les API Agenda et Gmail, et les autorisations
demandées ne permettent aucune écriture.
"""

import asyncio
import base64
import binascii
import re
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

import httpx
import jwt

from app.core.config import get_settings
from app.core.errors import AppError

SCOPE_CALENDAR = "https://www.googleapis.com/auth/calendar.readonly"
SCOPE_GMAIL = "https://www.googleapis.com/auth/gmail.readonly"
SCOPES = ("openid", "email", SCOPE_CALENDAR, SCOPE_GMAIL)

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 (adresse publique)
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
CALENDAR_URL = "https://www.googleapis.com/calendar/v3"
GMAIL_URL = "https://gmail.googleapis.com/gmail/v1/users/me"

MAX_CALENDARS = 10
MAX_EVENTS = 50
MAX_BODY_CHARS = 8000

# Remplaçable dans les tests (transport HTTP simulé), jamais en production.
http_transport: httpx.AsyncBaseTransport | None = None


class GoogleNotConfigured(AppError):
    status, code, title = 409, "google_not_configured", "Connexion Google non configurée"


class GoogleNotConnected(AppError):
    status, code, title = 409, "google_not_connected", "Compte Google non connecté"


class GoogleReconnect(AppError):
    status, code, title = 409, "google_reconnect", "Compte Google à reconnecter"


class GoogleAccessRevoked(GoogleReconnect):
    """Google refuse le jeton : l'utilisateur a retiré l'accès depuis son compte Google."""


class GoogleApiDisabled(AppError):
    status, code, title = 502, "google_api_disabled", "API Google non activée"


class GoogleUnavailable(AppError):
    status, code, title = 502, "google_unavailable", "Google ne répond pas"


def configured() -> bool:
    s = get_settings()
    return bool(s.google_oauth_client_id and s.google_oauth_client_secret)


def redirect_uri() -> str:
    return get_settings().web_app_url.rstrip("/") + "/connexions/google/retour"


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=20, transport=http_transport)


# --- OAuth ---------------------------------------------------------------------------------


def authorization_url(state: str, code_challenge: str) -> str:
    return f"{AUTH_URL}?" + urlencode(
        {
            "client_id": get_settings().google_oauth_client_id,
            "redirect_uri": redirect_uri(),
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",  # garantit un jeton de rafraîchissement à chaque connexion
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
    )


@dataclass(frozen=True)
class Tokens:
    access_token: str
    expires_in: int
    refresh_token: str | None = None
    scopes: tuple[str, ...] = ()
    email: str = ""


async def _token_request(data: dict) -> Tokens:
    s = get_settings()
    try:
        async with _client() as client:
            r = await client.post(
                TOKEN_URL,
                data={
                    "client_id": s.google_oauth_client_id,
                    "client_secret": s.google_oauth_client_secret,
                    **data,
                },
            )
        body = r.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise GoogleUnavailable() from exc
    if r.status_code >= 500:
        raise GoogleUnavailable()
    if r.status_code >= 400:
        error = body.get("error")
        if error == "invalid_grant":  # code déjà utilisé, accès retiré ou expiré
            raise GoogleReconnect()
        if error in ("invalid_client", "unauthorized_client"):
            raise GoogleNotConfigured("Google refuse l'identifiant ou le code secret du client")
        raise GoogleUnavailable(f"Google a refusé la demande ({r.status_code})")
    email = ""
    if body.get("id_token"):
        # Reçu directement de Google en TLS : la signature n'a pas à être revérifiée ici.
        # L'adresse ne sert qu'à l'affichage, jamais à authentifier.
        try:
            claims = jwt.decode(body["id_token"], options={"verify_signature": False})
            email = str(claims.get("email") or "")
        except jwt.PyJWTError:
            email = ""
    return Tokens(
        access_token=body["access_token"],
        expires_in=int(body.get("expires_in") or 3600),
        refresh_token=body.get("refresh_token"),
        scopes=tuple(str(body.get("scope") or "").split()),
        email=email,
    )


async def exchange_code(code: str, code_verifier: str) -> Tokens:
    return await _token_request(
        {
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": code_verifier,
            "redirect_uri": redirect_uri(),
        }
    )


async def refresh(refresh_token: str) -> Tokens:
    return await _token_request({"grant_type": "refresh_token", "refresh_token": refresh_token})


async def revoke(token: str) -> bool:
    try:
        async with _client() as client:
            r = await client.post(REVOKE_URL, data={"token": token})
        return r.status_code == 200
    except httpx.HTTPError:
        return False


# --- Appels en lecture ---------------------------------------------------------------------


async def _get(client: httpx.AsyncClient, token: str, url: str, params=None) -> dict:
    try:
        r = await client.get(url, params=params, headers={"Authorization": f"Bearer {token}"})
        body = r.json() if r.content else {}
    except (httpx.HTTPError, ValueError) as exc:
        raise GoogleUnavailable() from exc
    if r.status_code < 400:
        return body
    if r.status_code == 401:
        raise GoogleAccessRevoked()
    reason = str(body.get("error", ""))
    if r.status_code == 403 and ("accessNotConfigured" in reason or "SERVICE_DISABLED" in reason):
        api = "Gmail" if url.startswith(GMAIL_URL) else "Google Calendar"
        raise GoogleApiDisabled(f"L'API {api} n'est pas activée dans le projet Google Cloud")
    if r.status_code == 403 and "insufficient" in reason.lower():
        raise GoogleReconnect("L'autorisation nécessaire n'a pas été accordée")
    if r.status_code == 404:
        raise GoogleUnavailable("Élément introuvable chez Google")
    raise GoogleUnavailable(f"Google a répondu par une erreur ({r.status_code})")


@dataclass(frozen=True)
class Event:
    title: str
    start: datetime
    end: datetime
    all_day: bool
    calendar: str
    location: str = ""
    description: str = ""
    link: str = ""
    attendees: list[str] = field(default_factory=list)


def _when(value: dict, zone: ZoneInfo) -> datetime:
    if value.get("dateTime"):
        return datetime.fromisoformat(value["dateTime"]).astimezone(zone)
    return datetime.fromisoformat(value["date"]).replace(tzinfo=zone)


async def list_events(
    token: str, start: datetime, end: datetime, zone: ZoneInfo, query: str = ""
) -> tuple[list[Event], bool]:
    """Événements des agendas affichés par l'utilisateur, triés ; indique si la liste est
    incomplète."""
    async with _client() as client:
        listing = await _get(client, token, f"{CALENDAR_URL}/users/me/calendarList")
        shown = [c for c in listing.get("items", []) if c.get("selected") or c.get("primary")]
        calendars = sorted(shown, key=lambda c: not c.get("primary"))[:MAX_CALENDARS]
        params = {
            "timeMin": start.isoformat(),
            "timeMax": end.isoformat(),
            "singleEvents": "true",
            "orderBy": "startTime",
            "maxResults": MAX_EVENTS,
        }
        if query:
            params["q"] = query
        pages = await asyncio.gather(
            *(
                _get(
                    client,
                    token,
                    f"{CALENDAR_URL}/calendars/{quote(c['id'], safe='')}/events",
                    params,
                )
                for c in calendars
            ),
            return_exceptions=True,
        )
    events: dict[tuple, Event] = {}
    truncated = len(shown) > len(calendars)
    failures = [p for p in pages if isinstance(p, BaseException)]
    for failure in failures:
        # Un agenda partagé illisible n'empêche pas de lire les autres ; le reste est bloquant
        if len(failures) == len(pages) or not isinstance(failure, GoogleUnavailable):
            raise failure
    for cal, page in zip(calendars, pages, strict=True):
        if isinstance(page, BaseException):
            truncated = True
            continue
        truncated = truncated or bool(page.get("nextPageToken"))
        for e in page.get("items", []):
            if e.get("status") == "cancelled" or not e.get("start") or not e.get("end"):
                continue
            begin = _when(e["start"], zone)
            # Le même rendez-vous peut figurer dans plusieurs agendas
            key = (e.get("iCalUID") or e.get("id"), begin)
            events.setdefault(
                key,
                Event(
                    title=e.get("summary") or "(sans titre)",
                    start=begin,
                    end=_when(e["end"], zone),
                    all_day="date" in e["start"],
                    calendar=cal.get("summaryOverride") or cal.get("summary") or "",
                    location=e.get("location") or "",
                    description=html_to_text(e.get("description") or "")[:500],
                    link=e.get("hangoutLink") or "",
                    attendees=[
                        a.get("displayName") or a.get("email") or ""
                        for a in (e.get("attendees") or [])[:15]
                        if not a.get("self")
                    ],
                ),
            )
    ordered = sorted(events.values(), key=lambda e: (e.start, e.title))
    return ordered[:MAX_EVENTS], truncated or len(ordered) > MAX_EVENTS


@dataclass(frozen=True)
class Mail:
    id: str
    sender: str
    to: str
    subject: str
    date: datetime | None
    unread: bool
    snippet: str
    body: str = ""
    truncated: bool = False
    attachments: list[str] = field(default_factory=list)


class _Text(HTMLParser):
    _SKIP = {"script", "style", "head", "title"}
    _BREAK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self.skip += 1
        elif tag in self._BREAK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self._SKIP and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(value: str) -> str:
    if "<" not in value and "&" not in value:
        return value.strip()
    parser = _Text()
    parser.feed(value)
    parser.close()
    lines = (re.sub(r"[ \t\r\xa0]+", " ", line).strip() for line in "".join(parser.out).split("\n"))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _charset(part: dict) -> str:
    for h in part.get("headers") or []:
        if h.get("name", "").lower() == "content-type":
            match = re.search(r'charset="?([\w.:-]+)', h.get("value", ""), re.I)
            if match:
                return match.group(1)
    return "utf-8"


def _decode(part: dict) -> str:
    data = (part.get("body") or {}).get("data") or ""
    try:
        raw = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
    except (binascii.Error, ValueError):
        return ""
    try:
        return raw.decode(_charset(part), errors="replace")
    except LookupError:  # jeu de caractères inconnu
        return raw.decode("utf-8", errors="replace")


def _walk(part: dict):
    yield part
    for child in part.get("parts") or []:
        yield from _walk(child)


def _mail(message: dict, zone: ZoneInfo, *, full: bool = False) -> Mail:
    payload = message.get("payload") or {}
    headers = {h["name"].lower(): h["value"] for h in payload.get("headers") or []}
    body, attachments = "", []
    if full:
        texts: dict[str, list[str]] = {"text/plain": [], "text/html": []}
        for part in _walk(payload):
            if part.get("filename"):
                attachments.append(part["filename"])
            elif part.get("mimeType") in texts:
                texts[part["mimeType"]].append(_decode(part))
        body = "\n".join(texts["text/plain"]).strip()
        if not body:
            body = html_to_text("\n".join(texts["text/html"]))
    stamp = message.get("internalDate")
    return Mail(
        id=message["id"],
        sender=headers.get("from", ""),
        to=headers.get("to", ""),
        subject=headers.get("subject") or "(sans objet)",
        date=datetime.fromtimestamp(int(stamp) / 1000, zone) if stamp else None,
        unread="UNREAD" in (message.get("labelIds") or []),
        snippet=html_to_text(message.get("snippet") or ""),
        body=body[:MAX_BODY_CHARS],
        truncated=len(body) > MAX_BODY_CHARS,
        attachments=attachments,
    )


async def search_mail(
    token: str, query: str, limit: int, zone: ZoneInfo
) -> tuple[list[Mail], bool]:
    async with _client() as client:
        listing = await _get(
            client, token, f"{GMAIL_URL}/messages", {"q": query, "maxResults": limit}
        )
        params = [("format", "metadata")] + [
            ("metadataHeaders", h) for h in ("From", "To", "Subject", "Date")
        ]
        messages = await asyncio.gather(
            *(
                _get(client, token, f"{GMAIL_URL}/messages/{quote(m['id'], safe='')}", params)
                for m in listing.get("messages") or []
            )
        )
    return [_mail(m, zone) for m in messages], bool(listing.get("nextPageToken"))


async def read_mail(token: str, message_id: str, zone: ZoneInfo) -> Mail:
    async with _client() as client:
        message = await _get(
            client,
            token,
            f"{GMAIL_URL}/messages/{quote(message_id, safe='')}",
            {"format": "full"},
        )
    return _mail(message, zone, full=True)
