#!/usr/bin/env python3


"""Settings that can be in files, environment, or on the command line

Settings can be set on the command line, environment, in the code, or in files.

Priority order:
- in code
- command line
- environment
- files

Files can be JSON or YAML.
They must have .json, .yml, or .yaml extension.
Files can be named after the file passed in (__file__) or "devopsdriver".
All files named after the file passed in have priority over "devopsdriver".
This allows for shared settings for multiple scripts as well as specific settings.
Files can be in an OS-specific preferences location, a series of specified directories,
    or next to the file passed in (__file__).
This allows for secrets, keys, and tokens to be stored on the machine and not in the repo.

Files in the OS specific directories have priority over other files and are stored in:
- macOS: ~/Library/Preferences/
- Windows: %APPDATA%/
- Linux: ~/.devopsdriver/

You can have environment variable substitutions in the values in the files.
For instance, you can specify:

output: ${home}/reports

The `${home}` will be replaced with the value of the HOME environment variable, if it exists.
If the environment variable does not exist, no change is made.

Use case 1: Secrets not in repo
    tokens, passwords, etc can be stored in <pref>/devopsdriver.yml
    This will allow for all scripts to access those secrets
        but they are not in the repo.
    For pipeline runs these secrets can be passed on the command line or in the environment.

Use case 2: common settings among scripts
    Store your common settings in devopsdriver.yml next to your script.
    All scripts in this directory will have access to these settings.
    For instance, say you want all emails sent from the same person.
    You could set 'email: me@domain.com' in devopsdriver.html.
    You could also, store report paths, emails, groups, holidays, etc.
    Any data all scripts may want to have access to.

Use case 3: configurable settings
    Any settings in your script that you may want to configure.
    If your script is `cool_script.py` then put the settings in `cool_script.yml` next to it.
    This could be colors, emails, repos, queries, whatever.

Use case 4: override secrets for specific script
    Overriding secrets stored in `<pref>/devopsdriver.yml` for specific scripts.
    If your script is `cool_script.py` save them to `<pref>/cool_script.yml`.

*Note*: You can override a specific setting in a sub-dictionary.
For instance, say `<pref>/devopsdriver.yml`:

```yaml
api:
    user: johndoe
    password: Setec Astronomy
```

You could override this for `cool_script.py` be adding `<pref>/cool_script.yml`:

```yaml
api:
    user: janedoe
```

johndoe and janedoe share the same password, so you just need to update the `user`
"""

from __future__ import annotations
from collections.abc import Callable
from dataclasses import MISSING, fields, is_dataclass
from json import load
from os.path import dirname, basename, splitext, join
from os import environ as os_environ, makedirs as os_makedirs
from re import compile as regex
from platform import system as os_system
from sys import argv as sys_argv
from getpass import getpass as os_getpass
from typing import Any, TypeVar, Union, cast, get_args, get_origin, get_type_hints

from yaml import safe_load
from keyring import get_password, set_password
from keyring.backends import fail

# for testing
ENVIRON = os_environ
ARGV = sys_argv
SYSTEM = os_system  # pylint: disable=invalid-name
MAKEDIRS = os_makedirs  # pylint: disable=invalid-name
SHARED = "devopsdriver"
PRINT = print  # pylint: disable=invalid-name
GET_PASSWORD = get_password  # pylint: disable=invalid-name
SET_PASSWORD = set_password  # pylint: disable=invalid-name
GET_PASS = os_getpass  # pylint: disable=invalid-name
T = TypeVar("T")
Loader = Callable[[str], dict[str, Any]]
SearchInfo = tuple[str, str, str, Loader]  # extension, name, directory, loader


def _is_instance_of_type(  # pylint: disable=too-many-branches, too-many-return-statements
    value: Any, expected: Any
) -> bool:
    """Check if a value matches an expected type, including support for common typing constructs."""
    if expected is Any:
        return True

    origin = get_origin(expected)
    args = get_args(expected)

    if origin is Union:  # Optional[T] / Union[T1, T2, ...]
        return any(_is_instance_of_type(value, t) for t in args)

    if origin is list:  # list[T]
        if not isinstance(value, list):
            return False

        if not args:
            return True

        item_type = args[0]
        return all(_is_instance_of_type(v, item_type) for v in value)

    if origin is dict:  # dict[K, V]
        if not isinstance(value, dict):
            return False

        if len(args) != 2:
            return True

        key_type, val_type = args
        return all(
            _is_instance_of_type(k, key_type) and _is_instance_of_type(v, val_type)
            for k, v in value.items()
        )

    if origin is tuple:  # tuple[T1, T2] or tuple[T, ...]
        if not isinstance(value, tuple):
            return False

        if not args:
            return True

        if len(args) == 2 and args[1] is Ellipsis:
            return all(_is_instance_of_type(v, args[0]) for v in value)

        if len(value) != len(args):
            return False

        return all(_is_instance_of_type(v, t) for v, t in zip(value, args))

    try:  # Fallback to normal isinstance
        return isinstance(value, expected)

    except TypeError:
        return False  # Covers unsupported runtime checks for some typing constructs


def load_json(path: str) -> dict[str, Any]:
    """Load a dictionary from a JSON file

    Args:
        path (str): Path to JSON file

    Returns:
        dict: The contents as a dictionary, or empty dictioanry if unable to load the file
    """
    try:
        with open(path, "r", encoding="utf-8") as file:
            contents: dict[str, Any] | None = load(file)
            return contents or {}

    except FileNotFoundError:
        return {}


def load_yaml(path: str) -> dict[str, Any]:
    """Load a dictionary from a JSON file

    Args:
        path (str): Path to JSON file

    Returns:
        dict: The contents as a dictionary, or empty dictioanry if unable to load the file
    """
    try:
        with open(path, "r", encoding="utf-8") as file:
            contents: dict[str, Any] | None = safe_load(file)
            return contents or {}

    except FileNotFoundError:
        return {}


class Settings:
    """Settings object"""

    FORMATS: tuple[tuple[str, Loader], ...] = (
        (".yml", load_yaml),
        (".yaml", load_yaml),
        (".json", load_json),
    )
    DEFAULT_PREF_DIR = "Linux"
    PREF_DIR = {
        "Darwin": join(ENVIRON.get("HOME", ""), "Library", "Preferences"),
        "Windows": join(ENVIRON.get("APPDATA", "")),
        "Linux": join(ENVIRON.get("HOME", ""), ".%shared_name%"),
    }
    ENV_VAR_PATTERN = regex(r"\${(\S+)}")

    def __init__(
        self,
        file: str,
        *directories: str,
        shared_name: str | None = None,
        **settings: Any,
    ):
        """Create a settings object using a file, directories to search, and settings overrides

        Args:
            file (str): The basename to use and a directory to search. pass __file__
            *directories (list[str]): You can pass other directories to search for files
            shared_name (str, optional): The name of the common settings file.
                                        Defaults to "devopsdriver".
            **settings (dict[str,str]): Keys you want to directly override in the code
        """
        self.overrides = settings
        search_dirs = [
            Settings.__preferences_dir(SHARED if shared_name is None else shared_name),
            dirname(file),
            *directories,
        ]
        search_info = Settings.__all_paths(
            file, search_dirs, SHARED if shared_name is None else shared_name
        )
        self.search_files = [join(d, n + e) for e, n, d, _ in search_info]
        self.settings = Settings.__find_all_settings(search_info)
        self.opts: dict[str, str] = {}
        self.environ: dict[str, str] = {}
        self.secrets: dict[str, str] = {}

    def __bypass(self, key: str, name: str | None, store: dict[str, str]) -> Settings:
        if name is None:
            for setting_key, store_name in self.settings.get(key, {}).items():
                store[setting_key] = store_name
            return self

        store[key] = name
        return self

    def key(self, key: str, name: str | None = None) -> Settings:
        """Sets a keychain name to map to a settings value.

        Args:
            key (str): The settings key it maps to, dotted for inside dictionary
            name (str): Name of the keychain key
                            If name is not specified, the key is a settings value
                            to lookup up the mappings for keys to switches

        Returns:
            Settings: Returns self so you can chain calls
        """
        return self.__bypass(key, name, self.secrets)

    def cli(self, key: str, name: str | None = None) -> Settings:
        """Sets a command line switch to map to a settings value.

        Args:
            key (str): The settings key it maps to, dotted for inside dictionary
            name (str): Name of the command line switch, eg '-p' or '--path'
                            If name is not specified, the key is a settings value
                            to lookup up the mappings for keys to switches

        Returns:
            Settings: Returns self so you can chain calls
        """
        return self.__bypass(key, name, self.opts)

    def env(self, key: str, name: str | None = None) -> Settings:
        """Sets an environment variable to map to a settings value.

        Args:
            key (str): The settings key it maps to, dotted for inside dictionary
            name (str): Name of the environment variable
                            If name is not specified, the key is a settings value
                            to lookup up the mappings for keys to environment names

        Returns:
            Settings: Returns self so you can chain calls
        """
        return self.__bypass(key, name, self.environ)

    def parse(self, cls: type[T]) -> T:
        """Extract settings into a dataclass for type safety"""
        if not is_dataclass(cls):
            raise TypeError(f"{cls} must be a dataclass type")

        type_hints = get_type_hints(cls)
        kwargs = {}

        for f in fields(cls):
            expected_type = type_hints.get(f.name, Any)

            # Pull from settings if present, otherwise use dataclass default/default_factory
            if self.has(f.name):
                value = self.get(f.name)
            elif f.default is not MISSING:
                value = f.default
            elif f.default_factory is not MISSING:
                value = f.default_factory()
            else:
                raise KeyError(f"Missing required setting: {f.name}")

            if not _is_instance_of_type(value, expected_type):
                raise TypeError(
                    f"Invalid type for '{f.name}': expected {expected_type}, "
                    + f"got {type(value).__name__}"
                )

            kwargs[f.name] = value

        return cast(T, cls(**kwargs))

    @staticmethod
    def __patch_instance(key: str) -> str:
        for env_key, value in ENVIRON.items():
            if env_key.lower() == key.lower():
                return value

        return "${" + key + "}"

    @staticmethod
    def __patch(value: Any) -> Any:
        if isinstance(value, str):
            return Settings.ENV_VAR_PATTERN.sub(
                lambda m: Settings.__patch_instance(m.group(1)), value
            )

        return value

    @staticmethod
    def split_key(key: str) -> tuple[str, str]:
        """Splits a keychain name into service and name

        Args:
            key (str): If there is a / then it is service/name
                        otherwise it is "system"/name

        Returns:
            tuple[str, str]: The service and name
        """
        parts = key.split("/", 1)
        assert len(parts) in {1, 2}, parts
        service = parts[0] if len(parts) == 2 else "system"
        secret_name = parts[1] if len(parts) == 2 else parts[0]
        return (service, secret_name)

    def __lookup(self, key: str, check: bool, default: Any = None) -> Any:
        # Settings passed in override everything
        if key in self.overrides:
            return True if check else self.overrides[key]

        # Settings on the command line take next precedence
        if key in self.opts:
            for nth, name in enumerate(ARGV[1:]):
                if name.lower() == self.opts[key].lower() and nth + 2 < len(ARGV):
                    return True if check else ARGV[nth + 2]

        # Settings in the environment are next
        if key in self.environ:
            for e_key in ENVIRON:
                if e_key.lower() == self.environ[key].lower():
                    return True if check else ENVIRON[e_key]

        # Settings in the keychain are next
        if key in self.secrets:
            value = GET_PASSWORD(*Settings.split_key(self.secrets[key]))

            if value is not None and not isinstance(value, fail.Keyring):
                return True if check else value

        # Last check the files for settings
        keys = key.split(".")
        level = self.settings

        for key_part in keys[:-1]:
            level = level.get(key_part, {})

        if check:
            return keys[-1] in level

        return Settings.__patch(level.get(keys[-1], default))

    def get(self, key: str, default: Any = None) -> Any:
        """Dictionary-like get

        Args:
            key (str): The key to load, dotted format
            default (any, optional): The value to return if there is no value. Defaults to None.

        Returns:
            any: The value or `default` if not found
        """
        return self.__lookup(key, check=False, default=default)

    def has(self, key: str) -> bool:
        """Check if the key exists in any of the environments

        Args:
            key (str): The dotted key

        Returns:
            bool: True if the key exists
        """
        return bool(self.__lookup(key, check=True))

    def __contains__(self, key: str) -> bool:
        return self.has(key)

    def __getitem__(self, key: str) -> Any:
        if not self.has(key):
            raise KeyError(key)

        return self.get(key)

    @staticmethod
    def __preferences_dir(shared_name: str) -> str:

        default_dir = Settings.PREF_DIR[Settings.DEFAULT_PREF_DIR].replace(
            "%shared_name%", shared_name
        )
        directory = Settings.PREF_DIR.get(SYSTEM(), default_dir).replace(
            "%shared_name%", shared_name
        )
        MAKEDIRS(directory, exist_ok=True)
        return directory

    @staticmethod
    def __merge(base: dict[str, Any], new: dict[str, Any]) -> None:
        """Add new information to an existing dictionary, if it doesn't already exist.
            If new has keys that base doesn't, they are added.
            If new has a key that base does and they both are dictionaries, they are merged.

        Args:
            base (dict): The is the existing values to add to
            new (dict): The new values to possible add
        """
        for key in new:
            if key not in base:
                base[key] = new[key]
                continue

            if isinstance(base[key], dict) and isinstance(new[key], dict):
                Settings.__merge(base[key], new[key])

    @staticmethod
    def __all_paths(file: str, directories: list[str], shared: str) -> list[SearchInfo]:
        names = [splitext(basename(file))[0], shared]
        return [
            (e, n, d, f)
            for n in names
            for d in directories
            for e, f in Settings.FORMATS
        ]

    @staticmethod
    def __find_all_settings(search_info: list[SearchInfo]) -> dict[str, Any]:
        settings: dict[str, Any] = {}

        for extension, name, directory, loader in search_info:
            Settings.__merge(settings, loader(join(directory, name + extension)))

        return settings
