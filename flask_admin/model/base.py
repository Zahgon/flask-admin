from __future__ import annotations

import csv
import inspect
import mimetypes
import re
import time
import typing as t
import warnings
from collections import OrderedDict
from math import ceil

from flask import abort
from flask import current_app
from flask import flash
from flask import get_flashed_messages
from flask import json
from flask import redirect
from flask import request
from flask import stream_with_context
from jinja2 import pass_context
from jinja2.runtime import Context
from markupsafe import Markup
from werkzeug import Response
from werkzeug.utils import secure_filename

from .._types import T_COLUMN
from .._types import T_COLUMN_LIST
from .._types import T_COLUMN_TYPE_FORMATTERS
from .._types import T_FIELD_ARGS_VALIDATORS_FILES
from .._types import T_FILTER
from .._types import T_INSTRUMENTED_ATTRIBUTE
from .._types import T_ORM_MODEL
from .._types import T_QUERY_AJAX_MODEL_LOADER
from .._types import T_RESPONSE
from .._types import T_RULES_SEQUENCE
from .._types import T_WIDGET
from ..form.rules import RuleSet
from .filters import BaseFilter
from .template import BaseListRowAction

try:
    import tablib
except ImportError:
    tablib = None
from typing import TypeGuard  # noqa

from wtforms.fields import HiddenField
from wtforms.fields.core import Field
from wtforms.fields.core import UnboundField
from wtforms.form import Form
from wtforms.validators import InputRequired
from wtforms.validators import ValidationError

from flask_admin._backwards import ObsoleteAttr
from flask_admin._compat import as_unicode
from flask_admin._compat import csv_encode
from flask_admin._compat import iteritems
from flask_admin._compat import itervalues
from flask_admin._compat import text_type
from flask_admin.actions import ActionsMixin
from flask_admin.babel import gettext
from flask_admin.babel import ngettext
from flask_admin.base import BaseView
from flask_admin.base import expose
from flask_admin.form import BaseForm
from flask_admin.form import FormOpts
from flask_admin.form import rules
from flask_admin.helpers import flash_errors, is_form_submitted
from flask_admin.helpers import get_form_data
from flask_admin.helpers import get_redirect_target
from flask_admin.helpers import validate_form_on_submit
from flask_admin.model import filters
from flask_admin.model import template
from flask_admin.model import typefmt
from flask_admin.tools import rec_getattr

from .ajax import AjaxModelLoader
from .helpers import get_mdict_item_or_list
from .helpers import prettify_name

# Used to generate filter query string name
filter_char_re = re.compile("[^a-z0-9 ]")
filter_compact_re = re.compile(" +")


class ViewArgs:
    """
    List view arguments.
    """

    def __init__(
        self,
        page: int | None = None,
        page_size: int | None = None,
        sort: int | None = None,
        sort_desc: int | None = None,
        search: str | None = None,
        filters: t.Sequence[T_FILTER] | None = None,
        extra_args: dict[str, t.Any] | None = None,
    ) -> None:
        self.page = page
        self.page_size = page_size
        self.sort = sort
        self.sort_desc = bool(sort_desc)
        self.search = search
        self.filters = filters

        if not self.search:
            self.search = None

        self.extra_args = extra_args or dict()

    def clone(self, **kwargs: t.Any) -> ViewArgs:
        pass


class FilterGroup:
    def __init__(self, label: str) -> None:
        self.label = label
        self.filters: list[dict[t.Any, t.Any]] = []

    def append(self, filter: dict[t.Any, t.Any]) -> None:
        self.filters.append(filter)

    def non_lazy(self) -> tuple[str, list[dict[str, t.Any]]]:
        pass

    def __iter__(self) -> t.Iterator[dict[t.Any, t.Any]]:
        return iter(self.filters)


T_COLUMN_FORMATTERS = dict[
    str,
    t.Callable[
        [
            # First arg inherits from BaseModelView.
            # Cannot type hint and allow users to override without type errors
            t.Any,
            Context | None,
            t.Any,
            str,
        ],
        str | Markup,
    ],
]


class BaseModelView(BaseView, ActionsMixin):
    """
    Base model view.

    This view does not make any assumptions on how models are stored or managed, but
    expects the following:

        1. The provided model is an object
        2. The model contains properties
        3. Each model contains an attribute which uniquely identifies it (i.e. a
            primary key for a database model)
        4. It is possible to retrieve a list of sorted models with pagination applied
            from a data source
        5. You can get one model by its identifier from the data source

    Essentially, if you want to support a new data store, all you have to do is:

        1. Derive from the `BaseModelView` class
        2. Implement various data-related methods (`get_list`, `get_one`,
            `create_model`, etc)
        3. Implement automatic form generation from the model representation
            (`scaffold_form`)
    """

    # Permissions
    can_create: bool = True
    """Is model creation allowed"""

    can_edit: bool = True
    """Is model editing allowed"""

    can_delete: bool = True
    """Is model deletion allowed"""

    can_view_details: bool = False
    """
        Setting this to true will enable the details view. This is recommended
        when there are too many columns to display in the list_view.
    """

    can_export: bool = False
    """Is model list export allowed"""

    # Templates
    list_template: str = "admin/model/list.html"
    """Default list view template"""

    edit_template: str = "admin/model/edit.html"
    """Default edit template"""

    create_template: str = "admin/model/create.html"
    """Default create template"""

    details_template: str = "admin/model/details.html"
    """Default details view template"""

    # Modal Templates
    edit_modal_template: str = "admin/model/modals/edit.html"
    """Default edit modal template"""

    create_modal_template: str = "admin/model/modals/create.html"
    """Default create modal template"""

    details_modal_template: str = "admin/model/modals/details.html"
    """Default details modal view template"""

    # Modals
    edit_modal: bool = False
    """Setting this to true will display the edit_view as a modal dialog."""

    create_modal: bool = False
    """Setting this to true will display the create_view as a modal dialog."""

    details_modal: bool = False
    """Setting this to true will display the details_view as a modal dialog."""

    # Customizations
    column_list: T_COLUMN_LIST | None = t.cast(
        None, ObsoleteAttr("column_list", "list_columns", None)
    )
    """
        Collection of the model field names for the list view.
        If set to `None`, will get them from the model.

        For example::

            class MyModelView(BaseModelView):
                column_list = ('name', 'last_name', 'email')

        (Added in 1.4.0) SQLAlchemy model attributes can be used instead of strings::

            class MyModelView(BaseModelView):
                column_list = ('name', User.last_name)

        When using SQLAlchemy models, you can reference related columns like this::
            class MyModelView(BaseModelView):
                column_list = ('<relationship>.<related column name>',)
    """

    column_exclude_list: t.Sequence[str] | None = t.cast(
        None, ObsoleteAttr("column_exclude_list", "excluded_list_columns", None)
    )
    """
        Collection of excluded list column names.

        For example::

            class MyModelView(BaseModelView):
                column_exclude_list = ('last_name', 'email')
    """

    column_details_list: list[str] | None = None
    """
        Collection of the field names included in the details view.
        If set to `None`, will get them from the model.
    """

    column_details_exclude_list: list[str] | None = None
    """
        Collection of fields excluded from the details view.
    """

    column_export_list: list[str] | None = None
    """
        Collection of the field names included in the export.
        If set to `None`, will get them from the model.
    """

    column_export_exclude_list: list[str] | None = None
    """
        Collection of fields excluded from the export.
    """

    column_formatters: T_COLUMN_FORMATTERS = t.cast(
        T_COLUMN_FORMATTERS,
        ObsoleteAttr("column_formatters", "list_formatters", dict()),
    )
    """
        Dictionary of list view column formatters.

        For example, if you want to show price multiplied by
        two, you can do something like this::

            class MyModelView(BaseModelView):
                column_formatters = dict(price=lambda v, c, m, p: m.price*2)

        or using Jinja2 `macro` in template::

            from flask_admin.model.template import macro

            class MyModelView(BaseModelView):
                column_formatters = dict(price=macro('render_price'))

            # in template
            {% macro render_price(model, column) %}
                {{ model.price * 2 }}
            {% endmacro %}

        The Callback function has the prototype::

            def formatter(view, context, model, name):
                # `view` is current administrative view
                # `context` is instance of jinja2.runtime.Context
                # `model` is model instance
                # `name` is property name
                pass
    """

    column_formatters_export: T_COLUMN_FORMATTERS | None = None
    """
        Dictionary of list view column formatters to be used for export.

        Defaults to column_formatters when set to None.

        Functions the same way as column_formatters except
        that macros are not supported.
    """

    column_formatters_detail: T_COLUMN_FORMATTERS | None = None
    """
        Dictionary of list view column formatters to be used for the detail view.

        Defaults to column_formatters when set to None.

        Functions the same way as column_formatters except
        that macros are not supported.
        that macros are not supported.
    """

    column_type_formatters: T_COLUMN_TYPE_FORMATTERS | None = t.cast(
        None, ObsoleteAttr("column_type_formatters", "list_type_formatters", None)
    )
    """
        Dictionary of value type formatters to be used in the list view.

        By default, three types are formatted:

        1. ``None`` will be displayed as an empty string
        2. ``bool`` will be displayed as a checkmark if it is ``True``
        3. ``list`` will be joined using ', '

        If you don't like the default behavior and don't want any type formatters
        applied, just override this property with an empty dictionary::

            class MyModelView(BaseModelView):
                column_type_formatters = dict()

        If you want to display `NULL` instead of an empty string, you can do
        something like this. Also comes with bonus `date` formatter::

            from datetime import date
            from flask_admin.model import typefmt

            def date_format(view, value):
                return value.strftime('%d.%m.%Y')

            MY_DEFAULT_FORMATTERS = dict(typefmt.BASE_FORMATTERS)
            MY_DEFAULT_FORMATTERS.update({
                    type(None): typefmt.null_formatter,
                    date: date_format
                })

            class MyModelView(BaseModelView):
                column_type_formatters = MY_DEFAULT_FORMATTERS

        Type formatters have lower priority than list column formatters.

        The callback function has following prototype:

            def type_formatter(view, value, name) -> str:
                # `view` is current administrative view
                # `value` value to format
                # `field` is name of field
                return "Value to display"

        For backward compatibility, the callback function can also omit
        the 'name' param, but a warning will be raised.
    """

    column_type_formatters_export: T_COLUMN_TYPE_FORMATTERS | None = None
    """
        Dictionary of value type formatters to be used in the export.

        By default, two types are formatted:

        1. ``None`` will be displayed as an empty string
        2. ``list`` will be joined using ', '

        Functions the same way as column_type_formatters.
    """

    column_type_formatters_detail: T_COLUMN_TYPE_FORMATTERS | None = None
    """
        Dictionary of value type formatters to be used in the detail view.

        By default, two types are formatted:

        1. ``None`` will be displayed as an empty string
        2. ``list`` will be joined using ', '

        Functions the same way as column_type_formatters.
    """

    column_labels: dict[str, str] = t.cast(
        dict[str, str], ObsoleteAttr("column_labels", "rename_columns", None)
    )
    """
        Dictionary where key is column name and value is string to display.

        For example::

            class MyModelView(BaseModelView):
                column_labels = dict(name='Name', last_name='Last Name')
    """

    column_descriptions: dict[str, str] | None = None
    """
        Dictionary where key is column name and
        value is description for `list view` column or add/edit form field.

        For example::

            class MyModelView(BaseModelView):
                column_descriptions = dict(
                    full_name='First and Last name'
                )
    """

    column_sortable_list: T_COLUMN_LIST | None = t.cast(
        None,
        ObsoleteAttr("column_sortable_list", "sortable_columns", None),
    )
    """
        Collection of the sortable columns for the list view.
        If set to `None`, will get them from the model.

        For example::

            class MyModelView(BaseModelView):
                column_sortable_list = ('name', 'last_name')

        If you want to explicitly specify field/column to be used while
        sorting, you can use a tuple::

            class MyModelView(BaseModelView):
                column_sortable_list = ('name', ('user', 'user.username'))

        You can also specify multiple fields to be used while sorting::

            class MyModelView(BaseModelView):
                column_sortable_list = (
                    'name', ('user', ('user.first_name', 'user.last_name')))

        When using SQLAlchemy models, model attributes can be used instead
        of strings::

            class MyModelView(BaseModelView):
                column_sortable_list = ('name', ('user', User.username))
    """

    column_default_sort: None | str | tuple[str, bool] | list[tuple[str, bool]] = None
    """
        Default sort column if no sorting is applied.

        Example::

            class MyModelView(BaseModelView):
                column_default_sort = 'user'

        You can use tuple to control ascending descending order. In following example,
        items will be sorted in descending order::

            class MyModelView(BaseModelView):
                column_default_sort = ('user', True)

        If you want to sort by more than one column,
        you can pass a list of tuples::

            class MyModelView(BaseModelView):
                column_default_sort = [('name', True), ('last_name', True)]
    """

    column_searchable_list: T_COLUMN_LIST | None = t.cast(
        None,
        ObsoleteAttr("column_searchable_list", "searchable_columns", None),
    )
    """
        A collection of the searchable columns. It is assumed that only
        text-only fields are searchable, but it is up to the model
        implementation to decide.

        Example::

            class MyModelView(BaseModelView):
                column_searchable_list = ('name', 'email')
    """

    column_editable_list: t.Collection[str] | None = None
    """
        Collection of the columns which can be edited from the list view.

        For example::

            class MyModelView(BaseModelView):
                column_editable_list = ('name', 'last_name')
    """

    column_choices: dict[str, t.Sequence[tuple[str, str]]] | None = None
    """
        Map choices to columns in list view

        Example::

            class MyModelView(BaseModelView):
                column_choices = {
                    'my_column': [
                        ('db_value', 'display_value'),
                    ]
                }
    """

    column_filters: t.Collection[str | BaseFilter] | None = None
    """
        Collection of the column filters.

        Can contain either field names or instances of
        :class:`~flask_admin.model.filters.BaseFilter` classes.

        Example::

            class MyModelView(BaseModelView):
                column_filters = ('user', 'email')
    """

    named_filter_urls: bool = False
    """
        Set to True to use human-readable names for filters in URL parameters.

        False by default so as to be robust across translations.

        Changing this parameter will break any existing URLs that have filters.
    """

    column_display_pk: bool = t.cast(
        bool, ObsoleteAttr("column_display_pk", "list_display_pk", False)
    )
    """
        Controls if the primary key should be displayed in the list view.
    """

    column_display_actions: bool = True
    """
        Controls the display of the row actions (edit, delete, details, etc.)
        column in the list view.

        Useful for preventing a blank column from displaying if your view does
        not use any build-in or custom row actions.

        This column is not hidden automatically due to backwards compatibility.

        Note: This only affects display and does not control whether the row
        actions endpoints are accessible.
    """

    column_extra_row_actions: list[BaseListRowAction] | None = None
    """
        List of row actions
        (instances of :class:`~flask_admin.model.template.BaseListRowAction`).

        Flask-Admin will generate standard per-row actions (edit, delete, etc)
        and will append custom actions from this list right after them.

        For example::

            from flask_admin.model.template import EndpointLinkRowAction, LinkRowAction

            class MyModelView(BaseModelView):
                column_extra_row_actions = [
                    LinkRowAction(
                        'glyphicon glyphicon-off', 'http://direct.link/?id={row_id}'
                    ),
                    EndpointLinkRowAction(
                        'glyphicon glyphicon-test', 'my_view.index_view'
                    )
                ]
    """

    simple_list_pager: bool = False
    """
        Enable or disable simple list pager.
        If enabled, model interface would not run count query and will only show
        prev/next pager buttons.
    """

    form: type[Form] | None = None
    """
        Form class. Override if you want to use custom form for your model.
        Will completely disable form scaffolding functionality.

        For example::

            class MyForm(Form):
                name = StringField('Name')

            class MyModelView(BaseModelView):
                form = MyForm
    """

    form_base_class: type[BaseForm] = BaseForm
    """
        Base form class. Will be used by form scaffolding function when creating model
        form.

        Useful if you want to have custom constructor or override some fields.

        Example::

            class MyBaseForm(Form):
                def do_something(self):
                    pass

            class MyModelView(BaseModelView):
                form_base_class = MyBaseForm

    """

    form_args: dict[str, T_FIELD_ARGS_VALIDATORS_FILES] | None = None
    """
        Dictionary of form field arguments. Refer to WTForms documentation for
        list of possible options.

        Example::

            from wtforms.validators import DataRequired
            class MyModelView(BaseModelView):
                form_args = dict(
                    name=dict(label='First Name', validators=[DataRequired()])
                )
    """

    form_columns: t.Collection[t.Union[str, T_INSTRUMENTED_ATTRIBUTE]] | None = None
    """
        Collection of the model field names for the form. If set to `None` will
        get them from the model.

        Example::

            class MyModelView(BaseModelView):
                form_columns = ('name', 'email')

        (Added in 1.4.0) SQLAlchemy model attributes can be used instead of
        strings::

            class MyModelView(BaseModelView):
                form_columns = ('name', User.last_name)

        SQLA Note: Model attributes must be on the same model as your ModelView
        or you will need to use `inline_models`.
    """

    form_excluded_columns: t.Collection[str] = t.cast(
        t.Collection[str],
        ObsoleteAttr("form_excluded_columns", "excluded_form_columns", None),
    )
    """
        Collection of excluded form field names.

        For example::

            class MyModelView(BaseModelView):
                form_excluded_columns = ('last_name', 'email')
    """

    form_overrides: dict[str, type[Field]] | None = None
    """
        Dictionary of form column overrides.

        Example::

            class MyModelView(BaseModelView):
                form_overrides = dict(name=wtf.FileField)
    """

    form_widget_args: dict[str, dict[str, int | str | bool]] | None = None
    """
        Dictionary of form widget rendering arguments.
        Use this to customize how widget is rendered without using custom template.

        Example::

            class MyModelView(BaseModelView):
                form_widget_args = {
                    'description': {
                        'rows': 10,
                        'style': 'color: black'
                    },
                    'other_field': {
                        'disabled': True
                    }
                }

        Changing the format of a DateTimeField will require changes to both
        form_widget_args and form_args.

        Example::

            form_args = dict(
                # changes how the input is parsed by strptime (12 hour time)
                start=dict(format='%Y-%m-%d %I:%M %p')
            )
            form_widget_args = dict(
                start={
                    'data-date-format': u'yyyy-mm-dd HH:ii P',
                    'data-show-meridian': 'True'
                } # changes how the DateTimeField displays the time
            )
    """

    form_extra_fields: dict[str, Field] | None = None
    """
        Dictionary of additional fields.

        Example::

            class MyModelView(BaseModelView):
                form_extra_fields = {
                    'password': PasswordField('Password')
                }

        You can control order of form fields using ``form_columns`` property.
        For example::

            class MyModelView(BaseModelView):
                form_columns = ('name', 'email', 'password', 'secret')

                form_extra_fields = {
                    'password': PasswordField('Password')
                }

        In this case, password field will be put between email and secret fields that
        are autogenerated.
    """

    form_ajax_refs: (
        dict[
            str,
            AjaxModelLoader | dict[str, t.Any],
        ]
        | None
    ) = None
    """
        Use AJAX for foreign key model loading.

        Should contain dictionary, where key is field name and value is either a
        dictionary which configures AJAX lookups or backend-specific `AjaxModelLoader`
        class instance.

        For example, it can look like::

            class MyModelView(BaseModelView):
                form_ajax_refs = {
                    'user': {
                        'fields': ('first_name', 'last_name', 'email'),
                        'placeholder': 'Please select',
                        'page_size': 10,
                        'minimum_input_length': 0,
                    }
                }

        Or with SQLAlchemy backend like this::

            class MyModelView(BaseModelView):
                form_ajax_refs = {
                    'user': QueryAjaxModelLoader(
                        'user', db.session, User, fields=['email'], page_size=10
                    )
                }

        If you need custom loading functionality, you can implement your custom loading
        behavior in your `AjaxModelLoader` class.
    """

    form_rules: T_RULES_SEQUENCE | None = None
    """
        List of rendering rules for model creation form.

        This property changed default form rendering behavior and makes possible to
        rearrange order of rendered fields, add some text between fields, group them,
        etc. If not set, will use default Flask-Admin form rendering logic.

        Here's simple example which illustrates how to use::

            from flask_admin.form import rules

            class MyModelView(ModelView):
                form_rules = [
                    # Define field set with header text and four fields
                    rules.FieldSet(
                        ('first_name', 'last_name', 'email', 'phone'), 'User'
                    ),
                    # ... and it is just shortcut for:
                    rules.Header('User'),
                    rules.Field('first_name'),
                    rules.Field('last_name'),
                    # ...
                    # It is possible to create custom rule blocks:
                    MyBlock('Hello World'),
                    # It is possible to call macros from current context
                    rules.Macro('my_macro', foobar='baz')
                ]
    """

    form_edit_rules: T_RULES_SEQUENCE | None = None
    """
        Customized rules for the edit form. Override `form_rules` if present.
    """

    form_create_rules: T_RULES_SEQUENCE | None = None
    """
        Customized rules for the create form. Override `form_rules` if present.
    """

    # Actions
    action_disallowed_list: t.Sequence[str] = t.cast(
        t.Sequence[str],
        ObsoleteAttr("action_disallowed_list", "disallowed_actions", []),
    )
    """
        Set of disallowed action names. For example, if you want to disable
        mass model deletion, do something like this:

            class MyModelView(BaseModelView):
                action_disallowed_list = ['delete']
    """

    # Export settings
    export_max_rows: int = 0
    """
        Maximum number of rows allowed for export.

        Unlimited by default. Uses `page_size` if set to `None`.
    """

    export_types: t.Collection[str] = ["csv"]
    """
        A list of available export filetypes. `csv` only is default, but any
        filetypes supported by tablib can be used.

        Check tablib for https://tablib.readthedocs.io/en/stable/formats.html
        for supported types.
    """

    # Pagination settings
    page_size: int = 20
    """
        Default page size for pagination.
    """

    can_set_page_size: bool = False
    """
        Allows to select page size via dropdown list
    """

    page_size_options: tuple[int, ...] = (20, 50, 100)
    """
        Sets the page size options available, if `can_set_page_size` is True
    """

    def __init__(
        self,
        model: type[T_ORM_MODEL],
        name: str | None = None,
        category: str | None = None,
        endpoint: str | None = None,
        url: str | None = None,
        static_folder: str | None = None,
        menu_class_name: str | None = None,
        menu_icon_type: str | None = None,
        menu_icon_value: str | None = None,
    ) -> None:
        """
        Constructor.

        :param model:
            Model class type
        :param name:
            View name. If not provided, will use the model class name
        :param category:
            Optional category name, for grouping views in the menu
        :param endpoint:
            Base endpoint. If not provided, will use the model name.
        :param url:
            Base URL. If not provided, will use endpoint as a URL.
        :param menu_class_name:
            Optional class name for the menu item.
        :param menu_icon_type:
            Optional icon. Possible icon types:

             - `flask_admin.consts.ICON_TYPE_GLYPH` - Bootstrap glyph icon
             - `flask_admin.consts.ICON_TYPE_FONT_AWESOME` - Font Awesome icon
             - `flask_admin.consts.ICON_TYPE_IMAGE` - Image relative to Flask
                static directory
             - `flask_admin.consts.ICON_TYPE_IMAGE_URL` - Image with full URL
        :param menu_icon_value:
            Icon glyph name or URL, depending on `menu_icon_type` setting
        """
        self.model = model
        # If name not provided, it is model name
        if name is None:
            name = f"{self._prettify_class_name(model.__name__)}"

        super().__init__(
            name,
            category,
            endpoint,
            url,
            static_folder,
            menu_class_name=menu_class_name,
            menu_icon_type=menu_icon_type,
            menu_icon_value=menu_icon_value,
        )

        # Actions
        self.init_actions()

        # Scaffolding
        self._refresh_cache()

        if self.can_set_page_size and self.page_size not in self.page_size_options:
            warnings.warn(
                f"{self.page_size=} is not in {self.page_size_options=}",
                UserWarning,
                stacklevel=1,
            )

    # Endpoint
    def _get_endpoint(self, endpoint: str | None) -> str:
        if endpoint:
            return super()._get_endpoint(endpoint)

        return self.model.__name__.lower()

    # Caching
    def _refresh_forms_cache(self) -> None:
        # Forms
        self._form_ajax_refs: dict[str, AjaxModelLoader | T_QUERY_AJAX_MODEL_LOADER] = (
            self._process_ajax_references()
        )

        if self.form_widget_args is None:
            self.form_widget_args = {}

        self._create_form_class = self.get_create_form()
        self._edit_form_class = self.get_edit_form()
        self._delete_form_class = self.get_delete_form()
        self._action_form_class = self.get_action_form()

        # List View In-Line Editing
        if self.column_editable_list:
            self._list_form_class = self.get_list_form()
        else:
            self.column_editable_list = {}

    def _refresh_filters_cache(self) -> None:
        self._filters = self.get_filters()

        if self._filters:
            self._filter_groups: OrderedDict[str, FilterGroup] | None = OrderedDict()
            self._filter_args: dict[str, tuple[int, BaseFilter]] | None = {}

            for i, flt in enumerate(self._filters):
                key = as_unicode(flt.name)
                if key not in self._filter_groups:
                    self._filter_groups[key] = FilterGroup(flt.name)
                self._filter_groups[key].append(
                    {
                        "index": i,
                        "arg": self.get_filter_arg(i, flt),
                        "operation": flt.operation(),
                        "options": flt.get_options(self) or None,
                        "type": flt.data_type,
                    }
                )

                self._filter_args[self.get_filter_arg(i, flt)] = (i, flt)
        else:
            self._filter_groups = None
            self._filter_args = None

    def _refresh_form_rules_cache(self) -> None:
        self._form_create_rules: rules.RuleSet | None
        if self.form_create_rules:
            self._form_create_rules = rules.RuleSet(self, self.form_create_rules)
        else:
            self._form_create_rules = None

        self._form_edit_rules: rules.RuleSet | None
        if self.form_edit_rules:
            self._form_edit_rules = rules.RuleSet(self, self.form_edit_rules)
        else:
            self._form_edit_rules = None

        if self.form_rules:
            form_rules = rules.RuleSet(self, self.form_rules)

            if not self._form_create_rules:
                self._form_create_rules = form_rules

            if not self._form_edit_rules:
                self._form_edit_rules = form_rules

    def _refresh_cache(self) -> None:
        """
        Refresh various cached variables.
        """
        # List view
        self._list_columns = self.get_list_columns()
        self._sortable_columns = self.get_sortable_columns()

        # Details view
        if self.can_view_details:
            self._details_columns = self.get_details_columns()

        # Export view
        self._export_columns = self.get_export_columns()

        # Labels
        if self.column_labels is None:
            self.column_labels: dict[T_COLUMN, str] = {}

        # Forms
        self._refresh_forms_cache()

        # Search
        self._search_supported = self.init_search()

        # Choices
        if self.column_choices:
            self._column_choices_map = dict(
                [
                    (column, dict(choices))
                    for column, choices in self.column_choices.items()
                ]
            )
        else:
            self.column_choices = self._column_choices_map = dict()  # type: ignore[assignment]

        # Column formatters
        if self.column_formatters_export is None:
            self.column_formatters_export = self.column_formatters

        if self.column_formatters_detail is None:
            self.column_formatters_detail = self.column_formatters

        # Type formatters
        if self.column_type_formatters is None:
            self.column_type_formatters = dict(typefmt.BASE_FORMATTERS)

        if self.column_type_formatters_export is None:
            self.column_type_formatters_export = dict(typefmt.EXPORT_FORMATTERS)

        if self.column_type_formatters_detail is None:
            self.column_type_formatters_detail = dict(typefmt.DETAIL_FORMATTERS)

        if self.column_descriptions is None:
            self.column_descriptions = dict()

        # Filters
        self._refresh_filters_cache()

        # Form rendering rules
        self._refresh_form_rules_cache()

        # Process form rules
        self._validate_form_class(self._form_edit_rules, self._edit_form_class)
        self._validate_form_class(self._form_create_rules, self._create_form_class)

    # Primary key
    def get_pk_value(self, model: T_ORM_MODEL) -> t.Any | tuple[str, ...]:
        """
        Return PK value from a model object.
        """
        raise NotImplementedError()

    # List view
    def scaffold_list_columns(self) -> list[str]:
        """
        Return list of the model field names. Must be implemented in
        the child class.

        Expected return format is list of strings of the field names. For example::

            ['name', 'first_name', 'last_name']
        """
        raise NotImplementedError("Please implement scaffold_list_columns method")

    def get_column_name(self, field: str) -> str:
        """
        Return a human-readable column name.

        :param field:
            Model field name.
        """
        if self.column_labels and field in self.column_labels:
            return self.column_labels[field]
        else:
            return self._prettify_name(field)

    def get_list_row_actions(self) -> list[template.BaseListRowAction]:
        """
        Return list of row action objects, each is instance of
        :class:`~flask_admin.model.template.BaseListRowAction`
        """
        pass

    def get_column_names(
        self,
        only_columns: T_COLUMN_LIST,
        excluded_columns: t.Sequence[str] | None,
    ) -> list[tuple[T_COLUMN, str]]:
        """
        Returns a list of tuples with the model field name and formatted
        field name.

        :param only_columns:
            List of columns to include in the results. If not set,
            `scaffold_list_columns` will generate the list from the model.
        :param excluded_columns:
            List of columns to exclude from the results if `only_columns`
            is not set.
        """
        if excluded_columns:
            only_columns = [c for c in only_columns if c not in excluded_columns]

        return [
            (  # type: ignore[misc]
                c,
                self.get_column_name(
                    c  # type: ignore[arg-type]
                ),
            )
            for c in only_columns
        ]

    def get_list_columns(self) -> list[tuple[T_COLUMN, str]]:
        """
        Uses `get_column_names` to get a list of tuples with the model
        field name and formatted name for the columns in `column_list`
        and not in `column_exclude_list`. If `column_list` is not set,
        the columns from `scaffold_list_columns` will be used.
        """
        return self.get_column_names(
            only_columns=self.column_list or self.scaffold_list_columns(),
            excluded_columns=self.column_exclude_list,
        )

    def get_details_columns(self) -> list[tuple[T_COLUMN, str]]:
        """
        Uses `get_column_names` to get a list of tuples with the model
        field name and formatted name for the columns in `column_details_list`
        and not in `column_details_exclude_list`. If `column_details_list`
        is not set, the columns from `scaffold_list_columns` will be used.
        """
        try:
            only_columns = self.column_details_list or self.scaffold_list_columns()
        except NotImplementedError as err:
            raise Exception("Please define column_details_list") from err

        return self.get_column_names(
            only_columns=only_columns,
            excluded_columns=self.column_details_exclude_list,
        )

    def get_export_columns(self) -> list[tuple[T_COLUMN, str]]:
        """
        Uses `get_column_names` to get a list of tuples with the model
        field name and formatted name for the columns in `column_export_list`
        and not in `column_export_exclude_list`. If `column_export_list` is
        not set, it will attempt to use the columns from `column_list`
        or finally the columns from `scaffold_list_columns` will be used.
        """
        only_columns = (
            self.column_export_list or self.column_list or self.scaffold_list_columns()
        )

        return self.get_column_names(
            only_columns=only_columns,
            excluded_columns=self.column_export_exclude_list,
        )

    def scaffold_sortable_columns(self) -> dict[T_COLUMN, T_COLUMN]:
        """
        Returns dictionary of sortable columns. Must be implemented in
        the child class.

        Expected return format is a dictionary, where keys are field names and
        values are property names.
        """
        raise NotImplementedError("Please implement scaffold_sortable_columns method")

    def get_sortable_columns(self) -> dict[T_COLUMN, T_COLUMN]:
        """
        Returns a dictionary of the sortable columns. Key is a model
        field name and value is sort column (for example - attribute).

        If `column_sortable_list` is set, will use it. Otherwise, will call
        `scaffold_sortable_columns` to get them from the model.
        """
        if self.column_sortable_list is None:
            return self.scaffold_sortable_columns() or dict()
        else:
            result = dict()

            for c in self.column_sortable_list:
                if isinstance(c, tuple):
                    result[c[0]] = c[1]
                else:
                    result[c] = c

            return result

    def init_search(self) -> bool:
        """
        Initialize search. If data provider does not support search,
        `init_search` will return `False`.
        """
        return False

    def search_placeholder(self) -> str | None:
        """
        Return search placeholder text.
        """
        pass

    # Filter helpers
    def scaffold_filters(self, name: str | BaseFilter) -> list[BaseFilter] | None:
        """
        Generate filter object for the given name

        :param name:
            Name of the field
        """
        return None

    def is_valid_filter(
        self, filter: filters.BaseFilter | t.Any
    ) -> TypeGuard[BaseFilter]:
        """
        Verify that the provided filter object is valid.

        Override in model backend implementation to verify if
        the provided filter type is allowed.

        :param filter:
            Filter object to verify.
        :return: True if filter is instance of BaseFilter, False otherwise.
        """
        return isinstance(filter, filters.BaseFilter)

    def handle_filter(self, filter: BaseFilter) -> BaseFilter:
        """
        Postprocess (add joins, etc) for a filter.

        :param filter:
            Filter object to postprocess
        """
        return filter

    def get_filters(self) -> list[BaseFilter] | None:
        """
        Return a list of filter objects.

        If your model backend implementation does not support filters,
        override this method and return `None`.
        """
        if self.column_filters:
            collection = []

            for n in self.column_filters:
                if self.is_valid_filter(n):
                    collection.append(self.handle_filter(n))
                else:
                    flt = self.scaffold_filters(n)
                    if flt:
                        collection.extend(flt)
                    else:
                        raise Exception(f"Unsupported filter type {n}")
            return collection
        else:
            return None

    def get_filter_arg(self, index: int, flt: BaseFilter) -> str:
        """
        Given a filter `flt`, return a unique name for that filter in
        this view.

        Does not include the `flt[n]_` portion of the filter name.

        :param index:
            Filter index in _filters array
        :param flt:
            Filter instance
        """
        if self.named_filter_urls:
            operation = flt.operation()

            try:
                # get lazy string original value
                operation = operation._args[0]  # type: ignore[union-attr]
            except AttributeError:
                pass

            name = (f"{flt.name} {as_unicode(operation)}").lower()
            name = filter_char_re.sub("", name)
            name = filter_compact_re.sub("_", name)
            return name
        else:
            return str(index)

    def _get_filter_groups(self) -> OrderedDict[str, list[dict[str, t.Any]]] | None:
        """
        Returns non-lazy version of filter strings
        """
        pass

    # Form helpers
    def scaffold_form(self) -> type[Form]:
        """
        Create `form.BaseForm` inherited class from the model. Must be
        implemented in the child class.
        """
        raise NotImplementedError("Please implement scaffold_form method")

    def scaffold_list_form(
        self,
        widget: type[T_WIDGET] | None = None,
        validators: dict[str, T_FIELD_ARGS_VALIDATORS_FILES] | None = None,
    ) -> type[Form]:
        """
        Create form for the `index_view` using only the columns from
        `self.column_editable_list`.

        :param widget:
            WTForms widget class. Defaults to `XEditableWidget`.
        :param validators:
            `form_args` dict with only validators
            {'name': {'validators': [DataRequired()]}}

        Must be implemented in the child class.
        """
        raise NotImplementedError("Please implement scaffold_list_form method")

    def get_form(self) -> type[Form]:
        """
        Get form class.

        If ``self.form`` is set, will return it and will call
        ``self.scaffold_form`` otherwise.

        Override to implement customized behavior.
        """
        if self.form is not None:
            return self.form

        return self.scaffold_form()

    def get_list_form(self) -> type[Form]:
        """
        Get form class for the editable list view.

        Uses only validators from `form_args` to build the form class.

        Allows overriding the editable list view field/widget. For example::

            from flask_admin.model.widgets import XEditableWidget

            class CustomWidget(XEditableWidget):
                def get_kwargs(self, subfield, kwargs):
                    if subfield.type == 'TextAreaField':
                        kwargs['data-type'] = 'textarea'
                        kwargs['data-rows'] = '20'
                    # elif: kwargs for other fields

                    return kwargs

            class MyModelView(BaseModelView):
                def get_list_form(self):
                    return self.scaffold_list_form(widget=CustomWidget)
        """
        validators: dict[str, T_FIELD_ARGS_VALIDATORS_FILES] | None = None
        if self.form_args:
            # get only validators, other form_args can break FieldList wrapper
            validators = dict(
                (key, {"validators": value["validators"]})
                for key, value in iteritems(self.form_args)
                if value.get("validators")
            )

        return self.scaffold_list_form(validators=validators)

    def get_create_form(self) -> type[Form]:
        """
        Create form class for model creation view.

        Override to implement customized behavior.
        """
        return self.get_form()

    def get_edit_form(self) -> type[Form]:
        """
        Create form class for model editing view.

        Override to implement customized behavior.
        """
        return self.get_form()

    def get_delete_form(self) -> type[BaseForm]:
        """
        Create form class for model delete view.

        Override to implement customized behavior.
        """

        class DeleteForm(self.form_base_class):  # type: ignore[name-defined, misc]
            id = HiddenField(validators=[InputRequired()])
            url = HiddenField()

        return DeleteForm

    def get_action_form(self) -> type[BaseForm]:
        """
        Create form class for a model action.

        Override to implement customized behavior.
        """

        class ActionForm(self.form_base_class):  # type: ignore[name-defined, misc]
            action = HiddenField()
            url = (
                HiddenField()
            )  # rowid is retrieved using getlist, for backward compatibility

        return ActionForm

    def create_form(self, obj: t.Any = None) -> Form:
        """
        Instantiate model creation form and return it.

        Override to implement custom behavior.
        """
        pass

    def edit_form(self, obj: T_ORM_MODEL | None = None) -> Form:
        """
        Instantiate model editing form and return it.

        Override to implement custom behavior.
        """
        pass

    def delete_form(self) -> BaseForm:
        """
        Instantiate model delete form and return it.

        Override to implement custom behavior.

        The delete form originally used a GET request, so delete_form
        accepts both GET and POST request for backwards compatibility.
        """
        if request.form:
            return self._delete_form_class(request.form)
        elif request.args:
            # allow request.args for backward compatibility
            return self._delete_form_class(request.args)
        else:
            return self._delete_form_class()

    def list_form(self, obj: object | None = None) -> Form:
        """
        Instantiate model editing form for list view and return it.

        Override to implement custom behavior.
        """
        pass

    def action_form(self, obj: type | None = None) -> Form:
        """
        Instantiate model action form and return it.

        Override to implement custom behavior.
        """
        pass

    def validate_form(self, form: Form) -> bool:
        """
        Validate the form on submit.

        :param form:
            Form to validate
        """
        return validate_form_on_submit(form)

    def get_save_return_url(self, model: T_ORM_MODEL, is_created: bool = False) -> str:
        """
        Return url where user is redirected after successful form save.

        :param model:
            Saved object
        :param is_created:
            Whether new object was created or existing one was updated

        For example, redirect use to object details view after form save::

            class MyModelView(ModelView):
                can_view_details = True

                def get_save_return_url(self, model, is_created):
                    return self.get_url('.details_view', id=model.id)

        """
        pass

    def _get_ruleset_missing_fields(
        self, ruleset: RuleSet | None, form: Form
    ) -> list[str]:
        pass

    def _show_missing_fields_warning(self, text: str) -> None:
        warnings.warn(text, stacklevel=1)

    def _validate_form_class(
        self,
        ruleset: RuleSet | None,
        form_class: type[Form],
        remove_missing: bool = True,
    ) -> None:
        form_fields = []
        for name, obj in iteritems(form_class.__dict__):
            if isinstance(obj, UnboundField):
                form_fields.append(name)

        missing_fields = []
        if ruleset:
            visible_fields = ruleset.visible_fields
            for field_name in form_fields:
                if field_name not in visible_fields:
                    missing_fields.append(field_name)

        if missing_fields:
            self._show_missing_fields_warning(
                "Fields missing from ruleset: {}".format(",".join(missing_fields))
            )
        if remove_missing:
            self._remove_fields_from_form_class(missing_fields, form_class)

    def _validate_form_instance(
        self, ruleset: RuleSet | None, form: Form, remove_missing: bool = True
    ) -> None:
        pass

    def _remove_fields_from_form_instance(
        self, field_names: t.Iterable[str], form: Form
    ) -> None:
        pass

    def _remove_fields_from_form_class(
        self, field_names: t.Iterable[str], form_class: type[Form]
    ) -> None:
        for field_name in field_names:
            delattr(form_class, field_name)

    # Helpers
    def is_sortable(self, name: str) -> bool:
        """
        Verify if column is sortable.

        Not case-sensitive.

        :param name:
            Column name.
        """
        pass

    def is_editable(self, name: str) -> bool:
        """
        Verify if column is editable.

        :param name:
            Column name.
        """
        pass

    def _get_column_by_idx(self, idx: int | None) -> tuple[T_COLUMN, str] | None:
        """
        Return column index by
        """
        pass

    def _get_default_order(self) -> list[tuple[str, bool]] | None:
        """
        Return default sort order
        """
        pass

    def get_safe_page_size(self, page_size: int | None) -> int:
        pass

    # Database-related API
    def get_list(
        self,
        page: int | None,
        sort_field: T_COLUMN | None,
        sort_desc: bool,
        search: str | None,
        filters: t.Sequence[T_FILTER] | None,
        page_size: int | None = None,
    ) -> tuple[int, list[T_ORM_MODEL]]:
        """
        Return a tuple of a count of results and a paginated and sorted list of models
        from the data source.

        Must be implemented in the child class.

        :param page:
            Page number, 0 based. Can be set to None if it is first page.
        :param sort_field:
            Sort column name or None.
        :param sort_desc:
            If set to True, sorting is in descending order.
        :param search:
            Search query
        :param filters:
            List of filter tuples. First value in a tuple is a search
            index, second value is a search value.
        :param page_size:
            Number of results. Defaults to ModelView's page_size. Can be
            overriden to change the page_size limit. Removing the page_size
            limit requires setting page_size to 0 or False.
        """
        raise NotImplementedError("Please implement get_list method")

    def get_one(self, id: t.Any) -> T_ORM_MODEL | None:
        """
        Return one model by its id.

        Must be implemented in the child class.

        :param id:
            Model id
        """
        raise NotImplementedError("Please implement get_one method")

    # Exception handler
    def handle_view_exception(self, exc: Exception) -> bool:
        pass

    # Model event handlers
    def on_model_change(self, form: Form, model: T_ORM_MODEL, is_created: bool) -> None:
        """
        Perform some actions before a model is created or updated.

        Called from create_model and update_model in the same transaction
        (if it has any meaning for a store backend).

        By default does nothing.

        :param form:
            Form used to create/update model
        :param model:
            Model that will be created/updated
        :param is_created:
            Will be set to True if model was created and to False if edited
        """
        pass

    def _on_model_change(
        self, form: Form, model: T_ORM_MODEL, is_created: bool
    ) -> None:
        """
        Compatibility helper.
        """
        try:
            self.on_model_change(form, model, is_created)
        except TypeError as e:
            if re.match(
                r"on_model_change\(\) takes .* 3 .* arguments .* 4 .* given .*", str(e)
            ):
                msg = (
                    "%s.on_model_change() now accepts third "
                    + "parameter is_created. Please update your code"
                ) % self.model
                warnings.warn(msg, stacklevel=1)

                self.on_model_change(form, model)  # type: ignore[call-arg]
            else:
                raise

    def after_model_change(
        self, form: Form, model: T_ORM_MODEL, is_created: bool
    ) -> None:
        """
        Perform some actions after a model was created or updated and
        committed to the database.

        Called from create_model after successful database commit.

        By default does nothing.

        :param form:
            Form used to create/update model
        :param model:
            Model that was created/updated
        :param is_created:
            True if model was created, False if model was updated
        """
        pass

    def on_model_delete(self, model: T_ORM_MODEL) -> None:
        """
        Perform some actions before a model is deleted.

        Called from delete_model in the same transaction
        (if it has any meaning for a store backend).

        By default do nothing.
        """
        pass

    def after_model_delete(self, model: T_ORM_MODEL) -> None:
        """
        Perform some actions after a model was deleted and
        committed to the database.

        Called from delete_model after successful database commit
        (if it has any meaning for a store backend).

        By default does nothing.

        :param model:
            Model that was deleted
        """
        pass

    def on_form_prefill(self, form: Form, id: t.Any) -> None:
        """
        Perform additional actions to pre-fill the edit form.

        Called from edit_view, if the current action is rendering
        the form rather than receiving client side input, after
        default pre-filling has been performed.

        By default does nothing.

        You only need to override this if you have added custom
        fields that depend on the database contents in a way that
        Flask-admin can't figure out by itself. Fields that were
        added by name of a normal column or relationship should
        work out of the box.

        :param form:
            Form instance
        :param id:
            id of the object that is going to be edited
        """
        pass

    def create_model(self, form: Form) -> bool | T_ORM_MODEL:
        """
        Create model from the form.

        Returns the model instance if operation succeeded.

        Must be implemented in the child class.

        :param form:
            Form instance
        """
        raise NotImplementedError()

    def update_model(self, form: Form, model: T_ORM_MODEL) -> bool | None:
        """
        Update model from the form.

        Returns `True` if operation succeeded.

        Must be implemented in the child class.

        :param form:
            Form instance
        :param model:
            Model instance
        """
        raise NotImplementedError()

    def delete_model(self, model: T_ORM_MODEL) -> bool:
        """
        Delete model.

        Returns `True` if operation succeeded.

        Must be implemented in the child class.

        :param model:
            Model instance
        """
        raise NotImplementedError()

    # Various helpers
    def _prettify_name(self, name: str) -> str:
        """
        Prettify pythonic variable name.

        For example, 'hello_world' will be converted to 'Hello World'

        :param name:
            Name to prettify
        """
        return prettify_name(name)

    def get_empty_list_message(self) -> str:
        pass

    def get_invalid_value_msg(self, value: str, filter: BaseFilter) -> str:
        """
        Returns message, which should be printed in case of failed validation.
        :param value: Invalid value
        :param filter: Filter
        :return: string
        """
        pass

    # URL generation helpers
    def _get_list_filter_args(self) -> list[T_FILTER] | None:
        pass

    def _get_list_extra_args(self) -> ViewArgs:
        """
        Return arguments from query string.
        """
        pass

    def _get_filters(self, filters: t.Sequence[T_FILTER] | None) -> dict[str, t.Any]:
        """
        Get active filters as dictionary of URL arguments and values

        :param filters:
            List of filters from ViewArgs object
        """
        pass

    # URL generation helpers
    def _get_list_url(self, view_args: ViewArgs) -> str:
        """
        Generate page URL with current page, sort column and other parameters.

        :param view_args:
            ViewArgs object with page number, filters, etc.
        """
        pass

    # Actions
    def is_action_allowed(self, name: str) -> bool:
        """
        Override this method to allow or disallow actions based
        on some condition.

        The default implementation only checks if the particular action
        is not in `action_disallowed_list`.
        """
        pass

    def _get_field_value(self, model: T_ORM_MODEL, name: T_COLUMN) -> t.Any:
        """
        Get unformatted field value from the model
        """
        pass

    def _get_list_value(
        self,
        context: Context | None,
        model: T_ORM_MODEL,
        name: str,
        column_formatters: T_COLUMN_FORMATTERS,
        column_type_formatters: T_COLUMN_TYPE_FORMATTERS,
    ) -> t.Any:
        """
        Returns the value to be displayed.

        :param context:
            :py:class:`jinja2.runtime.Context` if available
        :param model:
            Model instance
        :param name:
            Field name
        :param column_formatters:
            column_formatters to be used.
        :param column_type_formatters:
            column_type_formatters to be used.
        """
        pass

    @pass_context
    def get_list_value(self, context: Context, model: T_ORM_MODEL, name: str) -> t.Any:
        """
        Returns the value to be displayed in the list view

        :param context:
            :py:class:`jinja2.runtime.Context`
        :param model:
            Model instance
        :param name:
            Field name
        """
        pass

    @pass_context
    def get_detail_value(
        self, context: Context, model: T_ORM_MODEL, name: str
    ) -> t.Any:
        """
        Returns the value to be displayed in the detail view

        :param context:
            :py:class:`jinja2.runtime.Context`
        :param model:
            Model instance
        :param name:
            Field name
        """
        pass

    def get_export_value(self, model: T_ORM_MODEL, name: T_COLUMN) -> t.Any:
        """
        Returns the value to be displayed in export.
        Allows export to use different (non HTML) formatters.

        :param model:
            Model instance
        :param name:
            Field name
        """
        pass

    def get_export_name(self, export_type: str = "csv") -> str:
        """
        :return: The exported csv file name.
        """
        pass

    # AJAX references
    def _process_ajax_references(self) -> dict[str, AjaxModelLoader]:
        """
        Process `form_ajax_refs` and generate model loaders that
        will be used by the `ajax_lookup` view.
        """
        result = {}

        if self.form_ajax_refs:
            for name, options in iteritems(self.form_ajax_refs):
                if isinstance(options, dict):
                    result[name] = self._create_ajax_loader(name, options)
                elif isinstance(options, AjaxModelLoader):
                    result[name] = options
                else:
                    raise ValueError(
                        f"{self}.form_ajax_refs can not handle {type(options)} types"
                    )

        return result

    def _create_ajax_loader(
        self, name: str, options: dict[str, t.Any]
    ) -> AjaxModelLoader:
        """
        Model backend will override this to implement AJAX model loading.
        """
        raise NotImplementedError()

    # Views
    @expose("/")
    def index_view(self) -> str:
        """
        List view
        """
        pass

    @expose("/new/", methods=("GET", "POST"))
    def create_view(self) -> T_RESPONSE | str:
        """
        Create model view
        """
        pass

    @expose("/edit/", methods=("GET", "POST"))
    def edit_view(self) -> T_RESPONSE | str:
        """
        Edit model view
        """
        pass

    @expose("/details/")
    def details_view(self) -> T_RESPONSE | str:
        """
        Details model view
        """
        pass

    @expose("/delete/", methods=("POST",))
    def delete_view(self) -> T_RESPONSE:
        """
        Delete model view. Only POST method is allowed.
        """
        pass

    @expose("/action/", methods=("POST",))
    def action_view(self) -> T_RESPONSE:
        """
        Mass-model action view.
        """
        pass

    def _export_data(self) -> tuple[int, list[T_ORM_MODEL]]:
        # Macros in column_formatters are not supported.
        # Macros will have a function name 'inner'
        # This causes non-macro functions named 'inner' not work.
        pass

    @expose("/export/<export_type>/")
    def export(self, export_type: str) -> T_RESPONSE:
        pass

    def _export_csv(self, return_url: t.Any) -> T_RESPONSE:
        """
        Export a CSV of records as a stream.
        """
        pass

    def _export_tablib(self, export_type: str, return_url: str) -> T_RESPONSE:
        """
        Exports a variety of formats using the tablib library.
        """
        pass

    @expose("/ajax/lookup/")
    def ajax_lookup(self) -> T_RESPONSE:
        pass

    @expose("/ajax/update/", methods=("POST",))
    def ajax_update(self) -> None | tuple[str, int] | str:
        """
        Edits a single column of a record in list view. Usually used with
        `column_editable_list` that integrates with the x-editable library.

        .. code-block:: javascript

            // you can use jQuery to make ajax calls like this:

            $.ajax({
                url: '/admin/<your_model_view_endpoint>/ajax/update/',
                type: 'POST',
                data: {
                    "list_form_pk" : "<primary_key_value>",
                    "<column_name>": "<new_value>"
                },
                success: function(response) {
                    // handle success
                },
                error: function(response) {
                    // handle error
                }
            });

        """
        pass
