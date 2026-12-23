#!/usr/bin/env python3
"""Test-only loopback CONNECT proxy: learn.tungjung.nz:443 -> 127.0.0.1:EDGE; refuses everything else.

  map_proxy.py LISTEN_PORT EDGE_PORT     (binds 127.0.0.1 only)
Lets a test browser use the production origin https://learn.tungjung.nz while
talking to a replica, so Origin and cookie checks behave as in production.
"""
import asyncio, sys
LISTEN, EDGE = int(sys.argv[1]), int(sys.argv[2])
async def pipe(r, w):
    try:
        while (b := await r.read(65536)):
            w.write(b); await w.drain()
    except Exception: pass
    finally:
        try: w.close()
        except Exception: pass
async def handle(cr, cw):
    line = await cr.readline()
    while (await cr.readline()) not in (b"\r\n", b""): pass
    parts = line.decode(errors="replace").split()
    if len(parts) < 2 or parts[0] != "CONNECT" or parts[1] != "learn.tungjung.nz:443":
        cw.write(b"HTTP/1.1 403 Forbidden\r\n\r\n"); await cw.drain(); cw.close(); return
    ur, uw = await asyncio.open_connection("127.0.0.1", EDGE)
    cw.write(b"HTTP/1.1 200 Connection Established\r\n\r\n"); await cw.drain()
    await asyncio.gather(pipe(cr, uw), pipe(ur, cw))
async def main():
    srv = await asyncio.start_server(handle, "127.0.0.1", LISTEN)
    async with srv: await srv.serve_forever()
asyncio.run(main())
