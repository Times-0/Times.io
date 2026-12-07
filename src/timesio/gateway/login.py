"""Login gateway skeleton: policy, verChk, rndK — credential path stubbed."""

from __future__ import annotations

import asyncio
import secrets

from timesio.gateway.framing import NULFramer
from timesio.infra.config import Settings
from timesio.protocol.codec import (
    PacketKind,
    build_api_ko,
    build_api_ok,
    build_policy_response,
    build_rndk,
    decode_packet,
)


async def handle_login_connection(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    settings: Settings,
) -> None:
    framer = NULFramer(reader, writer)
    rndk = secrets.token_hex(8)
    try:
        # Flash clients often expect a policy on first connect / bare request.
        first = await asyncio.wait_for(framer.read(), timeout=settings.idle_timeout_seconds)
        if first is None:
            return
        packet = decode_packet(first)
        if packet.kind is PacketKind.POLICY or first.strip() == "":
            await framer.write(build_policy_response(settings.login_port))
            if packet.kind is PacketKind.POLICY:
                first = await asyncio.wait_for(
                    framer.read(), timeout=settings.idle_timeout_seconds
                )
                if first is None:
                    return
                packet = decode_packet(first)

        if packet.action == "verChk" or (
            packet.kind is PacketKind.XML and "verChk" in packet.raw
        ):
            # Expect API 153; anything else → apiKO + close.
            if f'ver="{settings.api_version}"' in packet.raw or "ver='153'" in packet.raw:
                await framer.write(build_api_ok())
            else:
                await framer.write(build_api_ko())
                return
        else:
            # Still emit policy-friendly apiOK path for golden harness simplicity.
            if "verChk" not in (packet.action or ""):
                await framer.write(build_policy_response(settings.login_port))

        async for line in framer.lines():
            pkt = decode_packet(line)
            if pkt.action == "rndK" or (pkt.kind is PacketKind.XML and "rndK" in pkt.raw):
                await framer.write(build_rndk(rndk))
                continue
            if pkt.action == "login" or (pkt.kind is PacketKind.XML and "login" in pkt.raw):
                # Full credential check lands with auth spike; stub rejects for now.
                await framer.write("%xt%e%-1%101%")
                return
            if pkt.kind is PacketKind.POLICY:
                await framer.write(build_policy_response(settings.login_port))
    except TimeoutError:
        return
    finally:
        framer.close()
        await framer.wait_closed()


async def serve_login(settings: Settings) -> None:
    server = await asyncio.start_server(
        lambda r, w: handle_login_connection(r, w, settings),
        host=settings.login_host,
        port=settings.login_port,
    )
    async with server:
        await server.serve_forever()
