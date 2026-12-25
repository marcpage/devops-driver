#!/usr/bin/env python3

"""Data Objects"""

from dataclasses import fields, is_dataclass, MISSING
from json import dumps
from re import fullmatch
from types import UnionType
from typing import Any, Type, TypeVar, get_origin, get_args, Union

T = TypeVar("T")


class DataObject:  # pylint: disable=too-few-public-methods
    """dict like object with fuzzy field matching"""

    def __init__(self, data: dict[str, Any]):
        self.data = data

    def _matches_field(self, name: str, field: str) -> bool:
        name = name.lower()
        field = field.lower()

        if name == field:
            return True

        if name == field.replace(".", "_"):
            return True

        if name == field.split(".")[-1]:
            return True

        return False

    def _parse_value(self, data: Any) -> Any:
        if isinstance(data, dict):
            return DataObject._Dict(self, data)

        if isinstance(data, list):
            return [self._parse_value(d) for d in data]

        return data

    def _get_field(self, name: str, data: dict[str, Any]) -> Any:
        assert name and data, f"name = {name} data = {data}"
        found = [f for f in data if self._matches_field(name, f)]
        assert len(found) in {0, 1}, found

        if len(found) == 1:
            return self._parse_value(data[found[0]])

        return None

    def __getattr__(self, name: str) -> Any:
        return self._get_field(name, self.data)

    def __str__(self) -> str:
        return dumps(self.data, indent=2)

    def __repr__(self) -> str:
        return dumps(self.data, indent=2)

    def lookup(self, path: str, default: Any = None) -> Any:
        """
        Resolves a custom path expression against the underlying data.

        Supported syntax:
            /key/subkey
            .first
            .last
            .split(delimiter)
            /(path=value)

        Examples:
            /id
            /fields/System.Title
            /relations/(/attributes/name=Parent).first/url.split(/).last
            /relations/(/attributes/name=Child)/url.split(/).last
        """

        tokens = self._tokenize(path)
        current = self.data

        try:
            for token in tokens:
                current = self._apply_token(current, token)

        except KeyError:
            return default

        return default if current is None else current

    def convert_to(self, cls: Type[T]) -> T:
        """Convert DataObject into a dataclass instance using metadata."""
        assert is_dataclass(cls), f"{cls} must be a dataclass"

        kwargs: dict[str, Any] = {}

        for field in fields(cls):
            meta = field.metadata
            value = None
            found = False

            if "lookup" in meta:  # Resolve value via metadata
                value = self.lookup(meta["lookup"], meta.get("default"))
                found = True

            if not found or value is None:  # Handle missing case
                if "default" in meta:
                    value = meta["default"]
                elif field.default is not MISSING:
                    value = field.default
                elif field.default_factory is not MISSING:
                    value = field.default_factory()
                else:
                    value = None

            value = self._convert_value(field.type, value)  # Handle nested dataclasses
            kwargs[field.name] = value

        return cls(**kwargs)

    def _convert_value(  # pylint: disable=too-many-return-statements
        self, typ: Any, value: Any
    ) -> Any:
        """Recursively convert values into dataclasses if needed."""
        if value is None:
            return None

        origin = get_origin(typ)

        if origin is None:  # Handle Optional[T] (Union[T, None])
            if isinstance(typ, type) and is_dataclass(typ) and isinstance(value, dict):
                return DataObject(value).convert_to(typ)
            return value

        if origin is list:  # Handle list[T]
            (item_type,) = get_args(typ)
            return [self._convert_value(item_type, v) for v in (value or [])]

        if origin is Union or origin is UnionType:  # Handle Union / Optional
            args = [
                t
                for t in get_args(typ)
                if t is not type(None)  # pylint: disable=unidiomatic-typecheck
            ]
            if args:
                return self._convert_value(args[0], value)

            return value

        return value

    def _tokenize(self, path: str) -> list[str]:
        """Splits a path into tokens while respecting parentheses."""

        path = path.strip("/")

        tokens: list[str] = []
        current: list[str] = []
        depth = 0

        for char in path:
            if char == "/" and depth == 0:
                if current:
                    tokens.append("".join(current))
                    current = []

                continue

            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1

            current.append(char)

        if current:
            tokens.append("".join(current))

        return tokens

    def _apply_token(self, value: Any, token: str) -> Any:
        """
        Applies a token to the current value.

        Supports chained expressions like:
            (...).first
            url.split(/).last.int
        But maintains tokens like:
            System.Title
        """
        segments = token.split(".")
        parts: list[str] = []

        while segments[-1] in ("first", "last", "int") or segments[-1].startswith(
            "split"
        ):
            parts.insert(0, segments.pop())

        parts.insert(0, ".".join(segments))
        current = value
        group = False

        for part in parts:
            current, group = self._apply_part(current, part, group)

        return current

    def _apply_part(  # pylint: disable=too-many-return-statements, too-many-branches
        self, value: Any, part: str, group: bool = False
    ) -> tuple[Any, bool]:
        """Applies a single operation."""
        if value is None:
            return None, group

        if part.startswith("(") and part.endswith(")"):  # List filter
            return self._filter_list(value, part[1:-1]), group

        if part == "first":  # first
            if not value:
                return None, group

            if group:
                return [v[0] for v in value], group

            return value[0], False

        if part == "last":  # last
            if not value:
                return None, group

            if group:
                return [v[-1] for v in value], group

            return value[-1], False

        if part == "int":  # int
            if group:
                return [int(v) for v in value], group

            return int(value), group

        # split(delimiter)
        split_only_match = fullmatch(r"split\((.*?)\)", part)

        if split_only_match:
            delimiter = split_only_match.group(1)

            if isinstance(value, list):
                return [item.split(delimiter) for item in value], group

            return value.split(delimiter), group

        if isinstance(value, dict):  # Dictionary lookup
            return value[part], group

        if isinstance(value, list):  # Apply lookup to all items in a list
            return [self._apply_part(item, part)[0] for item in value], True

        raise ValueError(f"Cannot apply '{part}' to value: {value}")

    def _filter_list(self, items: list[dict[str, Any]], expression: str) -> list[Any]:
        """
        Filters a list using an expression.

        Expression format:
            /path=value

        Example:
            /attributes/name=Parent
        """

        path_expr, expected = expression.split("=", 1)

        result = []

        for item in items:
            actual = DataObject(item).lookup(path_expr)

            if str(actual) == expected:
                result.append(item)

        return result

    class _Dict(dict[str, Any]):
        def __init__(self, dataobject: "DataObject", data: dict[str, Any]):
            self.dataobject = dataobject
            super().__init__(data)

        def __getattr__(self, name: str) -> Any:
            return self.dataobject._get_field(name, self)
