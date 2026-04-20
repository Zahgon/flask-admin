import enum
import typing as t

from sqlalchemy.sql import not_
from sqlalchemy.sql import or_

from flask_admin._types import T_INSTRUMENTED_ATTRIBUTE
from flask_admin._types import T_OPTIONS
from flask_admin._types import T_SQLALCHEMY_COLUMN
from flask_admin._types import T_TRANSLATABLE
from flask_admin._types import T_WIDGET_TYPE
from flask_admin.babel import lazy_gettext
from flask_admin.contrib.sqla import tools
from flask_admin.contrib.sqla._types import T_SQLALCHEMY_QUERY
from flask_admin.model import filters


class BaseSQLAFilter(filters.BaseFilter):
    """
    Base SQLAlchemy filter.
    """

    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN | T_INSTRUMENTED_ATTRIBUTE,
        name: str,
        options: T_OPTIONS = None,
        data_type: T_WIDGET_TYPE = None,
    ) -> None:
        """
        Constructor.

        :param column:
            Model field
        :param name:
            Display name
        :param options:
            Fixed set of options
        :param data_type:
            Client data type
        """
        super().__init__(name, options, data_type)

        self.column = column

    def get_column(
        self, alias: t.Any
    ) -> T_SQLALCHEMY_COLUMN | T_INSTRUMENTED_ATTRIBUTE:
        pass

    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass


# Common filters
class FilterEqual(BaseSQLAFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("equals")


class FilterNotEqual(BaseSQLAFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("not equal")


class FilterLike(BaseSQLAFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("contains")


class FilterNotLike(BaseSQLAFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("not contains")


class FilterGreater(BaseSQLAFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("greater than")


class FilterSmaller(BaseSQLAFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("smaller than")


class FilterEmpty(BaseSQLAFilter, filters.BaseBooleanFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("empty")


class FilterInList(BaseSQLAFilter):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        data_type: T_WIDGET_TYPE = None,
    ) -> None:
        super().__init__(column, name, options, data_type="select2-tags")

    def clean(self, value: str) -> list[str]:
        return [v.strip() for v in value.split(",") if v.strip()]

    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("in list")


class FilterNotInList(FilterInList):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        # NOT IN can exclude NULL values, so "or_ == None" needed to be added
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("not in list")


# Customized type filters
class BooleanEqualFilter(FilterEqual, filters.BaseBooleanFilter):
    def clean(self, value: str) -> bool:
        """
        Convert string value to boolean for database comparison.
        Required for compatibility with psycopg3 which is stricter about type coercion.
        """
        return value == "1"


class BooleanNotEqualFilter(FilterNotEqual, filters.BaseBooleanFilter):
    def clean(self, value: str) -> bool:
        """
        Convert string value to boolean for database comparison.
        Required for compatibility with psycopg3 which is stricter about type coercion.
        """
        return value == "1"


class IntEqualFilter(FilterEqual, filters.BaseIntFilter):
    pass


class IntNotEqualFilter(FilterNotEqual, filters.BaseIntFilter):
    pass


class IntGreaterFilter(FilterGreater, filters.BaseIntFilter):
    pass


class IntSmallerFilter(FilterSmaller, filters.BaseIntFilter):
    pass


class IntInListFilter(filters.BaseIntListFilter, FilterInList):  # type: ignore[misc]
    pass


class IntNotInListFilter(filters.BaseIntListFilter, FilterNotInList):  # type: ignore[misc]
    pass


class FloatEqualFilter(FilterEqual, filters.BaseFloatFilter):
    pass


class FloatNotEqualFilter(FilterNotEqual, filters.BaseFloatFilter):
    pass


class FloatGreaterFilter(FilterGreater, filters.BaseFloatFilter):
    pass


class FloatSmallerFilter(FilterSmaller, filters.BaseFloatFilter):
    pass


class FloatInListFilter(filters.BaseFloatListFilter, FilterInList):  # type: ignore[misc]
    pass


class FloatNotInListFilter(filters.BaseFloatListFilter, FilterNotInList):  # type: ignore[misc]
    pass


class DateEqualFilter(FilterEqual, filters.BaseDateFilter):
    pass


class DateNotEqualFilter(FilterNotEqual, filters.BaseDateFilter):
    pass


class DateGreaterFilter(FilterGreater, filters.BaseDateFilter):
    pass


class DateSmallerFilter(FilterSmaller, filters.BaseDateFilter):
    pass


class DateBetweenFilter(BaseSQLAFilter, filters.BaseDateBetweenFilter):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        data_type: T_WIDGET_TYPE = None,
    ):
        super().__init__(column, name, options, data_type="daterangepicker")

    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass


class DateNotBetweenFilter(DateBetweenFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("not between")


class DateTimeEqualFilter(FilterEqual, filters.BaseDateTimeFilter):
    pass


class DateTimeNotEqualFilter(FilterNotEqual, filters.BaseDateTimeFilter):
    pass


class DateTimeGreaterFilter(FilterGreater, filters.BaseDateTimeFilter):
    pass


class DateTimeSmallerFilter(FilterSmaller, filters.BaseDateTimeFilter):
    pass


class DateTimeBetweenFilter(BaseSQLAFilter, filters.BaseDateTimeBetweenFilter):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        data_type: T_WIDGET_TYPE = None,
    ) -> None:
        super().__init__(column, name, options, data_type="datetimerangepicker")

    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass


class DateTimeNotBetweenFilter(DateTimeBetweenFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("not between")


class TimeEqualFilter(FilterEqual, filters.BaseTimeFilter):
    pass


class TimeNotEqualFilter(FilterNotEqual, filters.BaseTimeFilter):
    pass


class TimeGreaterFilter(FilterGreater, filters.BaseTimeFilter):
    pass


class TimeSmallerFilter(FilterSmaller, filters.BaseTimeFilter):
    pass


class TimeBetweenFilter(BaseSQLAFilter, filters.BaseTimeBetweenFilter):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        data_type: T_WIDGET_TYPE = None,
    ) -> None:
        super().__init__(column, name, options, data_type="timerangepicker")

    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass


class TimeNotBetweenFilter(TimeBetweenFilter):
    def apply(
        self, query: T_SQLALCHEMY_QUERY, value: t.Any, alias: t.Any = None
    ) -> t.Any:
        pass

    def operation(self) -> T_TRANSLATABLE:
        return lazy_gettext("not between")


class EnumEqualFilter(FilterEqual):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> None:
        self.enum_class = column.type.enum_class  # type: ignore[attr-defined]
        super().__init__(column, name, options, **kwargs)

    def clean(self, value: t.Any) -> t.Any:
        if self.enum_class is None:
            return super().clean(value)
        return self.enum_class[value]


class EnumFilterNotEqual(FilterNotEqual):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> None:
        self.enum_class = column.type.enum_class  # type: ignore[attr-defined]
        super().__init__(column, name, options, **kwargs)

    def clean(self, value: t.Any) -> t.Any:
        if self.enum_class is None:
            return super().clean(value)
        return self.enum_class[value]


class EnumFilterEmpty(FilterEmpty):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> None:
        self.enum_class = column.type.enum_class  # type: ignore[attr-defined]
        super().__init__(column, name, options, **kwargs)


class EnumFilterInList(FilterInList):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> None:
        self.enum_class = column.type.enum_class  # type: ignore[attr-defined]
        super().__init__(column, name, options, **kwargs)

    def clean(self, value: t.Any) -> t.Any:
        values = super().clean(value)
        if self.enum_class is not None:
            values = [
                v if isinstance(v, self.enum_class) else self.enum_class[v]
                for v in values
            ]
        return values


class EnumFilterNotInList(FilterNotInList):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> None:
        self.enum_class = column.type.enum_class  # type: ignore[attr-defined]
        super().__init__(column, name, options, **kwargs)

    def clean(self, value: t.Any) -> t.Any:
        values = super().clean(value)
        if self.enum_class is not None:
            values = [
                v if isinstance(v, self.enum_class) else self.enum_class[v]
                for v in values
            ]
        return values


class ChoiceTypeEqualFilter(FilterEqual):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> None:
        super().__init__(column, name, options, **kwargs)

    def apply(
        self, query: T_SQLALCHEMY_QUERY, user_query: str, alias: t.Any = None
    ) -> T_SQLALCHEMY_QUERY:
        pass


class ChoiceTypeNotEqualFilter(FilterNotEqual):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> None:
        super().__init__(column, name, options, **kwargs)

    def apply(
        self, query: T_SQLALCHEMY_QUERY, user_query: str, alias: t.Any = None
    ) -> T_SQLALCHEMY_QUERY:
        pass


class ChoiceTypeLikeFilter(FilterLike):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> None:
        super().__init__(column, name, options, **kwargs)

    def apply(
        self, query: T_SQLALCHEMY_QUERY, user_query: str, alias: t.Any = None
    ) -> T_SQLALCHEMY_QUERY:
        pass


class ChoiceTypeNotLikeFilter(FilterNotLike):
    def __init__(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> None:
        super().__init__(column, name, options, **kwargs)

    def apply(
        self, query: T_SQLALCHEMY_QUERY, user_query: str, alias: t.Any = None
    ) -> T_SQLALCHEMY_QUERY:
        pass


class UuidFilterEqual(FilterEqual, filters.BaseUuidFilter):
    pass


class UuidFilterNotEqual(FilterNotEqual, filters.BaseUuidFilter):
    pass


class UuidFilterInList(filters.BaseUuidListFilter, FilterInList):
    pass


class UuidFilterNotInList(filters.BaseUuidListFilter, FilterNotInList):
    pass


# Base SQLA filter field converter
class FilterConverter(filters.BaseFilterConverter):
    strings = (
        FilterLike,
        FilterNotLike,
        FilterEqual,
        FilterNotEqual,
        FilterEmpty,
        FilterInList,
        FilterNotInList,
    )
    string_key_filters = (
        FilterEqual,
        FilterNotEqual,
        FilterEmpty,
        FilterInList,
        FilterNotInList,
    )
    int_filters = (
        IntEqualFilter,
        IntNotEqualFilter,
        IntGreaterFilter,
        IntSmallerFilter,
        FilterEmpty,
        IntInListFilter,
        IntNotInListFilter,
    )
    float_filters = (
        FloatEqualFilter,
        FloatNotEqualFilter,
        FloatGreaterFilter,
        FloatSmallerFilter,
        FilterEmpty,
        FloatInListFilter,
        FloatNotInListFilter,
    )
    bool_filters = (BooleanEqualFilter, BooleanNotEqualFilter)
    enum = (
        EnumEqualFilter,
        EnumFilterNotEqual,
        EnumFilterEmpty,
        EnumFilterInList,
        EnumFilterNotInList,
    )
    date_filters = (
        DateEqualFilter,
        DateNotEqualFilter,
        DateGreaterFilter,
        DateSmallerFilter,
        DateBetweenFilter,
        DateNotBetweenFilter,
        FilterEmpty,
    )
    datetime_filters = (
        DateTimeEqualFilter,
        DateTimeNotEqualFilter,
        DateTimeGreaterFilter,
        DateTimeSmallerFilter,
        DateTimeBetweenFilter,
        DateTimeNotBetweenFilter,
        FilterEmpty,
    )
    time_filters = (
        TimeEqualFilter,
        TimeNotEqualFilter,
        TimeGreaterFilter,
        TimeSmallerFilter,
        TimeBetweenFilter,
        TimeNotBetweenFilter,
        FilterEmpty,
    )
    choice_type_filters = (
        ChoiceTypeEqualFilter,
        ChoiceTypeNotEqualFilter,
        ChoiceTypeLikeFilter,
        ChoiceTypeNotLikeFilter,
        FilterEmpty,
    )
    uuid_filters = (
        UuidFilterEqual,
        UuidFilterNotEqual,
        FilterEmpty,
        UuidFilterInList,
        UuidFilterNotInList,
    )
    arrow_type_filters = (DateTimeGreaterFilter, DateTimeSmallerFilter, FilterEmpty)

    def convert(
        self, type_name: str, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter] | None:
        filter_name = type_name.lower()

        if filter_name in self.converters:
            return self.converters[filter_name](column, name, **kwargs)

        return None

    @filters.convert(
        "string",
        "char",
        "unicode",
        "varchar",
        "tinytext",
        "text",
        "mediumtext",
        "longtext",
        "unicodetext",
        "nchar",
        "nvarchar",
        "ntext",
        "citext",
        "emailtype",
        "URLType",
        "IPAddressType",
    )
    def conv_string(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert("UUIDType", "ColorType", "TimezoneType", "CurrencyType")
    def conv_string_keys(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert("boolean", "tinyint")
    def conv_bool(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert(
        "int",
        "integer",
        "smallinteger",
        "smallint",
        "biginteger",
        "bigint",
        "mediumint",
    )
    def conv_int(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert(
        "float", "real", "decimal", "numeric", "double_precision", "double"
    )
    def conv_float(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert("date")
    def conv_date(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert("datetime", "datetime2", "timestamp", "smalldatetime")
    def conv_datetime(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert("time")
    def conv_time(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert("ChoiceType")
    def conv_sqla_utils_choice(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert("ArrowType")
    def conv_sqla_utils_arrow(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert("enum")
    def conv_enum(
        self,
        column: T_SQLALCHEMY_COLUMN,
        name: str,
        options: T_OPTIONS = None,
        **kwargs: t.Any,
    ) -> list[BaseSQLAFilter]:
        pass

    @filters.convert("uuid")
    def conv_uuid(
        self, column: T_SQLALCHEMY_COLUMN, name: str, **kwargs: t.Any
    ) -> list[BaseSQLAFilter]:
        pass
