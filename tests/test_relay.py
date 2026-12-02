"""The private relay for Gemini Enterprise (hunar/relay.py), and Hunar's /a2a accepting only its key.

On Cloud Run, Gemini Enterprise's ID token reaches a public service without its signature, and a forged one reaches it
too, so Hunar trusts a relayed call only by the shared key; Cloud Run's invoker check on the relay does the rest.
"""

import httpx
from fastapi.testclient import TestClient

from hunar import relay
from hunar.app import create
from hunar.config import ROOT, load_settings

HUNAR = "https://hunar.example.run.app/a2a"
RELAY = "https://hunar-a2a.example.run.app/a2a"
KEY = "k-3f9a1c2e7b"
ASK = {"jsonrpc": "2.0", "id": "1", "method": "message/send",
       "params": {"message": {"kind": "message", "role": "user", "messageId": "m1",
                              "parts": [{"kind": "text", "text": "What's waiting for me?"}]}}}


def hunar(tmp_path, key=KEY):
    # a2a_auth stays "google": without the key, a call still needs a verifiable ID token
    return create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None, a2a_url=RELAY,
                                a2a_auth="google", a2a_relay_key=key, a2a_as="meena"), live_client=object())


def test_the_relay_key_lets_a_call_in_without_an_id_token(tmp_path):
    app = hunar(tmp_path)
    with TestClient(app) as client:
        r = client.post("/a2a", json=ASK, headers={"X-Hunar-Relay": KEY})
        assert r.status_code == 200 and r.json()["result"]["kind"] == "message"
    turn = [e for e in app.state.store.events() if e["kind"] == "a2a_turn"][-1]
    assert turn["caller"] == "relay" and turn["person"] == "meena"


def test_a_wrong_or_unset_key_is_refused(tmp_path):
    for key, sent in ((KEY, "guess"), (KEY, ""), (None, "anything")):
        app = hunar(tmp_path / f"{key}-{sent}", key=key)
        with TestClient(app) as client:
            r = client.post("/a2a", json=ASK, headers={"X-Hunar-Relay": sent})
            assert r.status_code == 401 and "bad relay key" in r.json()["error"]["message"]


def test_card_links_use_hunars_own_url_not_the_relays(tmp_path):
    """The senior's clip on a finding card is fetched by the viewer's browser, which can't pass the private relay."""
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None, a2a_url=RELAY,
                               a2a_relay_key=KEY, a2a_as="ramesh", public_url="https://hunar.example.run.app"),
                 live_client=object())
    app.state.store.add_learning(asset_tag="P-101", text="Spacer worn.", quote="Spacer ghisa hua tha.", said_by="Arjun",
                                 quote_score=0.9, pcm=b"\x00\x01" * 16000)
    with TestClient(app) as client:
        body = client.post("/a2a", json=ASK, headers={"X-Hunar-Relay": KEY}).text
    assert "https://hunar.example.run.app/api/clips/" in body
    assert "hunar-a2a.example.run.app/api/clips" not in body


def test_a_signature_stripped_token_alone_is_still_refused(tmp_path):
    """What Cloud Run hands a public service: the token without its signature. A forger can send the same."""
    with TestClient(hunar(tmp_path)) as client:
        r = client.post("/a2a", json=ASK, headers={"X-Serverless-Authorization": "Bearer e30.e30.SIGNATURE_REMOVED_BY_GOOGLE"})
        assert r.status_code == 401 and "bad ID token" in r.json()["error"]["message"]


def test_the_relay_forwards_the_call_with_the_key_and_drops_the_id_token(tmp_path):
    app = hunar(tmp_path)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(url=str(request.url), headers=dict(request.headers))
        with TestClient(app) as client:  # hand it to Hunar, as Cloud Run would
            r = client.request(request.method, request.url.path, content=request.content,
                               headers={k: v for k, v in request.headers.items() if k not in ("host", "content-length")})
        return httpx.Response(r.status_code, content=r.content, headers={"content-type": r.headers["content-type"]})

    front = relay.create(target=HUNAR, key=KEY, transport=httpx.MockTransport(handler))
    with TestClient(front) as client:
        r = client.post("/a2a", json=ASK, headers={"X-Serverless-Authorization": "Bearer e30.e30.SIGNATURE_REMOVED_BY_GOOGLE",
                                                   "X-A2A-Extensions": "https://a2ui.org/a2a-extension/a2ui/v0.8"})
        assert r.status_code == 200 and r.json()["result"]["kind"] == "message"
        assert seen["url"] == HUNAR
        assert seen["headers"]["x-hunar-relay"] == KEY
        assert "x-serverless-authorization" not in seen["headers"]
        assert seen["headers"]["x-a2a-extensions"].endswith("v0.8")
        # the agent card comes through the relay too, naming the relay's URL
        card = client.get("/.well-known/agent-card.json")
        assert card.status_code == 200 and card.json()["url"] == RELAY
        assert seen["url"] == "https://hunar.example.run.app/.well-known/agent-card.json"


def test_the_summary_counts_read_right(tmp_path):
    """Seen live in Gemini Enterprise: "2 work order to approves"."""
    app = hunar(tmp_path)
    store = app.state.store
    for problem in ("Seal leak", "Bearing noise"):
        w = store.draft_order(asset_tag="P-101", problem=problem, action="Inspect", parts=[], priority="high", readback="")
        store.set_order_status(w.id, "pending_approval", allowed_from=("draft",))
    with TestClient(app) as client:
        text = client.post("/a2a", json=ASK, headers={"X-Hunar-Relay": KEY}).json()["result"]["parts"][0]["text"]
    assert text == "Meena, waiting for you: 2 work orders to approve."
