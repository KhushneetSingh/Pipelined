import asyncio
from utils.supabase_client import supabase

async def test():
    resp = supabase.table("projects").select("*").limit(1).execute()
    print("Projects:", resp.data)

    # run arbitrary sql using rpc if we had one, but we don't.
    # Let's just try to insert into projects as anon and see what error we get.
    
asyncio.run(test())
