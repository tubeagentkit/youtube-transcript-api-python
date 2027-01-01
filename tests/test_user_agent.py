"""Requests name this package, unless the caller's own session already names itself."""

import requests
import responses

from getyoutubetranscript import Client, __version__, signup

API = "https://getyoutubetranscript.com/api/v1"
OURS = f"getyoutubetranscript-python/{__version__}"


@responses.activate
def test_names_the_package_and_version():
    responses.get(f"{API}/credits", json={"success": True, "data": {}})
    responses.post(f"{API}/signup", json={"success": True, "data": {}})
    Client("sk_live_test").get_credits()
    signup("a@example.test")
    assert [c.request.headers["User-Agent"] for c in responses.calls] == [OURS, OURS]
    assert responses.calls[0].request.headers["Authorization"] == "Bearer sk_live_test"


@responses.activate
def test_keeps_the_callers_own_name():
    responses.get(f"{API}/credits", json={"success": True, "data": {}})
    session = requests.Session()
    session.headers["User-Agent"] = "my-app/1.0"
    Client("sk_live_test", session=session).get_credits()
    assert responses.calls[0].request.headers["User-Agent"] == "my-app/1.0"
