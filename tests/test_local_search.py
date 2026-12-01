from web_desk import Workspace


def test_offline_traveler_workspace(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    desk = Workspace()
    try:
        def ask(question):
            return desk.ask("2027-01-12", question, [])
        status = ask("What is the latest report for CJ411?")
        assert status["source"]["id"] == "cedar-ops-0112"
        assert status["answer"] == status["source"]["text"]
        assert ask("What is the change fee for Marigold economy?")["source"]["id"] == "marigold-standard"
        assert ask("What is the status of XX999?")["review"]
        assert ask("What is the meal on CJ411?")["source"] is None
        assert ask("What is the change fee?")["source"] is None
    finally:
        desk.close()
