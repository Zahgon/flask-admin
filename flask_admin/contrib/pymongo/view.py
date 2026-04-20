import logging
import typing as t
from typing import TypeGuard  # noqa

import pymongo
from bson import ObjectId
from bson.errors import InvalidId
from flask import flash

from flask_admin._compat import string_types
from flask_admin.actions import action
from flask_admin.babel import gettext
from flask_admin.babel import lazy_gettext
from flask_admin.babel import ngettext
from flask_admin.helpers import get_form_data
from flask_admin.model import BaseModelView

from ..._types import T_FILTER
from ...model.filters import BaseFilter
from .filters import BasePyMongoFilter
from .tools import parse_like_term

# Set up logger
log = logging.getLogger("flask-admin.pymongo")


class ModelView(BaseModelView):
    """
    MongoEngine model scaffolding.
    """

    column_filters: t.Collection[str | BasePyMongoFilter] | None = None
    """
        Collection of the column filters.

        Should contain instances of
        :class:`flask_admin.contrib.pymongo.filters.BasePyMongoFilter` classes.

        Filters will be grouped by name when displayed in the drop-down.

        For example::

            from flask_admin.contrib.pymongo.filters import BooleanEqualFilter

            class MyModelView(BaseModelView):
                column_filters = (BooleanEqualFilter(column=User.name, name='Name'),)

        or::

            from flask_admin.contrib.pymongo.filters import BasePyMongoFilter

            class FilterLastNameBrown(BasePyMongoFilter):
                def apply(self, query, value):
                    if value == '1':
                        return query.filter(self.column == "Brown")
                    else:
                        return query.filter(self.column != "Brown")

                def operation(self):
                    return 'is Brown'

            class MyModelView(BaseModelView):
                column_filters = [
                    FilterLastNameBrown(
                        column=User.last_name, name='Last Name',
                        options=(('1', 'Yes'), ('0', 'No'))
                    )
                ]
    """

    def __init__(
        self,
        coll,
        name=None,
        category=None,
        endpoint=None,
        url=None,
        menu_class_name=None,
        menu_icon_type=None,
        menu_icon_value=None,
    ):
        """
        Constructor

        :param coll:
            MongoDB collection object
        :param name:
            Display name
        :param category:
            Display category
        :param endpoint:
            Endpoint
        :param url:
            Custom URL
        :param menu_class_name:
            Optional class name for the menu item.
        :param menu_icon_type:
            Optional icon. Possible icon types:

             - `flask_admin.consts.ICON_TYPE_GLYPH` - Bootstrap glyph icon
             - `flask_admin.consts.ICON_TYPE_FONT_AWESOME` - Font Awesome icon
             - `flask_admin.consts.ICON_TYPE_IMAGE` - Image relative to Flask static
                directory
             - `flask_admin.consts.ICON_TYPE_IMAGE_URL` - Image with full URL
        :param menu_icon_value:
            Icon glyph name or URL, depending on `menu_icon_type` setting
        """
        self._search_fields = []

        if name is None:
            name = self._prettify_name(coll.name)

        if endpoint is None:
            endpoint = (f"{coll.name}view").lower()

        super().__init__(
            None,  # type: ignore[arg-type]
            name,
            category,
            endpoint,
            url,
            menu_class_name=menu_class_name,
            menu_icon_type=menu_icon_type,
            menu_icon_value=menu_icon_value,
        )

        self.coll = coll

    def scaffold_pk(self):
        return "_id"

    def get_pk_value(self, model):
        """
        Return primary key value from the model instance

        :param model:
            Model instance
        """
        pass

    def scaffold_list_columns(self):
        """
        Scaffold list columns
        """
        raise NotImplementedError()

    def scaffold_sortable_columns(self):
        """
        Return sortable columns dictionary (name, field)
        """
        return []

    def init_search(self):
        """
        Init search
        """
        if self.column_searchable_list:
            for p in self.column_searchable_list:
                if not isinstance(p, string_types):
                    raise ValueError("Expected string")

                # TODO: Validation?

                self._search_fields.append(p)

        return bool(self._search_fields)

    def scaffold_filters(self, attr):
        """
        Return filter object(s) for the field

        :param name:
            Either field name or field instance
        """
        raise NotImplementedError()

    def is_valid_filter(self, filter: BaseFilter | t.Any) -> TypeGuard[BaseFilter]:
        """
        Validate if it is valid MongoEngine filter

        :param filter:
            Filter object
        """
        return isinstance(filter, BasePyMongoFilter)

    def scaffold_form(self):
        raise NotImplementedError()

    def _get_field_value(self, model, name):
        """
        Get unformatted field value from the model
        """
        pass

    def _search(self, query: dict[str, t.Any], search_term: str) -> dict[str, t.Any]:
        pass

    def get_query(self) -> dict[str, t.Any]:
        pass

    def get_list(  # type: ignore[override]
        self,
        page: int | None,
        sort_column: str | None,
        sort_desc: bool,
        search: str | None,
        filters: t.Sequence[T_FILTER] | None,
        execute: bool = True,
        page_size: int | None = None,
    ) -> tuple[int | None, t.Any]:
        """
        Get list of objects from MongoEngine

        :param page:
            Page number
        :param sort_column:
            Sort column
        :param sort_desc:
            Sort descending
        :param search:
            Search criteria
        :param filters:
            List of applied fiters
        :param execute:
            Run query immediately or not
        :param page_size:
            Number of results. Defaults to ModelView's page_size. Can be
            overriden to change the page_size limit. Removing the page_size
            limit requires setting page_size to 0 or False.
        """
        pass

    def _get_valid_id(self, id):
        pass

    def get_one(self, id):
        """
        Return single model instance by ID

        :param id:
            Model ID
        """
        pass

    def edit_form(self, obj):  # type: ignore[override]
        """
        Create edit form from the MongoDB document
        """
        pass

    def create_model(self, form):
        """
        Create model helper

        :param form:
            Form instance
        """
        pass

    def update_model(self, form, model):
        """
        Update model helper

        :param form:
            Form instance
        :param model:
            Model instance to update
        """
        pass

    def delete_model(self, model):
        """
        Delete model helper

        :param model:
            Model instance
        """
        pass

    # Default model actions
    def is_action_allowed(self, name):
        # Check delete action permission
        pass

    @action(
        "delete",
        lazy_gettext("Delete"),
        lazy_gettext("Are you sure you want to delete selected records?"),
    )
    def action_delete(self, ids):
        pass
