"""Login gateway: typed XML policy → verChk → rndK → login (auth stubbed)."""

from __future__ import annotations

import asyncio
import secrets

from timesio.enums import PacketKind, XmlAction
from timesio.errors import ProtocolError, ProtocolFault, WireError
from timesio.gateway.base import Gateway
from timesio.gateway.connection import Connection
from timesio.infra.config import Settings
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.xml_messages import (
    ApiKoResponse,
    ApiOkResponse,
    LoginRequest,
    PolicyResponse,
    RndKResponse,
    VerChkRequest,
)


def _is_xml_action(packet: DecodedPacket, action: XmlAction) -> bool:
    if packet.action == action.value:
        return True
    return packet.kind is PacketKind.XML and action.value in packet.raw


class LoginGateway(Gateway):
    """Typed login handshake; credential verification remains LOGIN_FAIL stub."""

    @property
    def host(self) -> str:
        return self.settings.login_host

    @property
    def port(self) -> int:
        return self.settings.login_port

    async def on_connection(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        connection = self.open_connection(reader, writer)
        rndk = secrets.token_hex(8)
        try:
            await connection.start()
            async with asyncio.timeout(self.settings.idle_timeout_seconds):
                await self._handshake(connection, rndk)
        except TimeoutError:
            return
        except ProtocolError as exc:
            await connection.disconnect(exc.fault)
            return
        finally:
            if not connection.closed:
                await connection.disconnect()

    async def _handshake(self, connection: Connection, rndk: str) -> None:
        first = await self.read_validated(connection)
        if first is None:
            return

        if first.kind is PacketKind.POLICY or first.raw.strip() == "":
            await connection.send(PolicyResponse(port=self.port))
            if first.kind is PacketKind.POLICY:
                first = await self.read_validated(connection)
                if first is None:
                    return

        if _is_xml_action(first, XmlAction.VER_CHK):
            try:
                ver = VerChkRequest.from_packet(first)
            except ValueError as exc:
                raise ProtocolError(ProtocolFault.MALFORMED_XML, str(exc)) from exc
            if ver.version == int(self.settings.api_version):
                await connection.send(ApiOkResponse())
            else:
                await connection.send(ApiKoResponse())
                return
        else:
            await connection.send(PolicyResponse(port=self.port))

        while True:
            async with asyncio.timeout(self.settings.idle_timeout_seconds):
                line = await connection.framer.read()
            if line is None:
                return
            pkt = self.decode_and_validate(line)

            if pkt.kind is PacketKind.POLICY:
                await connection.send(PolicyResponse(port=self.port))
                continue

            if _is_xml_action(pkt, XmlAction.RND_K):
                await connection.send(RndKResponse(key=rndk))
                continue

            if _is_xml_action(pkt, XmlAction.LOGIN):
                try:
                    LoginRequest.from_packet(pkt)
                except ValueError as exc:
                    raise ProtocolError(ProtocolFault.MALFORMED_XML, str(exc)) from exc
                # Auth / confirm-token path intentionally stubbed for core basics.
                await connection.send(WireError.LOGIN_FAIL.as_packet())
                return


async def handle_login_connection(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    settings: Settings,
) -> None:
    await LoginGateway(settings).on_connection(reader, writer)


async def serve_login(settings: Settings) -> None:
    await LoginGateway(settings).serve()
