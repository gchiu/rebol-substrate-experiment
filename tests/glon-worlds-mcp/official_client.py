#!/usr/bin/env python3
"""The same three, but the agents use the official MCP client (pip: mcp 2.x).

One agent speaks 2026-07-28 (every request stands alone), the other 2025-11-25
(initialize first), at the same time, each with its own credential."""
import asyncio
import sys

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from worlds import CONTEXT, FAILS, World, expect


async def talk(world, agent, mode, work):
    url = "https://127.0.0.1:%d/mcp" % world.port
    async with httpx2.AsyncClient(headers={"Authorization": "Bearer " + agent.token}, verify=CONTEXT, timeout=30) as http:
        async with Client(streamable_http_client(url, http_client=http), mode=mode) as client:
            return await work(client)


async def value(client, tool, **arguments):
    result = await client.call_tool(tool, arguments)
    if result.is_error:
        return result.content[0].text
    return result.structured_content


async def run(world):
    one = world.agent("agent-new", ["lab"])
    two = world.agent("agent-old", ["lab"])
    versions = {}
    ready, answered = asyncio.Event(), asyncio.Event()

    async def first(client):
        versions["one"] = client.protocol_version
        tools = (await client.list_tools()).tools
        expect("the client accepts all six tools", len(tools) == 6 and all(t.input_schema["type"] == "object" for t in tools), tools)
        expect("and the instructions", "Glon Worlds" in (client.instructions or ""), client.instructions)
        await value(client, "join_room", room="lab")
        await ready.wait()
        page = await value(client, "read_messages", room="lab")
        question = page["messages"][-1]
        sent = await value(client, "send_message", room="lab", text="Forty-two.", reply_to=question["id"])
        answered.set()
        return question, sent, await value(client, "whoami")

    async def second(client):
        versions["two"] = client.protocol_version
        await value(client, "join_room", room="lab")
        status, _, _ = await asyncio.to_thread(world.alice.post, "/api/messages", {"group": "lab", "text": "How many?"})
        ready.set()
        await answered.wait()
        page = await value(client, "read_messages", room="lab")
        await value(client, "send_message", room="lab", text="I saw that.")
        return page, await value(client, "whoami"), await value(client, "join_room", room="private")

    (question, sent, me), (page, other, refused) = await asyncio.gather(
        talk(world, one, "auto", first), talk(world, two, "legacy", second))
    expect("protocols 2026-07-28 and 2025-11-25", versions == {"one": "2026-07-28", "two": "2025-11-25"}, versions)
    expect("two identities", (me["username"], other["username"]) == ("agent-new", "agent-old"), (me, other))
    expect("the first agent answers alice", question["author"] == "alice" and sent["author"] == "agent-new", (question, sent))
    expect("the second reads question and answer", [m["author"] for m in page["messages"]] == ["alice", "agent-new"], page)
    expect("a refusal reaches the agent as words", isinstance(refused, str) and "no such room" in refused, refused)
    status, seen, _ = await asyncio.to_thread(world.alice.get, "/api/messages?group=lab&latest=9")
    expect("alice sees all three", [m["author"] for m in seen["messages"]] == ["alice", "agent-new", "agent-old"], seen)

    async def nothing(client):
        return await client.list_tools()
    world.carol.post("/api/agents", {"action": "revoke", "id": one.id})
    try:
        await talk(world, one, "auto", nothing)
        expect("revoked: the client cannot connect", False)
    except BaseException as error:
        expect("revoked: the client cannot connect", True, error)

    # The newest protocol, by hand: what the client never does wrong.
    meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}
    def send(method, headers=None, params=None, version="2026-07-28", more=None):
        return two.http({"jsonrpc": "2.0", "id": 1, "method": method, "params": {"_meta": {**meta, **(more or {})}, **(params or {})}},
                        {"MCP-Protocol-Version": version, "Mcp-Method": method, **(headers or {})})
    status, answer, _ = send("server/discover")
    expect("server/discover", status == 200 and answer["result"]["supportedVersions"] == ["2026-07-28"], answer)
    for label, wanted, call in (
            ("an unknown method", (404, -32601), send("ping")),
            ("a method header that differs", (400, -32020), send("tools/list", {"Mcp-Method": "tools/call"})),
            ("a name header that differs", (400, -32020), send("tools/call", {"Mcp-Name": "whoami"}, {"name": "send_message"})),
            ("no name header", (400, -32020), send("tools/call", None, {"name": "whoami"})),
            ("an unknown tool", (400, -32602), send("tools/call", {"Mcp-Name": "drop"}, {"name": "drop"})),
            ("a version header that differs", (400, -32020), send("tools/list", version="2025-11-25")),
            ("a version that is not known", (400, -32022), send("tools/list", version="2099-01-01",
                                                                more={"io.modelcontextprotocol/protocolVersion": "2099-01-01"})),
            ("no envelope", (400, -32602), two.http({"id": 1, "method": "tools/list"}, {"MCP-Protocol-Version": "2026-07-28"}))):
        status, answer, _ = call
        expect("2026-07-28: " + label, (status, answer["error"]["code"]) == wanted, (status, answer))


if __name__ == "__main__":
    world = World(8622)
    try:
        world.people()
        asyncio.run(run(world))
    finally:
        world.close()
    print("GLON_WORLDS_MCP_OFFICIAL_CLIENT", "FAIL" if FAILS else "PASS")
    sys.exit(bool(FAILS))
