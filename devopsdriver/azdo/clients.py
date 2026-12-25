#!/usr/bin/env python3


"""Establish a connection to Azure Devops

API Documented here:
https://github.com/microsoft/azure-devops-python-api
"""

from collections.abc import Callable
from typing import Any

from azure.devops.connection import Connection as AzureConnection
from msrest.authentication import BasicAuthentication as MSBasicAuthentication

from devopsdriver.settings import Settings
from devopsdriver.azdo.workitem.client import Client as WIClient
from devopsdriver.azdo.pipeline.client import Client as PLClient
from devopsdriver.azdo.builds.client import Client as BClient

# for testing
CONNECTION = AzureConnection
AUTHENTICATION = MSBasicAuthentication


class Azure:  # pylint: disable=too-few-public-methods,too-many-instance-attributes
    """A connection to Azure clients"""

    class _Client:
        def __init__(self, client: Any):
            self.client = client

    def __init__(
        self,
        settings: Settings | None = None,
        token: str | None = None,
        url: str | None = None,
        **clients: bool,
    ):
        if not token or not url:
            settings = (
                Settings(__file__).key("secrets") if settings is None else settings
            )
            assert (token or "azure.token" in settings) and (
                url or "azure.url" in settings
            ), "azure.token and azure.url not found in:\n" + "\n".join(
                settings.search_files
            )
            url = settings["azure.url"] if url is None else url
            token = settings["azure.token"] if token is None else token
            assert token is not None and url is not None, "azure token or url is null"

        self.connection = CONNECTION(base_url=url, creds=AUTHENTICATION("", token))
        client_calls: dict[str, Callable[[], Any]] = {
            "workitem": self.connection.clients_v7_1.get_work_item_tracking_client,
            "pipeline": self.connection.clients_v7_1.get_pipelines_client,
            "task": self.connection.clients_v7_1.get_task_agent_client,
            "git": self.connection.clients_v7_1.get_git_client,
            "core": self.connection.clients_v7_1.get_core_client,
            "build": self.connection.clients_v7_1.get_build_client,
            "identity": self.connection.clients_v7_1.get_identity_client,
            "graph": self.connection.clients_v7_1.get_graph_client,
        }
        unsupported_clients = set(clients) - set(client_calls)
        assert not unsupported_clients, f"{unsupported_clients} not supported"
        self.workitem = WIClient(Azure.__client("workitem", clients, client_calls))
        self.pipeline = PLClient(Azure.__client("pipeline", clients, client_calls))
        self.core = Azure._Client(Azure.__client("core", clients, client_calls))
        self.task = Azure._Client(Azure.__client("task", clients, client_calls))
        self.git = Azure._Client(Azure.__client("git", clients, client_calls))
        self.build = BClient(Azure.__client("build", clients, client_calls))
        self.identity = Azure._Client(Azure.__client("identity", clients, client_calls))
        self.graph = Azure._Client(Azure.__client("graph", clients, client_calls))

    @staticmethod
    def __client(
        name: str, clients: dict[str, bool], calls: dict[str, Callable[[], Any]]
    ) -> Any:
        if clients and not clients.get(name, False):
            return None

        return calls[name]()
