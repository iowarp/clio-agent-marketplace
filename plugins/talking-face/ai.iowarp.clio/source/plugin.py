"""Talking face: a tab where a face reads the agent's answers aloud.

The face and its voice are Anam's (https://anam.ai), with the person's own key. The page
``views/face.html`` is built from ``viewer/`` of this plugin, with Anam's JavaScript SDK as a file
of its own, ``views/anam-sdk.js``. The key stays in CLIO's vault: :func:`session` asks Anam for a
token that is good for one short session, and the page has that alone.
"""

import json
from datetime import UTC, datetime
from enum import StrEnum

from clio import Capability, Plugin, PluginHost, Setting, SignIn, Tab, view_data
from clio.host import HostError, HostReason
from clio.hooks import PromptSource

ANAM = "https://api.anam.ai"
#: Anam's model is off: the face says what CLIO's agent wrote, and nothing of its own.
NO_MODEL = "CUSTOMER_CLIENT_V1"


class Problem(StrEnum):
    """Why there is no session, for the page to say in the person's language."""

    key_missing = "key_missing"
    not_allowed = "not_allowed"
    key_refused = "key_refused"
    no_plan = "no_plan"
    other_session = "other_session"
    spend_cap = "spend_cap"
    usage_limit = "usage_limit"
    busy = "busy"
    settings_refused = "settings_refused"
    unreachable = "unreachable"
    failed = "failed"


_BY_REASON = {
    HostReason.sign_in_missing: Problem.key_missing,
    HostReason.read_only: Problem.not_allowed,
    HostReason.host_not_allowed: Problem.not_allowed,
    HostReason.request_failed: Problem.unreachable,
}
_BY_STATUS = {
    400: Problem.settings_refused,
    401: Problem.key_refused,
    402: Problem.no_plan,
    403: Problem.key_refused,
    404: Problem.settings_refused,
    422: Problem.settings_refused,
    503: Problem.busy,
}


def _said(body: str) -> dict[str, str]:
    """The texts of what Anam answered; of a page of HTML, none."""
    try:
        found = json.loads(body)
    except ValueError:
        return {}
    if not isinstance(found, dict):
        return {}
    return {key: value for key, value in found.items() if isinstance(value, str)}


def _refused(status: int, said: dict[str, str]) -> dict:
    """Which problem an answer of Anam's is, with its own words."""
    error = said.get("error", "")
    problem = _BY_STATUS.get(status, Problem.failed)
    if status == 429:
        problem = {
            "Concurrent session limit reached": Problem.other_session,
            "Spend cap reached": Problem.spend_cap,
        }.get(error, Problem.usage_limit)
    return {"problem": problem, "detail": said.get("message") or error or f"HTTP {status}"}


async def _limits(host: PluginHost) -> dict[str, int]:
    """How long a session and a silence may be, in seconds."""
    minutes = await host.settings.get("minutes")
    idle = await host.settings.get("idle_seconds")
    return {"seconds": max(1, round(minutes * 60)), "idle_seconds": max(5, round(idle))}


@view_data("limits")
async def limits(request: dict, host: PluginHost) -> dict:
    """How long a session and a silence may be."""
    return await _limits(host)


@view_data("session")
async def session(request: dict, host: PluginHost) -> dict:
    """A token for one session with the face, or why there is none."""
    limit = await _limits(host)
    persona = {
        "name": "CLIO",
        "avatarId": await host.settings.get("avatar"),
        "avatarModel": await host.settings.get("avatar_model"),
        "voiceId": await host.settings.get("voice"),
        "llmId": NO_MODEL,
        "maxSessionLengthSeconds": limit["seconds"],
    }
    asked = {
        "personaConfig": {key: value for key, value in persona.items() if value},
        "expiresInSeconds": limit["seconds"] + 60,
        "maxSessions": 1,
    }
    try:
        answer = await host.web.request(
            f"{ANAM}/v1/auth/session-token",
            method="POST",
            headers={"Content-Type": "application/json"},
            body=json.dumps(asked),
            sign_in="anam",
            timeout=20,
        )
    except HostError as error:
        if error.reason not in _BY_REASON:
            raise
        return {"problem": _BY_REASON[error.reason], "detail": str(error)}
    said = _said(answer.text)
    if not answer.ok:
        return _refused(answer.status, said)
    if not (token := said.get("sessionToken")):
        return {"problem": Problem.failed, "detail": "Anam's answer has no session token."}
    return {"token": token, **limit}


@view_data("turn")
async def turn(request: dict, host: PluginHost) -> dict:
    """The turn the person began last, and how many seconds ago: the face then falls silent."""
    now = await host.session.turn()
    if now is None or not now.started_at or now.source is not PromptSource.person:
        return {"id": "", "age": 0}
    age = datetime.now(UTC) - datetime.fromisoformat(now.started_at)
    return {"id": now.id, "age": max(0.0, age.total_seconds())}


class TalkingFace(Plugin):
    """A voice and a face for CLIO: a tab reads the agent's answers aloud as they are written, and
    you can talk to it with CLIO's own dictation. The face is a service of Anam (anam.ai) and needs
    your own key; a free one has 30 minutes. What is read aloud goes to Anam."""

    title = "Talking face"
    version = "0.1.0"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["voice", "avatar", "speech", "accessibility"]
    tabs = [
        Tab(
            "face",
            title="Face",
            titles={"es": "Cara", "el": "Πρόσωπο", "ja": "顔"},
            icon="audio-lines",
            page="views/face.html",
        )
    ]
    data = [limits, session, turn]
    settings = [
        Setting(
            "avatar",
            "Face",
            "071b0286-4cce-4808-bee2-e642f1062de3",
            description="The id of an avatar, from lab.anam.ai.",
        ),
        Setting(
            "avatar_model",
            "Model of the face",
            "cara-4.1-express",
            description="The Anam model that draws it. Leave it empty for the avatar's own.",
        ),
        Setting(
            "voice",
            "Voice",
            "de23e340-1416-4dd8-977d-065a7ca11697",
            description="The id of a voice, from lab.anam.ai.",
        ),
        Setting(
            "minutes",
            "Longest session, in minutes",
            5,
            description="Anam counts the minutes of a session, also the silent ones.",
        ),
        Setting(
            "idle_seconds",
            "Stop after this silence, in seconds",
            60,
            description="A session ends by itself when nobody has said anything for this long.",
        ),
    ]
    sign_ins = [
        SignIn(
            "anam",
            title="Anam API key",
            description="From your account at lab.anam.ai. A free account has one.",
            hosts=["api.anam.ai"],
        )
    ]
    network = ["api.anam.ai", "connect.anam.ai"]
    capabilities = [
        Capability.live_connections,
        Capability.answer,
        Capability.thinking,
        Capability.send_messages,
        Capability.session,
        Capability.settings,
        Capability.web,
    ]
