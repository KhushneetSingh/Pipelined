"""
Shared Supabase client instance.

Loads SUPABASE_URL and SUPABASE_KEY from .env and exposes a single
`supabase` client for use across the application.
"""

import os
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL: str = os.environ["SUPABASE_URL"]
SUPABASE_KEY: str = os.environ["SUPABASE_KEY"]

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
