from typing import TYPE_CHECKING

from geoalchemy2.elements import WKBElement
from geoalchemy2.shape import to_shape
from markupsafe import Markup
from sqlalchemy import func
from wtforms.widgets import html_params

from flask_admin._types import T_COLUMN_TYPE_FORMATTERS
from flask_admin.contrib.sqla._compat import _get_deprecated_session
from flask_admin.contrib.sqla.typefmt import DEFAULT_FORMATTERS as BASE_FORMATTERS

if TYPE_CHECKING:
    from flask_admin.contrib.geoa import ModelView


def geom_formatter(view: "ModelView", value: WKBElement, name: str) -> str:
    pass


DEFAULT_FORMATTERS: T_COLUMN_TYPE_FORMATTERS = BASE_FORMATTERS.copy()
DEFAULT_FORMATTERS[WKBElement] = geom_formatter  # type: ignore[assignment]
