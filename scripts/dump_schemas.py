import asyncio, os, json
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()
URL = os.getenv("MEKO_MCP_URL", "https://mcp.mekodata.ai/mcp")
KEY = os.environ["MEKO_API_KEY"].strip()
WANTED = {
    "conversation_create", "conversation_add_message", "conversation_list",
    "memory_add", "memory_search", "memory_promote", "memory_get_all",
    "context_search", "knowledgebase_search", "datapack_list",
    "datapack_describe", "track_token_usage", "artifact_put",
    "selflearning_status",
}

async def main():
    async with streamablehttp_client(URL, headers={"Authorization": f"Bearer {KEY}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            out = {t.name: {"description": t.description, "input_schema": t.inputSchema}
                   for t in tools.tools if t.name in WANTED}
            with open("meko_schemas.json", "w") as f:
                json.dump(out, f, indent=2)
            print(f"Saved {len(out)} tool schemas to meko_schemas.json")

asyncio.run(main())
