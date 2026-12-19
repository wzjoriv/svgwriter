"""
Theme expressions: text values that start with ``=``, and their evaluation.

Evaluation walks the parsed tree with a fixed set of operators and the functions of
``_functions.FUNCTIONS``; nothing in an expression reaches Python's ``eval``, attributes or imports.
"""

from __future__ import annotations

from collections.abc import Callable

from ...errors import ThemeError
from ..color.color import Color
from ._constants import ABSOLUTE_UNITS, COMPARISONS, CONDITIONAL, EXPRESSION_MARK, LENGTH_UNIT, UNIT_DIGITS
from ._functions import FUNCTIONS, Value, current, kind
from ._lexer import ExpressionError
from ._parser import Binary, Call, Literal, Node, Reference, Unary, check_magnitude, parse

__all__ = ["Lookup", "evaluate", "is_expression"]

Lookup = Callable[[str], object]
"""Resolves a reference path such as ``"palette.primary"`` to its value."""


def is_expression(text: str) -> bool:
    """Whether a text value is an expression: it starts with ``=``, like a spreadsheet formula.

    Anything else is never evaluated: a color, a lone ``{reference}``, or CSS text with its
    references filled in.

    Parameters
    ----------
    text : str
        The value.

    Returns
    -------
    bool
        True for an expression.

    Examples
    --------
    >>> from svgwriter.model.theme._expression import is_expression
    >>> is_expression("=readable({palette.primary})"), is_expression(" = {fonts.sizes.text} * 1.5")
    (True, True)
    >>> is_expression("12px/1.5 serif"), is_expression("{palette.primary}"), is_expression("-0.02em")
    (False, False, False)
    """
    return text.lstrip().startswith(EXPRESSION_MARK)


def _number(value: Value, operator: str) -> float:
    if kind(value) != "number":
        raise ExpressionError(f"{operator} needs numbers, got {kind(value)}")
    return value  # type: ignore[return-value]


def _condition(value: Value, operator: str) -> bool:
    if not isinstance(value, bool):
        raise ExpressionError(f"{operator} needs conditions, got {kind(value)}")
    return value


def _arithmetic(operator: str, left: float, right: float) -> float:
    if operator == "+":
        return left + right
    if operator == "-":
        return left - right
    if operator == "*":
        return left * right
    if right == 0:
        raise ExpressionError("division by zero")
    return left / right


def _compare(operator: str, left: Value, right: Value) -> bool:
    if operator in ("==", "!="):
        if kind(left) != kind(right):
            raise ExpressionError(f"cannot compare {kind(left)} with {kind(right)}")
        return (left == right) == (operator == "==")
    first, second = _number(left, operator), _number(right, operator)
    if operator == "<":
        return first < second
    if operator == "<=":
        return first <= second
    if operator == ">":
        return first > second
    return first >= second


def _units(node: Node) -> list[str]:
    """The units written after numbers in *node*, in reading order."""
    if isinstance(node, Literal):
        return [node.unit] if node.unit else []
    if isinstance(node, Unary):
        return _units(node.operand)
    if isinstance(node, Binary):
        return _units(node.left) + _units(node.right)
    if isinstance(node, Call):
        return [unit for argument in node.arguments for unit in _units(argument)]
    return []


def _target_unit(units: list[str]) -> str:
    """The unit an expression computes in: its one relative unit, or the first absolute unit other than px.

    Only px (or none) gives ``""``: plain numbers, as before units. Raises ExpressionError for a relative unit
    mixed with another unit, which no conversion relates.
    """
    distinct = list(dict.fromkeys(units))
    relative = [unit for unit in distinct if unit not in ABSOLUTE_UNITS]
    if relative:
        if len(distinct) > 1:
            raise ExpressionError(f"cannot mix units {distinct[0]!r} and {distinct[1]!r}")
        return relative[0]
    return next((unit for unit in distinct if unit != LENGTH_UNIT), "")


class _Evaluator:
    __slots__ = ("_lookup", "_unit")

    def __init__(self, lookup: Lookup, unit: str = "") -> None:
        self._lookup = lookup
        self._unit = unit

    def run(self, node: Node) -> Value:
        if isinstance(node, Literal):
            if node.unit and self._unit and node.unit != self._unit:
                from ..units.lengths import Length

                return Length(float(node.value), node.unit).to(self._unit).value  # type: ignore[arg-type]
            return node.value
        if isinstance(node, Reference):
            return self._reference(node.path)
        if isinstance(node, Unary):
            operand = self.run(node.operand)
            if node.operator == "not":
                return not _condition(operand, "not")
            return -_number(operand, "-")
        if isinstance(node, Binary):
            return self._binary(node)
        return self._call(node)

    def _reference(self, path: str) -> Value:
        value = self._lookup(path)
        if isinstance(value, (bool, int, float, str, Color)):
            return value
        raise ExpressionError(f"{{{path}}} is not a number, text or color")

    def _binary(self, node: Binary) -> Value:
        if node.operator in ("and", "or"):
            left = _condition(self.run(node.left), node.operator)
            if left == (node.operator == "or"):
                return left
            return _condition(self.run(node.right), node.operator)
        left, right = self.run(node.left), self.run(node.right)
        if node.operator in COMPARISONS:
            return _compare(node.operator, left, right)
        result = _arithmetic(node.operator, _number(left, node.operator), _number(right, node.operator))
        return check_magnitude(result)

    def _call(self, node: Call) -> Value:
        if node.name == CONDITIONAL:
            test = _condition(self.run(node.arguments[0]), f"{CONDITIONAL}()")
            return self.run(node.arguments[1 if test else 2])
        arguments = [self.run(argument) for argument in node.arguments]
        try:
            return FUNCTIONS[current(node.name)].call(arguments)
        except ExpressionError as error:
            raise ExpressionError(f"{node.name}(): {error}") from None
        except (ArithmeticError, TypeError, ValueError) as error:
            raise ExpressionError(f"{node.name}(): {error}") from None


def evaluate(text: str, lookup: Lookup, where: str) -> Value:
    """Evaluate the expression *text*, resolving references with *lookup*.

    Parameters
    ----------
    text : str
        The expression, starting with ``=``.
    lookup : callable
        Takes a reference path such as ``"palette.primary"`` and returns its value, raising
        ThemeError if it names nothing.
    where : str
        The key path of the value, such as ``"palette.on_primary"``, for messages.

    Returns
    -------
    bool or int or float or str or Color
        The value. A number computed with a unit comes back as CSS text: ``"=1mm * 2"`` gives ``"2mm"``.

    Raises
    ------
    ThemeError
        If the expression is malformed, too large, or fails; the message starts with *where*.

    Examples
    --------
    >>> from svgwriter.model.theme._expression import evaluate
    >>> evaluate("=max({fonts.sizes.text} * 1.5, 12)", lambda path: 14.0, "roles.badge.font-size")
    21.0
    """
    try:
        tree = parse(text.lstrip().removeprefix(EXPRESSION_MARK).strip())
        unit = _target_unit(_units(tree))
        result = _Evaluator(lookup, unit).run(tree)
    except ExpressionError as error:
        raise ThemeError(f"{where}: {error}") from None
    except RecursionError:
        raise ThemeError(f"{where}: nested too deeply") from None
    if unit and kind(result) == "number":
        return f"{round(result, UNIT_DIGITS):g}{unit}"  # type: ignore[arg-type]
    return result
