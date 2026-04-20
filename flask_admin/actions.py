import typing as t
from typing import Any

from flask import redirect
from flask import request

from flask_admin import tools
from flask_admin._compat import text_type
from flask_admin._types import T_RESPONSE
from flask_admin.helpers import flash_errors
from flask_admin.helpers import get_redirect_target


def action(
    name: str, text: str, confirmation: str | None = None
) -> t.Callable[..., t.Any]:
    """
    Use this decorator to expose actions that span more than one
    entity (model, file, etc)

    :param name:
        Action name
    :param text:
        Action text.
    :param confirmation:
        Confirmation text. If not provided, action will be executed
        unconditionally.
    """

    def wrap(f: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
        pass

    return wrap


class ActionsMixin:
    """
    Actions mixin.

    In some cases, you might work with more than one "entity" (model, file, etc) in
    your admin view and will want to perform actions on a group of entities
    simultaneously.

    In this case, you can add this functionality by doing this:
    1. Add this mixin to your administrative view class
    2. Call `init_actions` in your class constructor
    3. Expose actions view
    4. Import `actions.html` library and add call library macros in your template
    """

    def __init__(self) -> None:
        """
        Default constructor.
        """
        self._actions: list[tuple[str, str]] = []
        self._actions_data: dict[str, tuple[Any, str, str | None]] = {}

    def init_actions(self) -> None:
        """
        Initialize list of actions for the current administrative view.
        """
        self._actions: list[tuple[str, str]] = []  # type:ignore[no-redef]
        self._actions_data: dict[str, tuple[Any, str, str | None]] = {}  # type:ignore[no-redef]

        for p in dir(self):
            attr = tools.get_dict_attr(self, p)

            if hasattr(attr, "_action"):
                name, text, desc = attr._action  # type: ignore[union-attr]

                self._actions.append((name, text))

                # TODO: Use namedtuple
                # Reason why we need getattr here - what's in attr is not
                # bound to the object.
                self._actions_data[name] = (getattr(self, p), text, desc)

    def is_action_allowed(self, name: str) -> bool:
        """
        Verify if action with `name` is allowed.

        :param name:
            Action name
        """
        pass

    def get_actions_list(self) -> tuple[list[t.Any], dict[t.Any, t.Any]]:
        """
        Return a list and a dictionary of allowed actions.
        """
        pass

    def handle_action(self, return_view: str | None = None) -> T_RESPONSE:
        """
        Handle action request.

        :param return_view:
            Name of the view to return to after the request.
            If not provided, will return user to the return url in the form
            or the list view.
        """
        pass
