import asyncio
import asyncpg

async def test():
    try:
        conn = await asyncpg.connect('postgresql://blanket:abhinav@1210@localhost:5432/postgres')
        print('Connected to PostgreSQL')
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = 'blanket_run_test'")
        print(f'Test database exists: {exists}')
        if not exists:
            await conn.execute("CREATE DATABASE blanket_run_test")
            print('Created test database')
        await conn.close()
    except Exception as e:
        print(f'Error: {e}')

asyncio.run(test())