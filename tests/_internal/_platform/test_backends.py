"""The shared platform-backend mechanism: automatic order, per-call and session choices, errors and reports."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import dataclass

import pytest

from svgwriter._internal._platform._backends import BACKEND_KINDS, BackendCatalog, Backends, backend_kinds
from svgwriter.errors import UnknownNameError


@dataclass(frozen=True)
class Voice:
    name: str
    title: str
    here: bool = True
    can: frozenset[str] = frozenset({"speak"})

    def usable(self) -> bool:
        return self.here

    def supports(self, need: str) -> bool:
        return need in self.can


def _voices(*voices: Voice, order: tuple[str, ...] = ("loud", "soft", "whisper")) -> Backends[Voice]:
    made: Backends[Voice] = Backends("voice", capability="speech", order=order, listed=False)
    for voice in voices:
        made.register(voice)
    return made


LOUD = Voice("loud", "Loud", here=False)
SOFT = Voice("soft", "Soft", can=frozenset({"speak", "sing"}))
WHISPER = Voice("whisper", "Whisper")


class TestAutomatic:
    def test_the_first_usable_backend_in_order_that_supports_the_need(self) -> None:
        voices = _voices(WHISPER, SOFT, LOUD)
        assert voices.automatic_order() == ["loud", "soft", "whisper"]
        assert voices.resolve(need="speak") is SOFT
        assert [voice.name for voice in voices.candidates("sing")] == ["soft"]

    def test_backends_the_order_does_not_name_come_last(self) -> None:
        voices = _voices(Voice("extra", "Extra"), WHISPER)
        assert voices.automatic_order() == ["whisper", "extra"]

    def test_nothing_runs(self) -> None:
        voices = _voices(LOUD)
        with pytest.raises(ValueError, match="no speech backend can speak here; the backends are 'loud'"):
            voices.resolve(need="speak")
        assert voices.in_use("speak") is None


class TestChoosing:
    def test_a_call_choice_wins_and_may_be_a_backend(self) -> None:
        voices = _voices(LOUD, SOFT, WHISPER)
        assert voices.resolve("whisper", need="speak") is WHISPER
        own = Voice("own", "Own")
        assert voices.resolve(own) is own

    def test_a_chosen_backend_that_cannot_do_it_names_the_ones_that_can(self) -> None:
        voices = _voices(LOUD, SOFT, WHISPER)
        with pytest.raises(ValueError, match=r"the 'whisper' speech backend \(Whisper\) cannot sing; 'soft' can$"):
            voices.resolve("whisper", need="sing")

    def test_unknown_names_suggest(self) -> None:
        voices = _voices(SOFT)
        with pytest.raises(UnknownNameError, match="did you mean 'soft'"):
            voices.use("sotf")

    def test_the_session_setting_holds_until_reset(self) -> None:
        voices = _voices(LOUD, SOFT, WHISPER)
        voices.use("whisper")
        try:
            assert voices.resolve(need="speak") is WHISPER and voices.chosen_name() == "whisper"
            assert voices.resolve("soft") is SOFT
        finally:
            voices.use(None)
        assert voices.choice() is None and voices.resolve(need="speak") is SOFT

    def test_a_with_block_scopes_it_and_nests(self) -> None:
        voices = _voices(LOUD, SOFT, WHISPER)
        voices.use("soft")
        try:
            with voices.use("whisper") as used:
                assert voices.choice() == "whisper" and "whisper" in repr(used)
                with voices.use(None):
                    assert voices.choice() is None
                assert voices.choice() == "whisper"
            assert voices.choice() == "soft"
        finally:
            voices.use(None)

    def test_a_block_holds_in_its_own_thread_and_task_only(self) -> None:
        voices = _voices(LOUD, SOFT, WHISPER)
        seen: list[object] = []
        with voices.use("whisper"):
            thread = threading.Thread(target=lambda: seen.append(voices.choice()))
            thread.start()
            thread.join()

            async def other() -> object:
                return voices.choice()

            assert asyncio.run(other()) == "whisper"
        assert seen == [None]

    def test_switching_tells_the_caches(self) -> None:
        voices = _voices(SOFT, WHISPER)
        calls: list[object] = []
        assert voices.on_switch(lambda: calls.append(voices.choice())) is not None
        with voices.use("whisper"):
            pass
        voices.use("soft")
        voices.use(None)
        assert calls == ["whisper", "whisper", None, "soft", None]


class TestReports:
    def test_report(self) -> None:
        voices = _voices(LOUD, SOFT)
        assert voices.report() == {
            "capability": "speech", "registry": "svg.registry.voice", "chosen": None, "active": "soft",
            "backends": [{"name": "loud", "title": "Loud", "ready": False},
                         {"name": "soft", "title": "Soft", "ready": True}]}
        internal: Backends[Voice] = Backends("voice", capability="speech", order=(), adds="the voice list",
                                             listed=False)
        assert internal.report()["registry"] is None

    def test_unlisted_registries_stay_out_of_the_doctor(self) -> None:
        voices = _voices(SOFT)
        assert voices not in BACKEND_KINDS
        assert [kind.capability for kind in backend_kinds()] == ["drawing", "video"]

    def test_catalog(self) -> None:
        voices = _voices(LOUD, SOFT)
        catalog = BackendCatalog(voices)
        assert catalog.soft is SOFT and catalog.order == ["loud", "soft"] and not hasattr(catalog, "register")
        with catalog.use("soft"):
            assert catalog.chosen == "soft"
        assert catalog.chosen is None
