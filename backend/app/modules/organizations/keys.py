"""Clé de données de l'organisation courante (chiffrement par enveloppe)."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto
from app.core.errors import NotFound
from app.modules.organizations.models import Organization


async def org_data_key(session: AsyncSession, org_id: UUID) -> bytes:
    """Renvoie la clé de données de l'organisation, en la créant au premier besoin.
    La RLS limite la lecture et l'écriture à l'organisation du contexte courant."""
    org = await session.get(Organization, org_id, with_for_update=True)
    if org is None:
        raise NotFound("Organisation introuvable")
    if org.data_key_encrypted:
        return crypto.unwrap_data_key(org.data_key_encrypted, str(org_id))
    key = crypto.new_data_key()
    org.data_key_encrypted = crypto.wrap_data_key(key, str(org_id))
    await session.flush()
    return key
