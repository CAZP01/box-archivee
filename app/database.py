from supabase import create_client, Client
from app.config import settings

supabase_key = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_KEY

if not supabase_key:
    raise ValueError("SUPABASE_KEY atau SUPABASE_SERVICE_ROLE_KEY wajib diisi di .env")

supabase: Client = create_client(settings.SUPABASE_URL, supabase_key)