import redis.asyncio as redis
from app.config import settings

redis_client = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=0,
    decode_responses=True
)

async def store_pkce_verifier(state: str, verifier: str, ttl_seconds: int = 300):
    """Menyimpan code_verifier terikat state selama 5 menit."""
    await redis_client.setex(f"pkce:{state}", ttl_seconds, verifier)

async def get_and_delete_pkce_verifier(state: str) -> str:
    """Mengambil verifier dan langsung menghapusnya (sekali pakai)."""
    key = f"pkce:{state}"
    verifier = await redis_client.get(key)
    if verifier:
        await redis_client.delete(key)
    return verifier