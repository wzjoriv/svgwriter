from __future__ import annotations

from pathlib import Path
from textwrap import dedent

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "scripts"
SAMPLES = [ROOT / "vecscript" / "formats" / "export", ROOT / "vecscript" / "model" / "color"]
FUTURE = "from __future__ import annotations\n\n"


@pytest.fixture
def order(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return pytest.importorskip("vecscript_tools._order")


def module(text: str) -> str:
    return dedent(text).lstrip("\n")


def names(source: str) -> list[str]:
    import ast

    found = []
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            found.append(node.name)
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            found.append(node.targets[0].id)
    return found


def test_private_function_moves_below_public(order) -> None:
    source = module('''
        """Doc."""

        import os


        def _helper():
            return os.sep


        def api():
            return _helper()
        ''')
    result = order.reorder(source)
    assert names(result) == ["api", "_helper"]
    assert result == module('''
        """Doc."""

        import os


        def api():
            return _helper()


        def _helper():
            return os.sep
        ''')


def test_ordered_module_is_unchanged(order) -> None:
    source = module('''
        def api():
            return _helper()


        def _helper():
            return 1
        ''')
    assert order.reorder(source) == source


def test_decorator_helper_stays_above(order) -> None:
    source = module('''
        def _other():
            pass


        def _wrap(function):
            return function


        @_wrap
        def api():
            pass
        ''')
    assert names(order.reorder(source)) == ["_wrap", "api", "_other"]


def test_default_value_stays_above(order) -> None:
    source = module('''
        def _other():
            pass


        _missing = object()


        def api(value=_missing):
            return value
        ''')
    assert names(order.reorder(source)) == ["_missing", "api", "_other"]


def test_class_base_and_class_body_stay_above(order) -> None:
    source = module('''
        class _Base:
            pass


        def _make():
            return 1


        def _later():
            pass


        class Api(_Base):
            size = _make()
        ''')
    assert names(order.reorder(source)) == ["_Base", "_make", "Api", "_later"]


def test_annotations_count_only_without_future_import(order) -> None:
    body = module('''
        class _Kind:
            pass


        def api(value: _Kind) -> None:
            pass
        ''')
    assert names(order.reorder(body)) == ["_Kind", "api"]
    assert names(order.reorder(FUTURE + body)) == ["api", "_Kind"]


def test_module_level_call_keeps_what_it_uses(order) -> None:
    source = module('''
        def _make():
            return {}


        def _unused():
            pass


        TABLE = _make()


        def api():
            return TABLE
        ''')
    assert names(order.reorder(source)) == ["_make", "TABLE", "api", "_unused"]
    assert order.pulled(source) == ["_make"]


def test_registration_call_stays_with_preceding_unit(order) -> None:
    source = module('''
        def _helper():
            pass


        def api():
            pass


        api.__doc__ = "Generated."
        ''')
    result = order.reorder(source)
    assert result.index('api.__doc__ = "Generated."') < result.index("def _helper")


def test_side_effects_keep_their_order(order) -> None:
    source = module('''
        @register
        def _first():
            pass


        @register
        def second():
            pass
        ''')
    assert order.reorder(source) == source


def test_private_table_of_private_functions_sinks(order) -> None:
    source = module('''
        def _a():
            pass


        _TABLE = {"a": _a}


        def api(key):
            return _TABLE[key]()
        ''')
    assert names(order.reorder(source)) == ["api", "_a", "_TABLE"]


def test_private_constant_stays_in_place(order) -> None:
    source = module('''
        def api():
            return _LIMIT


        _LIMIT = 3


        def other():
            pass
        ''')
    assert order.reorder(source) == source


def test_overloads_stay_attached(order) -> None:
    source = FUTURE + module('''
        from typing import overload


        def _helper():
            pass


        @overload
        def api(value: int) -> int: ...
        @overload
        def api(value: str) -> str: ...
        def api(value):
            return value
        ''')
    result = order.reorder(source)
    assert names(result) == ["api", "api", "api", "_helper"]
    assert "def api(value: int) -> int: ...\n@overload\ndef api(value: str) -> str: ...\ndef api(value):" in result


def test_comments_travel_with_their_unit(order) -> None:
    source = module('''
        # Why the helper exists.
        def _helper():
            pass
            # trailing note inside the helper


        def api():
            pass
        ''')
    assert order.reorder(source) == module('''
        def api():
            pass


        # Why the helper exists.
        def _helper():
            pass
            # trailing note inside the helper
        ''')


def test_type_checking_block_and_imports_are_barriers(order) -> None:
    source = FUTURE + module('''
        from typing import TYPE_CHECKING


        def _a():
            pass


        if TYPE_CHECKING:
            from os import PathLike


        def _b():
            pass


        def b():
            pass
        ''')
    result = order.reorder(source)
    assert names(result) == ["_a", "b", "_b"]
    assert result.index("def _a") < result.index("if TYPE_CHECKING") < result.index("def b")


def test_main_guard_stays_last(order) -> None:
    source = module('''
        def _helper():
            pass


        def main():
            _helper()


        if __name__ == "__main__":
            main()
        ''')
    result = order.reorder(source)
    assert names(result) == ["main", "_helper"]
    assert result.endswith('if __name__ == "__main__":\n    main()\n')


def test_module_hooks_end_the_public_group(order) -> None:
    source = module('''
        def __getattr__(name):
            raise AttributeError(name)


        def _helper():
            pass


        def api():
            pass
        ''')
    assert names(order.reorder(source)) == ["api", "__getattr__", "_helper"]


def test_names_in_all_count_as_public(order) -> None:
    source = module('''
        __all__ = ["_exported"]


        def _helper():
            pass


        def _exported():
            pass
        ''')
    assert names(order.reorder(source)) == ["__all__", "_exported", "_helper"]


def test_crlf_line_endings_are_kept(order) -> None:
    source = "def _helper():\r\n    pass\r\n\r\n\r\ndef api():\r\n    pass\r\n"
    result = order.reorder(source)
    assert result == "def api():\r\n    pass\r\n\r\n\r\ndef _helper():\r\n    pass\r\n"


def test_missing_final_newline_is_kept(order) -> None:
    source = "def _helper():\n    pass\n\n\ndef api():\n    pass"
    assert order.reorder(source) == "def api():\n    pass\n\n\ndef _helper():\n    pass"


def test_statements_sharing_a_line_are_refused(order) -> None:
    with pytest.raises(order.OrderError, match="share line"):
        order.reorder("def _a():\n    pass\n\n\nx = 1; y = 2\n")


def test_write_keeps_encoding_and_line_endings(order, tmp_path) -> None:
    path = tmp_path / "legacy.py"
    path.write_bytes("# -*- coding: latin-1 -*-\r\ndef _h():\r\n    return 'é'\r\n\r\n\r\ndef api():\r\n    pass\r\n"
                     .encode("latin-1"))
    assert order.write([path]) == [path]
    assert path.read_bytes() == ("# -*- coding: latin-1 -*-\r\ndef api():\r\n    pass\r\n\r\n\r\ndef _h():\r\n"
                                 "    return 'é'\r\n").encode("latin-1")
    assert order.write([path]) == []


def test_check_reports_modules_out_of_order(order, tmp_path) -> None:
    (tmp_path / "ordered.py").write_text("def api():\n    pass\n", encoding="utf-8")
    (tmp_path / "mixed.py").write_text("def _h():\n    pass\n\n\ndef api():\n    pass\n", encoding="utf-8")
    found = order.check([tmp_path])
    assert [(finding.path.name, finding.problem) for finding in found] == [("mixed.py", "order")]
    assert str(found[0]).startswith("order: ")


def test_reorder_is_idempotent(order) -> None:
    for path in sorted(path for folder in SAMPLES for path in folder.rglob("*.py")):
        once = order.reorder(order._read(path)[0])
        assert order.reorder(once) == once, path


@pytest.mark.skip(reason="enabled after the repo-wide reorder")
def test_package_modules_are_in_order(order) -> None:
    found = order.check()
    assert not found, "run: python scripts/dev.py vecscript order write\n" + "\n".join(map(str, found))
