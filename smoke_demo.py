"""Public reviewer smoke test. Never accepts a TMS key or uses real case routes."""
import argparse
import uuid
import httpx


def check(origin):
    with httpx.Client(base_url=origin, timeout=120, headers={"X-Demo": str(uuid.uuid4())}) as client:
        def read(route):
            response = client.get(route)
            response.raise_for_status()
            return response.json()

        def send(awb, text, mode="customer"):
            assert awb.startswith("DEMO") and awb.isalnum()
            response = client.post("/demo/cases/" + awb, json={
                "id": str(uuid.uuid4()), "mode": mode, "text": text
            })
            response.raise_for_status()
            return response.json()

        health = read("/health")
        print("Health", health)
        assert health["status"] == "ok"
        paths = read("/openapi.json")["paths"]
        for route in ("/api/eval/conversations", "/api/eval/conversations/{id}/messages"):
            assert "post" in paths[route]
        rows = read("/demo/cases")["rows"]
        assert len(rows) == 12
        for greeting, language in [("hello","en"),("namaste ji","hinglish"),("नमस्ते","hi"),("வணக்கம்","ta")]:
            for _ in range(2):
                case = send("DEMO000011", greeting)
                assert case["language"] == language and case["status"] == "open"
        case = send("DEMO000011", "morning please")
        assert case["slot"] == "morning"
        date = case["choices"][-1][1]
        assert send("DEMO000011", date)["proposal"]["date"] == date
        assert send("DEMO000011", "yes")["sync"] == "simulated"
        assert not send("DEMO000009", "Flat 12, Park Road, near Library, 560038").get("proposal")
        assert send("DEMO000009", "110016")["proposal"]["city"] == "Delhi"
        assert send("DEMO000009", "yes")["sync"] == "simulated"
        assert send("DEMO000008", "", "take")["status"] == "human"
        assert send("DEMO000008", "STOP")["status"] == "blocked"
        print("PASS: routes, greetings, scheduling, address correction, takeover, opt-out")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin", default="https://dellivery-ndr-rescue-3foo.onrender.com")
    check(parser.parse_args().origin)
