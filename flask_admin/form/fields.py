import datetime
import json
import re
import time
import typing as t
from enum import Enum

from wtforms import fields
from wtforms.form import BaseForm

from flask_admin._compat import _iter_choices_wtforms_compat
from flask_admin._compat import as_unicode
from flask_admin._compat import text_type
from flask_admin.babel import gettext

from .._types import T_ITER_CHOICES
from .._types import T_TRANSLATABLE
from .._types import T_VALIDATOR
from . import widgets as admin_widgets

"""
An understanding of WTForms's Custom Widgets is helpful for understanding this code:
https://wtforms.readthedocs.io/widgets/#custom-widgets
"""

__all__ = [
    "DateTimeField",
    "TimeField",
    "Select2Field",
    "Select2TagsField",
    "JSONField",
]


class DateTimeField(fields.DateTimeField):
    """
    Allows modifying the datetime format of a DateTimeField using form_args.
    """

    widget = admin_widgets.DateTimePickerWidget()

    def __init__(
        self,
        label: T_TRANSLATABLE | None = None,
        validators: list[T_VALIDATOR] | None = None,
        format: str | None = None,
        **kwargs: t.Any,
    ) -> None:
        """
        Constructor

        :param label:
            Label
        :param validators:
            Field validators
        :param format:
            Format for text to date conversion. Defaults to '%Y-%m-%d %H:%M:%S'
        :param kwargs:
            Any additional parameters
        """
        super().__init__(label, validators, format or "%Y-%m-%d %H:%M:%S", **kwargs)


class TimeField(fields.Field):
    """
    A text field which stores a `datetime.time` object.
    Accepts time string in multiple formats: 20:10, 20:10:00, 10:00 am, 9:30pm, etc.
    """

    widget = admin_widgets.TimePickerWidget()

    def __init__(
        self,
        label: T_TRANSLATABLE | None = None,
        validators: list[T_VALIDATOR] | None = None,
        formats: t.Iterable[str] | None = None,
        default_format: str | None = None,
        widget_format: t.Any = None,
        **kwargs: t.Any,
    ) -> None:
        """
        Constructor

        :param label:
            Label
        :param validators:
            Field validators
        :param formats:
            Supported time formats, as a enumerable.
        :param default_format:
            Default time format. Defaults to '%H:%M:%S'
        :param kwargs:
            Any additional parameters
        """
        super().__init__(label, validators, **kwargs)

        self.formats = formats or (
            "%H:%M:%S",
            "%H:%M",
            "%I:%M:%S%p",
            "%I:%M%p",
            "%I:%M:%S %p",
            "%I:%M %p",
        )

        self.default_format = default_format or "%H:%M:%S"

    def _value(self) -> str:
        pass

    def process_formdata(self, valuelist: t.Iterable[str]) -> None:
        pass


class Select2Field(fields.SelectField):
    """
    `Select2 <https://github.com/ivaynberg/select2>`_ styled select widget.

    You must include select2.js, form-x.x.x.js and select2 stylesheet for it to
    work.
    """

    widget = admin_widgets.Select2Widget()

    def __init__(
        self,
        label: T_TRANSLATABLE | None = None,
        validators: list[T_VALIDATOR] | None = None,
        coerce: t.Callable[[t.Any], t.Any] = text_type,
        choices: tuple[str, ...] | Enum | None = None,
        allow_blank: bool = False,
        blank_text: T_TRANSLATABLE | None = None,
        **kwargs: t.Any,
    ) -> None:
        super().__init__(
            label,
            validators,
            coerce,
            choices,  # type: ignore[arg-type]
            **kwargs,
        )
        self.allow_blank = allow_blank
        self.blank_text = blank_text or " "

    def iter_choices(self) -> t.Iterator[T_ITER_CHOICES]:  # type: ignore[override]
        pass

    def process_data(self, value: t.Any) -> None:
        pass

    def process_formdata(self, valuelist: t.Sequence[str] | None) -> None:
        pass

    def pre_validate(self, form: BaseForm) -> None:
        pass


class Select2TagsField(fields.StringField):
    """`Select2Tags <http://ivaynberg.github.com/select2/#tags>`_ styled text field.

    You must include select2.js, form-x.x.x.js and select2 stylesheet for it to work.
    """

    widget = admin_widgets.Select2TagsWidget()
    _strip_regex = re.compile(
        r"#\d+(?:(,)|\s$)"
    )  # e.g., 'tag#123, anothertag#425 ' => 'tag, anothertag'

    def __init__(
        self,
        label: T_TRANSLATABLE | None = None,
        validators: list[T_VALIDATOR] | None = None,
        save_as_list: bool = False,
        coerce: t.Callable[[t.Any], t.Any] = text_type,
        allow_duplicates: bool = False,
        **kwargs: t.Any,
    ) -> None:
        """Initialization

        :param save_as_list:
            If `True` then populate ``obj`` using list else string
        :param allow_duplicates:
            If `True` then duplicate tags are allowed in the field.
        """
        self.save_as_list = save_as_list
        self.allow_duplicates = allow_duplicates
        self.coerce = coerce

        super().__init__(label, validators, **kwargs)

    def process_formdata(self, valuelist: t.Sequence[str] | None = None) -> None:
        pass

    def _value(self) -> str:
        pass


class JSONField(fields.TextAreaField):
    def _value(self) -> str:
        pass

    def process_formdata(self, valuelist: t.Sequence[str] | None) -> None:
        pass
