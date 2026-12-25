#!/usr/bin/env python3


"""An Azure Devops WorkItem"""

from typing import Any, Generic, TypeVar

from msrest.serialization import Model

from devopsdriver.azdo.timestamp import Timestamp
from devopsdriver.dataobject import DataObject

ModelT = TypeVar("ModelT", bound=Model)


class AzureObject(  # pylint: disable=too-few-public-methods
    DataObject, Generic[ModelT]
):
    """Azure WorkItem"""

    def __init__(self, azure_object: ModelT):
        self.raw = azure_object
        super().__init__(self.raw.as_dict())  # type: ignore[no-untyped-call]

    def _parse_value(self, data: Any) -> Any:
        if isinstance(data, str) and Timestamp.is_timestamp(data):
            return Timestamp(data)

        return super()._parse_value(data)

    def _get_field(self, name: str, data: dict[str, Any]) -> Any:
        value = super()._get_field(name, data)

        if value is None and "fields" in data:
            return self._get_field(name, data["fields"])

        return value
