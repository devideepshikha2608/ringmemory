import asyncio, os
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()
URL = os.getenv("MEKO_MCP_URL", "https://mcp.mekodata.ai/mcp")
KEY = os.environ["MEKO_API_KEY"].strip()

HEADER_OPTIONS = {
    "API_KEY": {"API_KEY": KEY},
    "Authorization Bearer": {"Authorization": f"Bearer {KEY}"},
    "X-API-Key": {"X-API-Key": KEY},
}

async def try_headers(label, headers):
    async with streamablehttp_client(URL, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print(f"\nCONNECTED using: {label}")
            print(f"{len(tools.tools)} tools available:\n")
            for t in tools.tools:
                print(f"- {t.name}: {(t.description or '').strip()[:90]}")
            print("\nYour datapacks:")
            result = await session.call_tool("datapack_list", {})
            for c in result.content:
                print(getattr(c, "text", c))

async def main():
    print(f"Key loaded: {KEY[:12]}... (length {len(KEY)})")
    for label, headers in HEADER_OPTIONS.items():
        try:
            await try_headers(label, headers)
            return
        except BaseException as e:
            print(f"Failed with {label}: {type(e).__name__}")
    print("\nAll options failed. The key is probably revoked or mistyped.")

asyncio.run(main())
