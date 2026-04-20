from markupsafe import escape
from markupsafe import Markup
from mongoengine.base import BaseList
from mongoengine.fields import GridFSProxy
from mongoengine.fields import ImageGridFsProxy

from flask_admin.model.typefmt import BASE_FORMATTERS
from flask_admin.model.typefmt import list_formatter

from . import helpers


def grid_formatter(view, value):
    pass


def grid_image_formatter(view, value):
    pass


DEFAULT_FORMATTERS = BASE_FORMATTERS.copy()
DEFAULT_FORMATTERS.update(
    {
        BaseList: list_formatter,
        GridFSProxy: grid_formatter,
        ImageGridFsProxy: grid_image_formatter,
    }
)
