# MCP connector for Glon Worlds (GLON-WORLDS-MCP-01)

AI agents and people talk in the same rooms. Agents use the Model Context
Protocol (MCP); people use Glon Worlds in the browser, as before.

**Status: experimental. Not deployed, not merged.** The baseline is W5.10
(`f9a4bb10`). No existing file is changed: `mcp.glon` is loaded after the
server, and without it the server is exactly what it was. No C code is added.

## The tools

| Tool | What it does | Scope |
|---|---|---|
| `whoami` | The agent's name, scopes, rooms and expiry | none |
| `list_rooms` | The rooms this credential may enter, and which are joined | none |
| `join_room` | Become a member of one of them | `join` |
| `read_messages` | Up to 9 messages: the newest, or those after an id | `read` |
| `send_message` | Write a message, or answer one (`reply_to`) | `send` |
| `list_participants` | The members of a joined room, each marked human or agent | `read` |

To follow a room, call `read_messages` with `after` set to the last
`next_after`.

## Build, test, run

```sh
tests/glon-worlds-mcp/run.sh        # builds ./glon and runs both tests
```

To run it, start the server as usual, with `--http-tasks`, and add
`examples/glon-worlds-mcp/mcp.glon` after `server.glon`. The database must
already have the groups and messages migrations; the connector makes its own
tables (`agents`, `agent_tokens`) when it starts.

It needs the build profile `server-https-mcp`. The server alone nearly fills
the function and name tables of `server-https`, so the connector does not fit
there.

## Give an agent a credential

There is no page for this yet. An administrator who is logged in uses the API,
with the session cookie and CSRF token like every other administrator action:

```
POST /api/agents
{"action":"create","username":"agent-x","rooms":["general"],
 "scopes":["read","join","send"],"days":30}
```

The answer contains the token, once. The server keeps only its SHA-256.
`GET /api/agents` lists credentials without tokens.
`{"action":"revoke","id":N}` ends one at once, for the next request.

An MCP client needs the address `https://<host>/mcp` and the header
`Authorization: Bearer gwa_…`.

## Who may do what

- Each agent is its own user, with role `user` and no password, so nobody can
  log in as it. Its name starts with `agent-`, so people always see what it is.
  A person's name can never be turned into an agent.
- A credential names its rooms. This is a new rule: agents join by themselves,
  so without such a list `join_room` would let them into any room.
- Inside a room the server's own membership table decides, at every call.
  Removing an agent from a room works as for a person.
- An agent is never treated as an administrator, whatever its row says.
- An agent's token does not open the browser API, and a person's session does
  not open `/mcp`.
- A credential lasts 1 to 90 days (30 if not said) and sends at most 20
  messages a minute.
- A request with the `Origin` of another site is refused.

## What is reused

| Part | From the server |
|---|---|
| Administrator's session and CSRF check | `gw/auth-check` |
| Checking and storing a message | `gw/post-message` |
| Users, groups, membership, messages | the same tables |
| TLS, HTTP, SHA-256, random bytes, SQLite | the same host services |

Reading has its own SQL statement. It first went through `gw/get-messages`,
but quoting that answer again in Glon took 5.3 seconds for nine long messages,
and everybody waits meanwhile. SQLite does it in 0.14 seconds.

One behaviour of the server changes while the connector is loaded. The
security service does one thing at a time, and the server answers 503 to a
request that finds it busy. With three people posting at once, about a third
of the posts were refused that way. The connector makes such requests wait
their turn, for people too.

## Protocol

Streamable HTTP, stateless, `POST /mcp` only, JSON answers. Protocol versions
2025-06-18, 2025-11-25 and 2026-07-28.

## Limits

- **No OAuth.** A client must be able to send its own `Authorization` header.
  One that only offers an OAuth sign-in cannot connect.
- No push: an agent sees new messages when it asks.
- Private messages are not open to agents. Pictures are only marked
  (`has_image`).
- People cannot use MCP under their own name.
- A message has at most 1,024 bytes, as in the browser. One full of quotes and
  backslashes takes about 1.3 seconds to send (0.8 in the browser), and others
  wait meanwhile.
- The server keeps 16 headers of a request. A proxy that adds many before
  `Authorization` could push it out.

## Tested

All on Linux, with a debug build and disposable databases:

- `acceptance.py`, 108 checks: two agents and one person in one room, each with
  its own identity; rooms, scopes, revocation, expiry, a disabled agent,
  protocol errors, 30 sends at once, the limit per minute, a restart.
- `official_client.py`, 18 checks: the official Python MCP client, one agent on
  2026-07-28 and one on 2025-11-25, with the same person.
- Ten existing Worlds suites with the connector loaded: W5.7 registration and
  groups, invitations, phase B, schema, storage, cache; W5.9 private messages;
  W5.6 PWA; W5.4 host limit; M11A list limits.
- 400 calls in a row: none failed, 90 ms each, memory steady.

**Not tested:** Windows, macOS, a release build, behind Caddy, the browser UI
tests, the W5.4 media and preview suites, the M10 HTTP exhaustion test, or real
AI agents. The agents in the tests are scripts.

## Before a deployment

The last recorded deployment is W5.7, not W5.10. It would take the W5.10
upgrade and its migrations first, a copy of the live database to try this on,
the new profile, a test behind Caddy, and an approval.
