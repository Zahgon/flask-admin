import re
import typing as t

from flask_admin.babel import lazy_gettext
from flask_admin.model import filters

from ..._types import T_OPTIONS
from ..._types import T_TRANSLATABLE
from ..._types import T_WIDGET_TYPE
from .tools import parse_like_term


class BasePyMongoFilter(filters.BaseFilter):
    """
    Base pymongo filter.
    """

    def __init__(
        self,
        column: str,
        name: str,
        options: T_OPTIONS = None,
        data_type: T_WIDGET_TYPE = None,
    ) -> None:
        """
        Constructor.

        :param column:
            Document field name
        :param name:
            Display name
        :param options:
            Fixed set of options
        :param data_type:
            Client data type
        """
        super().__init__(name, options, data_type)

        self.column = column


# Common filters
class FilterEqual(BasePyMongoFilter):
    def apply(self, query: t.Any, value: t.Any) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("equals")


class FilterNotEqual(BasePyMongoFilter):
    def apply(self, query: t.Any, value: t.Any) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("not equal")


class FilterLike(BasePyMongoFilter):
    def apply(self, query: t.Any, value: t.Any) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("contains")


class FilterNotLike(BasePyMongoFilter):
    def apply(self, query: t.Any, value: t.Any) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("not contains")


class FilterGreater(BasePyMongoFilter):
    def apply(self, query: t.Any, value: t.Any) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("greater than")


class FilterSmaller(BasePyMongoFilter):
    def apply(self, query: t.Any, value: t.Any) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("smaller than")


# Customized type filters
class BooleanEqualFilter(FilterEqual, filters.BaseBooleanFilter):
    def apply(self, query: t.Any, value: t.Any) -> t.Any:
        pass


class BooleanNotEqualFilter(FilterNotEqual, filters.BaseBooleanFilter):
    def apply(self, query: t.Any, value: t.Any) -> t.Any:
        pass
