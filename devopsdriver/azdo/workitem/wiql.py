#!/usr/bin/env python3


"""Builds a WIQL query
https://learn.microsoft.com/en-us/azure/devops/boards/queries/wiql-syntax?view=azure-devops

SELECT
    [System.Id],
    [System.AssignedTo],
    [System.State],
    [System.Title],
    [System.Tags]
FROM workitems
WHERE
    [System.TeamProject] = 'Design Agile'
    AND [System.WorkItemType] = 'User Story'
    AND [System.State] = 'Active'
ORDER BY [System.ChangedDate] DESC
ASOF '02-11-2020'
"""

from datetime import datetime, date
from typing import Union


class Field:  # pylint: disable=too-few-public-methods
    """column name"""

    SYSTEM = {
        "Id",
        "AssignTo",
        "State",
        "Title",
        "Tags",
        "TeamProject",
        "WorkItemType",
        "ChangedDate",
        "CreatedDate",
    }
    COMMON = {"Priority"}

    def __init__(self, value: str):
        self.value = value

    def __str__(self) -> str:
        if self.value in Field.SYSTEM:
            prefix = "System."

        elif self.value in Field.COMMON:
            prefix = "Microsoft.VSTS.Common."

        else:
            prefix = ""

        return f"[{prefix}{self.value}]"


class OrderBy:  # pylint: disable=too-few-public-methods
    """Order by field"""

    def __init__(self, field: Field | str, order: str = "DESC"):
        self.field = field if isinstance(field, Field) else Field(field)
        self.order = order

    def __str__(self) -> str:
        return f"{self.field} {self.order}"


class Ascending(OrderBy):  # pylint: disable=too-few-public-methods
    """Order by field ascending"""

    def __init__(self, field: Field | str):
        super().__init__(field, "ASC")


class Descending(OrderBy):  # pylint: disable=too-few-public-methods
    """Order by field descending"""

    def __init__(self, field: Field | str):
        super().__init__(field, "DESC")


class Value:  # pylint: disable=too-few-public-methods
    """A constant value"""

    def __init__(self, value: date | datetime | int | float | str):
        self.value = value

    def __str__(self) -> str:
        if isinstance(self.value, datetime):
            return f'"{self.value.strftime("%m/%d/%Y %H:%M:%S")}"'

        if isinstance(self.value, date):
            return f'"{self.value.strftime("%m/%d/%Y")}"'

        if isinstance(self.value, int):
            return str(self.value)

        if isinstance(self.value, float):
            return f"{self.value:0.3f}"

        if isinstance(self.value, str):
            return f'"{self.value}"'  # TODO: escape value  # pylint: disable=fixme

        raise AssertionError("Unknown type")


class IsEmpty:  # pylint: disable=too-few-public-methods
    """Compare a field to a value"""

    def __init__(self, field: Field | str):
        self.field = field if isinstance(field, Field) else Field(field)

    def __str__(self) -> str:
        return f"{str(self.field)} IS EMPTY"


class IsNotEmpty:  # pylint: disable=too-few-public-methods
    """Compare a field to a value"""

    def __init__(self, field: Field | str):
        self.field = field if isinstance(field, Field) else Field(field)

    def __str__(self) -> str:
        return f"{str(self.field)} IS NOT EMPTY"


class Compare:  # pylint: disable=too-few-public-methods
    """Compare a field to a value"""

    def __init__(
        self,
        field: Field | str,
        value: Value | str | date | datetime | int | float,
        operator: str,
        value_is_computed: bool = False,
    ):
        self.left = field if isinstance(field, Field) else Field(field)
        self.right = (
            value if value_is_computed or isinstance(value, Value) else Value(value)
        )
        self.operator = operator

    def __str__(self) -> str:
        return f"{str(self.left)} {self.operator} {str(self.right)}"


class Under(Compare):  # pylint: disable=too-few-public-methods
    """checks for under, like area path or iteration path"""

    def __init__(self, field_name: Field | str, value: Value | str):
        super().__init__(field_name, value, "UNDER")


class In(Compare):  # pylint: disable=too-few-public-methods
    """checks for field in a list of values"""

    def __init__(
        self,
        field: Field | str,
        *values: Value | str | date | datetime | int | float,
    ):
        super().__init__(
            field,
            f"({', '.join(str(v if isinstance(v, Value) else Value(v)) for v in values)})",
            "IN",
            value_is_computed=True,
        )


class NotIn(Compare):  # pylint: disable=too-few-public-methods
    """checks for field in a list of values"""

    def __init__(
        self,
        field: Field | str,
        *values: Value | str | date | datetime | int | float,
    ):
        super().__init__(
            field,
            f"({', '.join(str(v if isinstance(v, Value) else Value(v)) for v in values)})",
            "NOT IN",
            value_is_computed=True,
        )


class Equal(Compare):  # pylint: disable=too-few-public-methods
    """checks for equality"""

    def __init__(
        self, field: Field | str, value: Value | str | date | datetime | int | float
    ):
        super().__init__(field, value, "=")


class NotEqual(Compare):  # pylint: disable=too-few-public-methods
    """checks for equality"""

    def __init__(
        self, field: Field | str, value: Value | str | date | datetime | int | float
    ):
        super().__init__(field, value, "<>")


class LessThan(Compare):  # pylint: disable=too-few-public-methods
    """checks for lass than"""

    def __init__(
        self, field: Field | str, value: Value | str | date | datetime | int | float
    ):
        super().__init__(field, value, "<")


class GreaterThan(Compare):  # pylint: disable=too-few-public-methods
    """checks for greater than"""

    def __init__(
        self, field: Field | str, value: Value | str | date | datetime | int | float
    ):
        super().__init__(field, value, ">")


class LessThanOrEqual(Compare):  # pylint: disable=too-few-public-methods
    """checks for less than or equal"""

    def __init__(
        self, field: Field | str, value: Value | str | date | datetime | int | float
    ):
        super().__init__(field, value, "<=")


class GreaterThanOrEqual(Compare):  # pylint: disable=too-few-public-methods
    """checks for greater than or equal"""

    def __init__(
        self, field: Field | str, value: Value | str | date | datetime | int | float
    ):
        super().__init__(field, value, ">=")


class Expression:  # pylint: disable=too-few-public-methods
    """Join several compares"""

    def __init__(self, operator: str, *compares: "Condition"):
        self.operator = operator
        self.expressions = compares

    def __str__(self) -> str:
        return f" {self.operator} ".join(str(e) for e in self.expressions)


# anything that can be searched for in a WHERE clause
Condition = Union[Compare, IsEmpty, IsNotEmpty, Expression]


class And(Expression):  # pylint: disable=too-few-public-methods
    """Join compares via AND"""

    def __init__(self, *compares: Condition):
        super().__init__("AND", *compares)


class Or(Expression):  # pylint: disable=too-few-public-methods
    """join compares via OR"""

    def __init__(self, *compares: Condition):
        super().__init__("OR", *compares)


class Wiql:
    """Build a WIQL query"""

    def __init__(self) -> None:
        self.selected: list[Field] = [Field("Id")]
        self.search: Condition | None = None
        self.order: tuple[OrderBy | Field | str, ...] = ()
        self.snapshot: Value | str | None = None
        self.source = "WorkItems"
        self.mode_type: str | None = None

    def select(self, *fields: Field | str) -> "Wiql":
        """The fields to select

        Returns:
            Builder: Returns self for chaining
        """
        self.selected = [f if isinstance(f, Field) else Field(f) for f in fields]
        return self

    def where(self, expression: Condition) -> "Wiql":
        """Search criteria

        Args:
            expression (Condition): An expression of what to search for.

        Returns:
            Builder: self for chaining calls
        """
        self.search = expression
        return self

    def from_source(self, source: str) -> "Wiql":
        """Sets the FROM field"""
        self.source = source
        return self

    def mode(self, results_mode: str | None) -> "Wiql":
        """Sets the mode for link queries
        results_mode may be one of: MustContain, MayContain, DoesNotContain, Recursive, None
        """
        self.mode_type = results_mode
        return self

    def order_by(self, *orders: OrderBy | Field | str) -> "Wiql":
        """Set the fields to order the results by

        Returns:
            Builder: Returns self for chaining
        """
        self.order = orders
        return self

    def asof(self, stamp: Value | date | datetime | str) -> "Wiql":
        """Set the view of the data

        Args:
            stamp (Value): The date or datetime in a Value

        Returns:
            Builder: self for chainingd
        """
        assert isinstance(stamp, (Value, date, datetime, str)), stamp
        self.snapshot = stamp if isinstance(stamp, (Value, str)) else Value(stamp)
        return self

    def __str__(self) -> str:
        select = ", ".join(str(s) for s in self.selected)
        where = f" WHERE {self.search}" if self.search else ""
        order = (
            f" ORDER BY {', '.join(str(o) for o in self.order)}" if self.order else ""
        )
        asof = f" ASOF {str(self.snapshot)}" if self.snapshot else ""
        mode = f" MODE({self.mode_type})" if self.mode_type else ""
        return f"SELECT {select} FROM {self.source}{where}{order}{asof}{mode}"
