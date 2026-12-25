"""initialize azure module"""

# re export symbols for easier use
from .azureobject import AzureObject
from .clients import Azure
from .timestamp import Timestamp

from .workitem.wiql import Wiql, Value, Field
from .workitem.wiql import Ascending, Descending, And, Or, In, NotIn, Under
from .workitem.wiql import Equal, NotEqual, LessThanOrEqual, GreaterThanOrEqual
from .workitem.wiql import IsEmpty, IsNotEmpty, LessThan, GreaterThan

__all__ = [
    "AzureObject",
    "Azure",
    "Timestamp",
    "Wiql",
    "Value",
    "Field",
    "Ascending",
    "Descending",
    "And",
    "Or",
    "In",
    "NotIn",
    "Under",
    "Equal",
    "NotEqual",
    "LessThanOrEqual",
    "GreaterThanOrEqual",
    "IsEmpty",
    "IsNotEmpty",
    "LessThan",
    "GreaterThan",
]
