import io
import os.path as op
import time
import typing as t
from datetime import datetime
from datetime import timedelta

try:
    from azure.core.exceptions import ResourceExistsError
    from azure.storage.blob import BlobProperties
    from azure.storage.blob import BlobServiceClient
    from azure.storage.blob import ContainerClient
except ImportError as e:
    raise Exception(
        "Could not import `azure.storage.blob`. "
        "Enable `azure-blob-storage` integration "
        "by installing `flask-admin[azure-blob-storage]`"
    ) from e

import flask

from . import BaseFileAdmin
from . import BaseFileStorage


class AzureStorage(BaseFileStorage):
    """
    Storage object representing files on an Azure Storage container.

    Usage::

        from flask_admin.contrib.fileadmin import BaseFileAdmin
        from flask_admin.contrib.fileadmin.azure import AzureStorage

        class MyAzureAdmin(BaseFileAdmin):
            # Configure your class however you like
            pass

        fileadmin_view = MyAzureAdmin(storage=AzureStorage(...))

    """

    _fakedir = ".dir"
    _copy_poll_interval_seconds = 1
    _send_file_lookback = timedelta(minutes=15)
    _send_file_validity = timedelta(hours=1)
    separator = "/"

    def __init__(
        self,
        blob_service_client: BlobServiceClient,
        container_name: str,
        on_windows: bool = False,
    ):
        """
        Constructor

        :param blob_service_client:
            BlobServiceClient for the Azure Blob Storage account

        :param container_name:
            Name of the container that the files are on.

        :param on_windows:
            True for Windows storage, this parameter is needed only if your
            azure storage on Windows while your host is Linux and vice
            versa.
        """
        self._client = blob_service_client
        self._container_name = container_name
        self.on_windows = on_windows
        try:
            self._client.create_container(self._container_name)
        except ResourceExistsError:
            pass

    @property
    def _container_client(self) -> ContainerClient:
        pass

    @classmethod
    def _get_blob_last_modified(cls, blob: BlobProperties) -> float:
        pass

    @classmethod
    def _ensure_blob_path(cls, path: str | None) -> str | None:
        if path is None:
            return None

        path_parts = path.split(op.sep)
        return cls.separator.join(path_parts).lstrip(cls.separator)

    def get_files(
        self, path: str, directory: str | None
    ) -> list[tuple[str, str, bool, int, float]]:
        pass

    def is_dir(self, path: str | None) -> bool:
        path = self._ensure_blob_path(path)

        blobs = self._container_client.list_blobs(name_starts_with=path)
        for blob in blobs:
            if blob.name != path:
                return True
        return False

    def path_exists(self, path: str | None) -> bool:
        path = self._ensure_blob_path(path)

        if path == self.get_base_path():
            return True

        if path is None:
            return False

        # Return true if it exists as either a directory or a file
        for _ in self._container_client.list_blobs(name_starts_with=path):
            return True
        return False

    def get_base_path(self) -> str:
        return ""

    def get_breadcrumbs(self, path: str | None) -> list[tuple[str, str]]:
        pass

    def send_file(self, file_path: str) -> flask.Response:
        path = self._ensure_blob_path(file_path)
        if path is None:
            raise ValueError("No path provided")
        blob = self._container_client.get_blob_client(path).download_blob()
        if not blob.properties or not blob.properties.has_key("content_settings"):
            raise ValueError("Blob has no properties")
        mime_type = blob.properties["content_settings"]["content_type"]
        blob_file = io.BytesIO()
        blob.readinto(blob_file)
        blob_file.seek(0)
        return flask.send_file(
            blob_file,
            mimetype=mime_type,
            as_attachment=True,
            download_name=path,
        )

    def read_file(self, path: str | None) -> bytes:
        pass

    def write_file(self, path: str | None, content: t.Any) -> None:
        pass

    def save_file(self, path: str | None, file_data: t.Any) -> None:
        pass

    def delete_tree(self, directory: str | None) -> None:
        directory = self._ensure_blob_path(directory)

        for blob in self._container_client.list_blobs(directory):
            self._container_client.delete_blob(blob.name)

    def delete_file(self, file_path: str | None) -> None:
        file_path = self._ensure_blob_path(file_path)
        if file_path is None:
            raise ValueError("No path provided")
        self._container_client.delete_blob(file_path)

    def make_dir(self, path: str | None, directory: str | None) -> None:
        path = self._ensure_blob_path(path)
        directory = self._ensure_blob_path(directory)
        if path is None or directory is None:
            raise ValueError("No path provided")
        blob = self.separator.join([path, directory, self._fakedir])
        blob = blob.lstrip(self.separator)
        self._container_client.upload_blob(blob, b"")

    def _copy_blob(self, src: str, dst: str) -> None:
        pass

    def _rename_file(self, src: str, dst: str) -> None:
        pass

    def _rename_directory(self, src: str, dst: str) -> None:
        pass

    def rename_path(
        self,
        src: str,
        dst: str,
    ) -> None:
        pass


class AzureFileAdmin(BaseFileAdmin):
    """
    Simple Azure Blob Storage file-management interface.

        :param container_name:
            Name of the container that the files are on.

        :param connection_string:
            Azure Blob Storage Connection String

    Sample usage::
        from azure.storage.blob import BlobServiceClient
        from flask_admin import Admin
        from flask_admin.contrib.fileadmin.azure import AzureFileAdmin

        admin = Admin()
        client = BlobServiceClient.from_connection_string("my-connection-string")
        admin.add_view(AzureFileAdmin(client, 'files_container')
    """

    def __init__(
        self,
        blob_service_client: BlobServiceClient,
        container_name: str,
        on_windows: bool = False,
        *args: t.Any,
        **kwargs: t.Any,
    ) -> None:
        storage = AzureStorage(
            blob_service_client, container_name, on_windows=on_windows
        )
        super().__init__(*args, storage=storage, **kwargs)  # type: ignore[misc]
