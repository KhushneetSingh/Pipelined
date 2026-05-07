import asyncio
from utils.supabase_client import supabase

async def test():
    try:
        resp = supabase.table("projects").insert({"name": "Test Script", "description": "test"}).execute()
        print("Success:", resp.data)
    except Exception as e:
        print("Error:", repr(e))

asyncio.run(test())
