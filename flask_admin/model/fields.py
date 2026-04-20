import itertools
import typing as t

from wtforms import Field
from wtforms.fields import FieldList
from wtforms.fields import FormField
from wtforms.fields import SelectFieldBase
from wtforms.form import BaseForm
from wtforms.utils import unset_value
from wtforms.utils import UnsetValue
from wtforms.validators import ValidationError

from flask_admin._compat import iteritems
from flask_admin._types import T_AJAX_MODEL_LOADER
from flask_admin._types import T_VALIDATOR

from ..form import RenderTemplateWidget
from .widgets import AjaxSelect2Widget
from .widgets import InlineFieldListWidget
from .widgets import InlineFormWidget


class InlineFieldList(FieldList):  # type: ignore[type-arg]
    widget: RenderTemplateWidget = InlineFieldListWidget()  # type: ignore[assignment]

    def __init__(self, *args: t.Any, **kwargs: t.Any) -> None:
        super().__init__(*args, **kwargs)

    def __call__(self, **kwargs: t.Any) -> str:  # type: ignore[override]
        # Create template
        meta = getattr(self, "meta", None)
        if meta:
            template = self.unbound_field.bind(
                form=None,  # type: ignore[arg-type]
                name="",
                _meta=meta,
            )
        else:
            template = self.unbound_field.bind(
                form=None,  # type: ignore[arg-type]
                name="",
            )
        # Small hack to remove separator from FormField
        if isinstance(template, FormField):
            template.separator = ""

        template.process(None)

        return self.widget(
            self, template=template, check=self.display_row_controls, **kwargs
        )

    def display_row_controls(self, field: "InlineModelFormField") -> bool:
        pass

    def process(
        self,
        formdata: dict[str, str] | None,  # type: ignore[override]
        data: UnsetValue | list[t.Any] = unset_value,
        extra_filters: t.Any = None,
    ) -> None:
        pass

    def validate(
        self,
        form: BaseForm,
        extra_validators: tuple[t.Any] = tuple(),  # type: ignore[override, assignment]
    ) -> bool:
        """
        Validate this FieldList.

        Note that FieldList validation differs from normal field validation in
        that FieldList validates all its enclosed fields first before running any
        of its own validators.
        """
        self.errors: list[t.Any] = []

        # Run validators on all entries within
        for subfield in self.entries:
            if not self.should_delete(subfield) and not subfield.validate(form):
                self.errors.append(subfield.errors)

        chain = itertools.chain(self.validators, extra_validators)
        self._run_validation_chain(form, chain)  # type: ignore[attr-defined]

        return len(self.errors) == 0

    def should_delete(self, field: Field) -> bool:
        return getattr(field, "_should_delete", False)

    def populate_obj(self, obj: t.Any, name: str) -> None:
        values = getattr(obj, name, None)
        try:
            ivalues = iter(values)  # type: ignore[arg-type]
        except TypeError:
            ivalues = iter([])

        candidates = itertools.chain(ivalues, itertools.repeat(None))
        _fake = type("_fake", (object,), {})

        output = []
        for field, data in zip(self.entries, candidates, strict=False):
            if not self.should_delete(field):
                fake_obj = _fake()
                fake_obj.data = data
                field.populate_obj(fake_obj, "data")
                output.append(fake_obj.data)

        setattr(obj, name, output)


class InlineFormField(FormField):  # type: ignore[type-arg]
    """
    Inline version of the ``FormField`` widget.
    """

    widget = InlineFormWidget()  # type: ignore[assignment]


class InlineModelFormField(FormField):  # type: ignore[type-arg]
    """
    Customized ``FormField``.

    Excludes model primary key from the `populate_obj` and
    handles `should_delete` flag.
    """

    widget = InlineFormWidget()  # type: ignore[assignment]

    def __init__(
        self,
        form_class: type[BaseForm],
        pk: str,
        form_opts: t.Any = None,
        **kwargs: t.Any,
    ) -> None:
        super().__init__(form_class, **kwargs)

        self._pk = pk
        self.form_opts = form_opts

    def get_pk(self) -> tuple[t.Any, ...] | t.Any:
        if isinstance(self._pk, tuple | list):
            return tuple(getattr(self.form, pk).data for pk in self._pk)

        return getattr(self.form, self._pk).data

    def populate_obj(self, obj: t.Any, name: str) -> None:
        for name, field in iteritems(self.form._fields):
            if name != self._pk:
                field.populate_obj(obj, name)


class AjaxSelectField(SelectFieldBase):
    """
    Ajax Model Select Field
    """

    widget = AjaxSelect2Widget()  # type: ignore[assignment]

    separator = ","

    def __init__(
        self,
        loader: T_AJAX_MODEL_LOADER,
        label: str | None = None,
        validators: t.Sequence[T_VALIDATOR] | None = None,
        allow_blank: bool = False,
        blank_text: str = "",
        **kwargs: t.Any,
    ) -> None:
        super().__init__(
            label,
            validators,  # type:ignore[arg-type]
            **kwargs,
        )
        self.loader = loader

        self.allow_blank = allow_blank
        self.blank_text = blank_text

    def _get_data(self) -> t.Any:
        pass

    def _set_data(self, data: t.Any) -> None:
        pass

    data = property(_get_data, _set_data)

    def _format_item(self, item: t.Any) -> tuple[str, str, bool]:
        pass

    def process_formdata(self, valuelist: t.Sequence[str | None] | None) -> None:
        pass

    def pre_validate(self, form: BaseForm) -> None:
        pass


class AjaxSelectMultipleField(AjaxSelectField):
    """
    Ajax-enabled model multi-select field.
    """

    widget = AjaxSelect2Widget(multiple=True)

    def __init__(
        self,
        loader: T_AJAX_MODEL_LOADER,
        label: str | None = None,
        validators: t.Sequence[T_VALIDATOR] | None = None,
        default: t.Any = None,
        **kwargs: t.Any,
    ) -> None:
        if default is None:
            default = []

        super().__init__(loader, label, validators, default=default, **kwargs)
        self._invalid_formdata = False

    def _get_data(self) -> t.Any:
        pass

    def _set_data(self, data: t.Any) -> None:
        pass

    data = property(_get_data, _set_data)

    def process_formdata(
        self,
        valuelist: t.Sequence[str],  # type: ignore[override]
    ) -> None:
        pass

    def pre_validate(self, form: BaseForm) -> None:
        pass
