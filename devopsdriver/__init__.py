"""DevOps tools"""

from .settings import Settings
from .sendmail import send_email
from .template import Template
from .azdo.clients import Azure
from .github.client import Github

__all__ = ["Settings", "send_email", "Template", "Azure", "Github"]

__version__ = "0.1.60"
__author__ = "Marc Page"
__credits__ = ""
