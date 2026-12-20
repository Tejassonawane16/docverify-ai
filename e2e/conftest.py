import os

import pytest


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    # Locally an installed Chrome can be used: E2E_CHROME=/usr/bin/google-chrome
    path = os.environ.get("E2E_CHROME")
    return {**browser_type_launch_args, **({"executable_path": path} if path else {})}
