import decimal
import typing as t

from bson import ObjectId
from mongoengine import ListField
from mongoengine import ReferenceField
from mongoengine.base import BaseDocument
from mongoengine.base import DocumentMetaclass
from mongoengine.base import get_document
from mongoengine.queryset import DoesNotExist
from wtforms import fields
from wtforms import validators

from flask_admin import form
from flask_admin._compat import _iter_choices_wtforms_compat
from flask_admin._compat import iteritems
from flask_admin.form.validators import FieldListInputRequired
from flask_admin.model.fields import AjaxSelectField
from flask_admin.model.fields import AjaxSelectMultipleField
from flask_admin.model.fields import InlineFieldList
from flask_admin.model.form import FieldPlaceholder

from .fields import ModelFormField
from .fields import MongoFileField
from .fields import MongoImageField
from .subdoc import EmbeddedForm


class QuerySetSelectField(fields.SelectFieldBase):
    """
    Given a QuerySet either at initialization or inside a view, will display a
    select drop-down field of choices. The `data` property actually will
    store/keep an ORM model instance, not the ID. Submitting a choice which is
    not in the queryset will result in a validation error.

    Specifying `label_attr` in the constructor will use that property of the
    model instance for display in the list, else the model object's `__str__`
    or `__unicode__` will be used.

    If `allow_blank` is set to `True`, then a blank choice will be added to the
    top of the list. Selecting this choice will result in the `data` property
    being `None`.  The label for the blank choice can be set by specifying the
    `blank_text` parameter.
    """

    widget = form.Select2Widget()

    def __init__(
        self,
        label="",
        validators=None,
        queryset=None,
        label_attr="",
        allow_blank=False,
        blank_text="---",
        label_modifier=None,
        **kwargs,
    ):
        """Init docstring placeholder."""

        super().__init__(label, validators, **kwargs)
        self.label_attr = label_attr
        self.allow_blank = allow_blank
        self.blank_text = blank_text
        self.label_modifier = label_modifier
        self.queryset = queryset

    def iter_choices(self):
        """
        Provides data for choice widget rendering. Must return a sequence or
        iterable of (value, label, selected) tuples.
        """
        pass

    def process_formdata(self, valuelist):
        """
        Process data received over the wire from a form.

        This will be called during form construction with data supplied
        through the `formdata` argument.

        :param valuelist: A list of strings to process.
        """
        pass

    def pre_validate(self, form):
        """
        Field-level validation. Runs before any other validators.

        :param form: The form the field belongs to.
        """
        pass

    def _is_selected(self, item):
        pass


class QuerySetSelectMultipleField(QuerySetSelectField):
    """Same as :class:`QuerySetSelectField` but with multiselect options."""

    widget = form.Select2Widget(multiple=True)

    def __init__(
        self,
        label="",
        validators=None,
        queryset=None,
        label_attr="",
        allow_blank=False,
        blank_text="---",
        **kwargs,
    ):
        super().__init__(
            label, validators, queryset, label_attr, allow_blank, blank_text, **kwargs
        )

    def process_formdata(self, valuelist):
        """
        Process data received over the wire from a form.

        This will be called during form construction with data supplied
        through the `formdata` argument.

        :param valuelist: A list of strings to process.
        """
        pass

    def _is_selected(self, item):
        pass


class ModelSelectField(QuerySetSelectField):
    """
    Like a QuerySetSelectField, except takes a model class instead of a
    queryset and lists everything in it.
    """

    def __init__(self, label="", validators=None, model=None, **kwargs):
        queryset = kwargs.pop("queryset", model.objects)
        super().__init__(label, validators, queryset=queryset, **kwargs)


class ModelSelectMultipleField(QuerySetSelectMultipleField):
    """
    Allows multiple select
    """

    def __init__(self, label="", validators=None, model=None, **kwargs):
        queryset = kwargs.pop("queryset", model.objects)
        super().__init__(label, validators, queryset=queryset, **kwargs)


class CustomModelConverter:
    """
    Customized MongoEngine form conversion class.

    Injects various Flask-Admin widgets and handles lists with
    customized InlineFieldList field.
    """

    def __init__(self, view):
        self.view = view
        self.converters = {
            "StringField": self.conv_String,
            "URLField": self.conv_URL,
            "EmailField": self.conv_Email,
            "IntField": self.conv_Int,
            "FloatField": self.conv_Float,
            "DecimalField": self.conv_Decimal,
            "BooleanField": self.conv_Boolean,
            "DateField": self.conv_Date,
            "BinaryField": self.conv_Binary,
            "DictField": self.conv_Dict,
            "SortedListField": self.conv_SortedList,
            "GeoPointField": self.conv_GeoLocation,
            "ObjectIdField": self.conv_ObjectId,
            "GenericReferenceField": self.conv_GenericReference,
            "DateTimeField": self.conv_DateTime,
            "ListField": self.conv_List,
            "EmbeddedDocumentField": self.conv_EmbeddedDocument,
            "ReferenceField": self.conv_Reference,
            "FileField": self.conv_File,
            "ImageField": self.conv_image,
        }

    def _get_field_override(self, name):
        form_overrides = getattr(self.view, "form_overrides", None)

        if form_overrides:
            return form_overrides.get(name)

        return None

    def _get_subdocument_config(self, name):
        pass

    def _convert_choices(self, choices):
        for c in choices:
            if isinstance(c, tuple):
                yield c
            else:
                yield (c, c)

    def clone_converter(self, view):
        pass

    def convert(self, model, field, field_args):
        # Check if it is overridden field
        if isinstance(field, FieldPlaceholder):
            return form.recreate_field(field.field)

        kwargs = {
            "label": getattr(field, "verbose_name", None),
            "description": getattr(field, "help_text", ""),
            "validators": [],
            "filters": [],
            "default": field.default,
        }

        if field_args:
            kwargs.update(field_args)

        if kwargs["validators"]:
            # Create a copy of the list since we will be modifying it.
            kwargs["validators"] = list(kwargs["validators"])

        if field.required:
            if isinstance(field, ListField):
                kwargs["validators"].append(FieldListInputRequired())
            else:
                kwargs["validators"].append(validators.InputRequired())
        elif not isinstance(field, ListField):
            kwargs["validators"].append(validators.Optional())

        ftype = type(field).__name__

        if field.choices:
            kwargs["choices"] = list(self._convert_choices(field.choices))

            if ftype in self.converters:
                kwargs["coerce"] = self.coerce(ftype)
            if kwargs.pop("multiple", False):
                return fields.SelectMultipleField(**kwargs)
            return fields.SelectField(**kwargs)

        ftype = type(field).__name__

        if hasattr(field, "to_form_field"):
            return field.to_form_field(model, kwargs)

        override = self._get_field_override(field.name)
        if override:
            return override(**kwargs)

        if ftype in self.converters:
            return self.converters[ftype](model, field, kwargs)

    @classmethod
    def _string_common(cls, model, field, kwargs):
        pass

    @classmethod
    def _number_common(cls, model, field, kwargs):
        pass

    # Converters
    def conv_String(self, model, field, kwargs):
        pass

    def conv_URL(self, model, field, kwargs):
        pass

    def conv_Email(self, model, field, kwargs):
        pass

    def conv_Int(self, model, field, kwargs):
        pass

    def conv_Float(self, model, field, kwargs):
        pass

    def conv_Decimal(self, model, field, kwargs):
        pass

    def conv_Boolean(self, model, field, kwargs):
        pass

    def conv_Date(self, model, field, kwargs):
        pass

    def conv_Binary(self, model, field, kwargs):
        # TODO: may be set file field that will save file`s data to MongoDB
        pass

    def conv_Dict(self, model, field, kwargs):
        pass

    def conv_SortedList(self, model, field, kwargs):
        # TODO: sort functionality, may be need sortable widget
        pass

    def conv_GeoLocation(self, model, field, kwargs):
        # TODO: create geo field and widget (also GoogleMaps)
        pass

    def conv_ObjectId(self, model, field, kwargs):
        pass

    def conv_GenericReference(self, model, field, kwargs):
        pass

    # Existing converters

    def conv_DateTime(self, model, field, kwargs):
        pass

    def conv_List(self, model, field, kwargs):
        pass

    def conv_EmbeddedDocument(self, model, field, kwargs):
        # FormField does not support validators
        pass

    def conv_Reference(self, model, field, kwargs):
        pass

    def conv_File(self, model, field, kwargs):
        pass

    def conv_image(self, model, field, kwargs):
        pass

    def coerce(self, field_type):
        coercions = {
            "IntField": int,
            "BooleanField": bool,
            "FloatField": float,
            "DecimalField": decimal.Decimal,
            "ObjectIdField": ObjectId,
        }
        return coercions.get(field_type, str)


def get_form(
    model,
    converter,
    base_class=form.BaseForm,
    only=None,
    exclude=None,
    field_args=None,
    extra_fields=None,
):
    """
    Create a wtforms Form for a given mongoengine Document schema::

        from flask_mongoengine.wtf import model_form
        from myproject.myapp.schemas import Article
        ArticleForm = model_form(Article)

    :param model:
        A mongoengine Document schema class
    :param base_class:
        Base form class to extend from. Must be a ``wtforms.Form`` subclass.
    :param only:
        An optional iterable with the property names that should be included in
        the form. Only these properties will have fields.
    :param exclude:
        An optional iterable with the property names that should be excluded
        from the form. All other properties will have fields.
    :param field_args:
        An optional dictionary of field names mapping to keyword arguments used
        to construct each field object.
    :param converter:
        A converter to generate the fields based on the model properties. If
        not set, ``ModelConverter`` is used.
    """

    if isinstance(model, str):
        model = get_document(model)

    if not isinstance(model, BaseDocument | DocumentMetaclass):
        raise TypeError("Model must be a mongoengine Document schema")

    field_args = field_args or {}

    # Find properties
    properties: t.Generator[tuple[t.Any, t.Any], None, None] | list[tuple[t.Any, t.Any]]
    properties = sorted(
        ((k, v) for k, v in iteritems(model._fields)),
        key=lambda v: v[1].creation_counter,
    )

    if only:
        props = dict(properties)

        def find(name):
            if extra_fields and name in extra_fields:
                return FieldPlaceholder(extra_fields[name])

            p = props.get(name)
            if p is not None:
                return p

            raise ValueError(f"Invalid model property name {model}.{name}")

        properties = ((p, find(p)) for p in only)
    elif exclude:
        properties = (p for p in properties if p[0] not in exclude)

    # Create fields
    field_dict = {}
    for name, p in properties:
        field = converter.convert(model, p, field_args.get(name))
        if field is not None:
            field_dict[name] = field

    # Contribute extra fields
    if not only and extra_fields:
        for name, field in iteritems(extra_fields):
            field_dict[name] = form.recreate_field(field)

    field_dict["model_class"] = model
    return type(model.__name__ + "Form", (base_class,), field_dict)
