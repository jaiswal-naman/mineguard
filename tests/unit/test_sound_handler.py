from __future__ import annotations

import asyncio

from app.alerts.sound_handler import SoundHandler
from app.core.violation_checker import ViolationEvent


def event(kind: str = "NO-Hardhat") -> ViolationEvent:
    return ViolationEvent(camera_id=1, violation_type=kind, confidence=0.9, track_id=7)


class FakeProcess:
    async def wait(self):
        await asyncio.sleep(0)
        return 0


def patch_subprocess(monkeypatch, calls: list[list[str]]):
    async def fake_exec(*command, **_):
        calls.append(list(command))
        return FakeProcess()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)


async def test_mac_plays_the_siren_then_the_hindi_sentence(monkeypatch):
    calls: list[list[str]] = []
    patch_subprocess(monkeypatch, calls)
    handler = SoundHandler(siren_file="siren.wav", siren_seconds=3, voice_name="Lekha", platform="darwin")
    assert await handler.send(event("NO-Hardhat")) is True
    await handler._task
    assert calls == [
        ["afplay", "-t", "3", "siren.wav"],
        ["say", "-v", "Lekha", "कृपया हेलमेट पहनिए"],
    ]


async def test_vest_event_says_the_vest_sentence(monkeypatch):
    calls: list[list[str]] = []
    patch_subprocess(monkeypatch, calls)
    handler = SoundHandler(siren_file="siren.wav", platform="darwin")
    await handler.send(event("NO-Safety Vest"))
    await handler._task
    assert calls[1][-1] == "कृपया जैकेट पहनिए"


async def test_a_second_event_while_playing_is_skipped(monkeypatch):
    calls: list[list[str]] = []
    patch_subprocess(monkeypatch, calls)
    handler = SoundHandler(siren_file="siren.wav", platform="darwin")
    await handler.send(event())
    await handler.send(event("NO-Safety Vest"))  # the first sound has not finished
    await handler._task
    assert len(calls) == 2  # one siren and one sentence, from the first event only


async def test_sound_can_play_again_after_it_finished(monkeypatch):
    calls: list[list[str]] = []
    patch_subprocess(monkeypatch, calls)
    handler = SoundHandler(siren_file="siren.wav", platform="darwin")
    await handler.send(event())
    await handler._task
    await handler.send(event())
    await handler._task
    assert len(calls) == 4


async def test_siren_off_plays_only_the_voice(monkeypatch):
    calls: list[list[str]] = []
    patch_subprocess(monkeypatch, calls)
    handler = SoundHandler(siren_enabled=False, platform="darwin")
    await handler.send(event())
    await handler._task
    assert [c[0] for c in calls] == ["say"]


async def test_unknown_computer_skips_and_reports_failure(monkeypatch):
    calls: list[list[str]] = []
    patch_subprocess(monkeypatch, calls)
    handler = SoundHandler(platform="win32")
    assert await handler.send(event()) is False
    assert calls == []


async def test_a_broken_player_never_raises_and_frees_the_lock(monkeypatch):
    async def broken(*_, **__):
        raise FileNotFoundError("afplay")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", broken)
    handler = SoundHandler(platform="darwin")
    assert await handler.send(event()) is True
    await handler._task
    assert handler._playing is False


async def test_send_returns_before_a_long_sound_ends(monkeypatch):
    release = asyncio.Event()

    class SlowProcess:
        async def wait(self):
            await release.wait()

    async def slow_exec(*command, **_):
        return SlowProcess()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", slow_exec)
    handler = SoundHandler(siren_file="siren.wav", platform="darwin")
    assert await asyncio.wait_for(handler.send(event()), timeout=0.5) is True  # returns at once
    assert handler._playing is True  # the sound is still going
    release.set()
    await handler._task
    assert handler._playing is False
