import os
import tempfile

os.environ["MSCS_MODEL_MODE"] = "stand-in"
os.environ["MSCS_STORE_PATH"] = ""
os.environ.setdefault("MSCS_LOG_DIR", tempfile.mkdtemp(prefix="mscs-logs-"))

import pytest

from store import reset_store
from workflow import set_runner


@pytest.fixture(autouse=True)
def _clean():
    reset_store()
    set_runner(None)
    yield
    set_runner(None)
    reset_store()
