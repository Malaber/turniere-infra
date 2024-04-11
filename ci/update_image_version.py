import base64
from os import environ
from pathlib import Path

import requests
from dotenv import set_key

CONFIG_FILES = [
    Path("servers/host001.turnie.re/turniere/config.env"),
]


class CommitInformationMissingError(Exception):
    pass


class UpdateInformationMissingError(Exception):
    pass


try:
    CI_JOB_TOKEN = environ["CI_JOB_TOKEN"]
    CI_COMMIT_BRANCH = environ["CI_COMMIT_BRANCH"]
    CI_PROJECT_ID = environ["CI_PROJECT_ID"]
except KeyError as key_error:
    raise CommitInformationMissingError from key_error

try:
    UPDATE_TARGET = environ["UPDATE_TARGET"]
    UPDATE_COMMIT_SHA = environ["UPDATE_VERSION"]
except KeyError as key_error:
    raise UpdateInformationMissingError from key_error


def update_config_files() -> None:
    """
    Updates the config files with the new version.
    """
    for file in CONFIG_FILES:
        set_key(dotenv_path=file, key_to_set=UPDATE_TARGET, value_to_set=UPDATE_COMMIT_SHA)


def push_updated_config_files_to_gitlab() -> None:
    """
    Pushes the current history file and history additions file contents to gitlab.
    """

    files = [
        ("branch", (None, CI_COMMIT_BRANCH)),
        ("commit_message", (None, "Update Backend Version\n")),
        ("start_branch", (None, CI_COMMIT_BRANCH)),
    ]

    for file in CONFIG_FILES:
        with open(file, "rb") as config_file:
            base_64_config_file = base64.b64encode(config_file.read())
            files += [
                ("actions[][action]", (None, "update")),
                ("actions[][file_path]", (None, str(file.resolve()))),
                ("actions[][encoding]", (None, "base64")),
                ("actions[][content]", (None, base_64_config_file)),
            ]

    headers = {
        "PRIVATE-TOKEN": CI_JOB_TOKEN,
    }

    print(requests.post(
        f"https://gitlab.com/api/v4/projects/{CI_PROJECT_ID}/repository/commits",
        headers=headers,
        files=files,
    ).json())


if __name__ == "__main__":
    update_config_files()
    push_updated_config_files_to_gitlab()
