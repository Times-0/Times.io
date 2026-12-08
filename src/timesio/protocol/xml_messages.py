"""Typed SmartFox XML request bodies and outbound XML builders (OOP)."""

from __future__ import annotations

import re
from xml.etree import ElementTree as ET

from pydantic import BaseModel, ConfigDict, Field, field_validator

from timesio.protocol.codec import DecodedPacket

_VER_ATTR_RE = re.compile(r"""\bver\s*=\s*["'](?P<ver>\d+)["']""", re.IGNORECASE)
_VER_V_RE = re.compile(r"""<ver\b[^>]*\bv\s*=\s*["'](?P<ver>\d+)["']""", re.IGNORECASE)


class VerChkRequest(BaseModel):
    """Inbound ``verChk`` — API version negotiation."""

    model_config = ConfigDict(frozen=True)

    version: int

    @classmethod
    def from_packet(
        cls, packet: DecodedPacket, *, fallback_version: int | None = None
    ) -> VerChkRequest:
        version = _extract_ver(packet.raw)
        if version is None:
            if fallback_version is None:
                raise ValueError("verChk missing ver attribute")
            version = fallback_version
        return cls(version=version)


class RndKRequest(BaseModel):
    """Inbound ``rndK`` key request (no body fields)."""

    model_config = ConfigDict(frozen=True)


class LoginRequest(BaseModel):
    """Inbound XML ``login`` — credentials remain auth-stubbed at the gateway."""

    model_config = ConfigDict(frozen=True)

    nick: str = Field(min_length=1, max_length=32)
    pword: str = Field(min_length=1, max_length=128)
    z: str = "w1"

    @field_validator("nick")
    @classmethod
    def _nick_charset(cls, value: str) -> str:
        # Classic alnum + underscore; `$fire` Firebase path stays deferred.
        if value.startswith("$"):
            return value
        if not re.fullmatch(r"[A-Za-z0-9_]+", value):
            raise ValueError("invalid nickname")
        return value

    @classmethod
    def from_packet(cls, packet: DecodedPacket) -> LoginRequest:
        try:
            root = ET.fromstring(packet.raw)
        except ET.ParseError as exc:
            raise ValueError("malformed login XML") from exc
        body = root.find("body")
        login = body.find("login") if body is not None else root.find("login")
        if login is None:
            login = root.find(".//login")
        if login is None:
            raise ValueError("login element missing")
        nick_el = login.find("nick")
        pword_el = login.find("pword")
        nick = (nick_el.text or "").strip() if nick_el is not None else ""
        pword = (pword_el.text or "").strip() if pword_el is not None else ""
        z = login.attrib.get("z", "w1")
        return cls(nick=nick, pword=pword, z=z)


def _extract_ver(raw: str) -> int | None:
    for pattern in (_VER_V_RE, _VER_ATTR_RE):
        match = pattern.search(raw)
        if match is not None:
            return int(match.group("ver"))
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return None
    ver_el = root.find(".//ver")
    if ver_el is not None:
        attr = ver_el.attrib.get("v") or ver_el.attrib.get("ver")
        if attr is not None and attr.isdigit():
            return int(attr)
    return None


class PolicyResponse(BaseModel):
    """Cross-domain policy allowing the listening port."""

    model_config = ConfigDict(frozen=True)

    port: int

    def encode(self) -> str:
        return (
            '<?xml version="1.0"?>'
            '<!DOCTYPE cross-domain-policy SYSTEM '
            '"http://www.adobe.com/xml/dtds/cross-domain-policy.dtd">'
            "<cross-domain-policy>"
            f'<allow-access-from domain="*" to-ports="{self.port}"/>'
            "</cross-domain-policy>"
        )


class ApiOkResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    def encode(self) -> str:
        return '<msg t="sys"><body action="apiOK" r="0"></body></msg>'


class ApiKoResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    def encode(self) -> str:
        return '<msg t="sys"><body action="apiKO" r="0"></body></msg>'


class RndKResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str

    def encode(self) -> str:
        return f'<msg t="sys"><body action="rndK" r="-1"><k>{self.key}</k></body></msg>'
