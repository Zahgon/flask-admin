from mongoengine import ValidationError
from wtforms.validators import ValidationError as wtfValidationError

from flask_admin._compat import as_unicode
from flask_admin._compat import itervalues


def make_gridfs_args(value):
    pass


def make_thumb_args(value):
    pass


def format_error(error: ValidationError | wtfValidationError | str) -> str:
    if isinstance(error, ValidationError):
        return as_unicode(error)

    if isinstance(error, wtfValidationError):
        return ". ".join(itervalues(error.to_dict()))  # type: ignore[attr-defined]

    return as_unicode(error)
