import json
import typing as t
from enum import Enum

from markupsafe import Markup

from flask_admin._compat import text_type
from flask_admin._types import T_COLUMN_TYPE_FORMATTERS
from flask_admin._types import T_MODEL_VIEW


def null_formatter(view: T_MODEL_VIEW, value: t.Any, name: str) -> str:
    """
    Return `NULL` as the string for `None` value

    :param value:
        Value to check
    """
    pass


def empty_formatter(view: T_MODEL_VIEW, value: t.Any, name: str) -> str:
    """
    Return empty string for `None` value

    :param value:
        Value to check
    """
    pass


def bool_formatter(view: T_MODEL_VIEW, value: t.Any, name: str) -> str:
    """
    Return check icon if value is `True` or empty string otherwise.

    :param value:
        Value to check
    """
    pass


def list_formatter(view: T_MODEL_VIEW, values: t.Iterable[t.Any], name: str) -> str:
    """
    Return string with comma separated values

    :param values:
        Value to check
    """
    return ", ".join(text_type(v) for v in values)


def enum_formatter(view: T_MODEL_VIEW, value: Enum, name: str) -> str:
    """
    Return the name of the enumerated member.

    :param value:
        Value to check
    """
    pass


def dict_formatter(view: T_MODEL_VIEW, value: t.Any, name: str) -> str:
    """
    Removes unicode entities when displaying dict as string. Also unescapes
    non-ASCII characters stored in the JSON.

    :param value:
        Dict to convert to string
    """
    pass


BASE_FORMATTERS: T_COLUMN_TYPE_FORMATTERS = {
    type(None): empty_formatter,
    bool: bool_formatter,
    list: list_formatter,
    dict: dict_formatter,
}

EXPORT_FORMATTERS: T_COLUMN_TYPE_FORMATTERS = {
    type(None): empty_formatter,
    list: list_formatter,
    dict: dict_formatter,
}

DETAIL_FORMATTERS: T_COLUMN_TYPE_FORMATTERS = {
    type(None): empty_formatter,
    list: list_formatter,
    dict: dict_formatter,
}

BASE_FORMATTERS[Enum] = enum_formatter
EXPORT_FORMATTERS[Enum] = enum_formatter
DETAIL_FORMATTERS[Enum] = enum_formatter
