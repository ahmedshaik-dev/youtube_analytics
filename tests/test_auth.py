import pytest, sys
sys.path.insert(0, '..')
from auth.oauth import safe_api_call, BLOCKED_METHODS

class FakeResource:
    def insert(self, **kw): return type('R', (), {'execute': lambda self: 'inserted'})()
    def list(self, **kw): return type('R', (), {'execute': lambda self: {'items': []}})()

def test_safe_api_call_blocks_insert():
    r = FakeResource()
    with pytest.raises(PermissionError, match="Write blocked"):
        safe_api_call(r, "insert", body={})

def test_safe_api_call_allows_list():
    r = FakeResource()
    result = safe_api_call(r, "list")
    assert result == {'items': []}

def test_blocked_methods_list():
    for m in ["insert", "update", "delete", "set", "bind", "rate"]:
        assert m in BLOCKED_METHODS
