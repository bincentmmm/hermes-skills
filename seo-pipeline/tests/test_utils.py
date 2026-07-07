import time
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils import retry, log_error

def test_retry_succeeds_on_first_try():
    call_count = 0
    @retry(max_attempts=3, delay=0)
    def succeed():
        nonlocal call_count
        call_count += 1
        return "ok"
    assert succeed() == "ok"
    assert call_count == 1

def test_retry_retries_on_failure():
    call_count = 0
    @retry(max_attempts=3, delay=0)
    def fail_twice():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ValueError("not yet")
        return "ok"
    assert fail_twice() == "ok"
    assert call_count == 3

def test_retry_raises_after_max_attempts():
    @retry(max_attempts=2, delay=0)
    def always_fail():
        raise RuntimeError("boom")
    with pytest.raises(RuntimeError, match="boom"):
        always_fail()

def test_log_error_appends_to_file(tmp_path):
    log_file = str(tmp_path / "errors.log")
    log_error("https://example.com", "timeout", log_file)
    content = open(log_file).read()
    assert "https://example.com" in content
    assert "timeout" in content
