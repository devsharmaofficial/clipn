"""Local identity adapter; credentials are never retained or cached."""
class Busy(Exception):
    pass

async def owner_id(credential, resolve_user):
    user = await resolve_user()
    return str(user.id) if user is not None else None
