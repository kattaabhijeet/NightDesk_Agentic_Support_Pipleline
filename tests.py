import json
import sys
import pytest
from unittest.mock import MagicMock, patch, mock_open

# ---------------------------------------------------------------------------
# Shared mock constants
# ---------------------------------------------------------------------------
MOCK_TRIAGE    = {"category": "Technical", "urgency": "Critical", "priority_score": 95, "reasoning": "Test"}
MOCK_EXTRACT   = {"extracted_text": "log data", "key_entities": ["503"]}
MOCK_RETRIEVAL = {"relevant_articles": ["KB-001"], "similar_tickets": ["T-0899"], "ticket_history": "No history"}
MOCK_DRAFT     = {"draft_response": "Investigating.", "confidence_score": 90, "citations": ["KB-001"], "needs_human_review": True}


@pytest.fixture()
def flask_client():
    with patch("agents.run_triage_agent", return_value=MOCK_TRIAGE), \
         patch("agents.run_extraction_agent", return_value=MOCK_EXTRACT), \
         patch("agents.run_retrieval_agent", return_value=MOCK_RETRIEVAL), \
         patch("agents.run_drafting_agent", return_value=MOCK_DRAFT):
        if "app" in sys.modules:
            del sys.modules["app"]
        from app import app as flask_app
        flask_app.config["TESTING"] = True
        with flask_app.test_client() as client:
            yield client


# ---------------------------------------------------------------------------
# SECTION 1 - Flask Route Tests
# ---------------------------------------------------------------------------

class TestRouteGET:
    def test_homepage_returns_200(self, flask_client):
        assert flask_client.get("/").status_code == 200

    def test_homepage_contains_all_ticket_ids(self, flask_client):
        html = flask_client.get("/").data.decode()
        for tid in ["T-1001", "T-1002", "T-1003"]:
            assert tid in html, f"Missing ticket {tid} on homepage"


class TestRouteValidation:
    def test_missing_ticket_id_returns_400(self, flask_client):
        r = flask_client.post("/tickets", json={}, content_type="application/json")
        assert r.status_code == 400
        assert r.get_json()["status"] == "error"

    def test_none_ticket_id_returns_400(self, flask_client):
        r = flask_client.post("/tickets", json={"ticket_id": None}, content_type="application/json")
        assert r.status_code == 400

    def test_unknown_ticket_returns_404(self, flask_client):
        r = flask_client.post("/tickets", json={"ticket_id": "T-9999"}, content_type="application/json")
        assert r.status_code == 404
        body = r.get_json()
        assert body["status"] == "error"
        assert "T-9999" in body["message"]

    def test_invalid_json_returns_400(self, flask_client):
        r = flask_client.post("/tickets", data=b"not json", content_type="application/json")
        assert r.status_code == 400


class TestRouteHappyPath:
    @pytest.mark.parametrize("ticket_id", ["T-1001", "T-1002", "T-1003"])
    def test_valid_ticket_returns_200(self, flask_client, ticket_id):
        r = flask_client.post("/tickets", json={"ticket_id": ticket_id}, content_type="application/json")
        assert r.status_code == 200
        body = r.get_json()
        assert body["status"] == "success"
        assert body["ticket_id"] == ticket_id

    def test_response_has_all_pipeline_stages(self, flask_client):
        r = flask_client.post("/tickets", json={"ticket_id": "T-1001"}, content_type="application/json")
        body = r.get_json()
        for key in ["triage", "extraction", "retrieval", "draft"]:
            assert key in body, f"Missing key: {key}"

    def test_triage_has_correct_schema(self, flask_client):
        r = flask_client.post("/tickets", json={"ticket_id": "T-1001"}, content_type="application/json")
        triage = r.get_json()["triage"]
        for key in ["category", "urgency", "priority_score", "reasoning"]:
            assert key in triage

    def test_draft_has_correct_schema(self, flask_client):
        r = flask_client.post("/tickets", json={"ticket_id": "T-1001"}, content_type="application/json")
        draft = r.get_json()["draft"]
        for key in ["draft_response", "confidence_score", "citations", "needs_human_review"]:
            assert key in draft


class TestRoutePipelineError:
    def test_agent_exception_returns_500_json(self, flask_client):
        # app.py imports run_triage_agent into its own namespace at load time,
        # so we must patch app.run_triage_agent (not agents.run_triage_agent).
        with patch("app.run_triage_agent", side_effect=RuntimeError("API down")):
            r = flask_client.post("/tickets", json={"ticket_id": "T-1001"}, content_type="application/json")
        assert r.status_code == 500
        body = r.get_json()
        assert body["status"] == "error"
        assert "API down" in body["message"]


# ---------------------------------------------------------------------------
# SECTION 2 - Agent Logic Tests
# ---------------------------------------------------------------------------

def _make_tool_response(name, payload):
    block = MagicMock()
    block.type = "tool_use"
    block.name = name
    block.input = payload
    r = MagicMock()
    r.content = [block]
    return r

def _empty_response():
    r = MagicMock()
    r.content = []
    return r


class TestTriageAgent:
    @patch("agents.client")
    def test_returns_correct_fields(self, mc):
        mc.messages.create.return_value = _make_tool_response(
            "output_triage_result",
            {"category": "Billing", "urgency": "High", "priority_score": 80, "reasoning": "double charge"}
        )
        from agents import run_triage_agent
        result = run_triage_agent({"ticket_id": "T-1002", "subject": "Billing", "description": "Charged twice"})
        assert result["category"] == "Billing"
        assert result["priority_score"] == 80

    @patch("agents.client")
    def test_returns_empty_dict_when_no_tool_use(self, mc):
        mc.messages.create.return_value = _empty_response()
        from agents import run_triage_agent
        assert run_triage_agent({"ticket_id": "X", "subject": "x", "description": "x"}) == {}

    @patch("agents.client")
    def test_prompt_includes_subject_and_description(self, mc):
        mc.messages.create.return_value = _make_tool_response(
            "output_triage_result",
            {"category": "Technical", "urgency": "Low", "priority_score": 10, "reasoning": "ok"}
        )
        from agents import run_triage_agent
        run_triage_agent({"ticket_id": "T-1001", "subject": "MySubject", "description": "MyDesc"})
        user_content = mc.messages.create.call_args.kwargs["messages"][0]["content"]
        assert "MySubject" in user_content
        assert "MyDesc" in user_content

    @patch("agents.client")
    def test_uses_correct_tool_choice(self, mc):
        mc.messages.create.return_value = _make_tool_response(
            "output_triage_result",
            {"category": "X", "urgency": "Low", "priority_score": 1, "reasoning": "."}
        )
        from agents import run_triage_agent
        run_triage_agent({"ticket_id": "X", "subject": "x", "description": "x"})
        assert mc.messages.create.call_args.kwargs["tool_choice"]["name"] == "output_triage_result"


class TestExtractionAgent:
    @patch("agents.client")
    def test_no_attachments_sends_placeholder(self, mc):
        mc.messages.create.return_value = _make_tool_response(
            "output_extraction_result", {"extracted_text": "none", "key_entities": []}
        )
        from agents import run_extraction_agent
        run_extraction_agent({"subject": "Test", "attachments": []})
        contents = mc.messages.create.call_args.kwargs["messages"][0]["content"]
        texts = [c["text"] for c in contents if c.get("type") == "text"]
        assert any("No attachments" in t for t in texts)

    @patch("agents.client")
    @patch("os.path.exists", return_value=True)
    @patch("builtins.open", mock_open(read_data="line1 line2"))
    def test_text_attachment_injected_into_prompt(self, mock_exists, mc):
        mc.messages.create.return_value = _make_tool_response(
            "output_extraction_result", {"extracted_text": "line1", "key_entities": []}
        )
        from agents import run_extraction_agent
        run_extraction_agent({"subject": "Test", "attachments": ["error_log.txt"]})
        contents = mc.messages.create.call_args.kwargs["messages"][0]["content"]
        texts = [c["text"] for c in contents if c.get("type") == "text"]
        assert any("error_log.txt" in t for t in texts)

    @patch("agents.client")
    def test_returns_empty_dict_when_no_tool_use(self, mc):
        mc.messages.create.return_value = _empty_response()
        from agents import run_extraction_agent
        assert run_extraction_agent({"subject": "x", "attachments": []}) == {}


class TestDraftingAgent:
    @patch("agents.client")
    def test_returns_all_required_fields(self, mc):
        mc.messages.create.return_value = _make_tool_response(
            "output_draft_resolution",
            {"draft_response": "Sorry.", "confidence_score": 88, "citations": ["KB-001"], "needs_human_review": True}
        )
        from agents import run_drafting_agent
        result = run_drafting_agent({"subject": "X"}, {"urgency": "Critical"}, {"relevant_articles": ["KB-001"]})
        assert result["confidence_score"] == 88
        assert result["needs_human_review"] is True
        assert "KB-001" in result["citations"]

    @patch("agents.client")
    def test_returns_empty_dict_when_no_tool_use(self, mc):
        mc.messages.create.return_value = _empty_response()
        from agents import run_drafting_agent
        assert run_drafting_agent({}, {}, {}) == {}

    @patch("agents.client")
    def test_context_is_injected_into_prompt(self, mc):
        mc.messages.create.return_value = _make_tool_response(
            "output_draft_resolution",
            {"draft_response": "x", "confidence_score": 50, "citations": [], "needs_human_review": False}
        )
        from agents import run_drafting_agent
        run_drafting_agent({}, {"urgency": "UniqueUrgency123"}, {"ticket_history": "UniqueHistory456"})
        user_content = mc.messages.create.call_args.kwargs["messages"][0]["content"]
        assert "UniqueUrgency123" in user_content
        assert "UniqueHistory456" in user_content


# ---------------------------------------------------------------------------
# SECTION 3 - MCP Server Tool Tests (pure logic, no server needed)
# ---------------------------------------------------------------------------

class TestSearchKnowledgeBase:
    def test_finds_article_by_title_keyword(self):
        from mcp_server import search_knowledge_base
        result = json.loads(search_knowledge_base("503"))
        assert any("503" in r["title"] or "503" in r["content"] for r in result)

    def test_finds_article_by_content_keyword(self):
        from mcp_server import search_knowledge_base
        result = json.loads(search_knowledge_base("refund"))
        assert len(result) > 0

    def test_case_insensitive_search(self):
        from mcp_server import search_knowledge_base
        assert search_knowledge_base("okta") == search_knowledge_base("OKTA")

    def test_returns_no_results_string_for_unknown_query(self):
        from mcp_server import search_knowledge_base
        assert search_knowledge_base("xyzzy_zzz_9999") == "No relevant articles found."


class TestGetSimilarResolvedTickets:
    def test_billing_query_finds_billing_ticket(self):
        from mcp_server import get_similar_resolved_tickets
        result = json.loads(get_similar_resolved_tickets("charged twice billing subscription refund"))
        assert any(t["id"] == "T-0542" for t in result)

    def test_503_query_finds_outage_ticket(self):
        from mcp_server import get_similar_resolved_tickets
        result = json.loads(get_similar_resolved_tickets("503 error dashboard outage unavailable"))
        assert any(t["id"] == "T-0899" for t in result)

    def test_sso_query_finds_sso_ticket(self):
        from mcp_server import get_similar_resolved_tickets
        result = json.loads(get_similar_resolved_tickets("okta saml sso redirect configuration"))
        assert any(t["id"] == "T-0911" for t in result)

    def test_open_tickets_are_never_returned(self):
        from mcp_server import get_similar_resolved_tickets
        raw = get_similar_resolved_tickets("error access dashboard billing charge sso")
        if raw == "No similar resolved tickets found.":
            return
        data = json.loads(raw)
        open_ids = {"T-1001", "T-1002", "T-1003"}
        for t in data:
            assert t["id"] not in open_ids

    def test_no_results_string_for_unrelated_query(self):
        from mcp_server import get_similar_resolved_tickets
        assert get_similar_resolved_tickets("xyzzy_zzz_99999") == "No similar resolved tickets found."


class TestGetTicketHistory:
    def test_returns_history_for_known_customer(self):
        from mcp_server import get_ticket_history
        result = json.loads(get_ticket_history("C-501"))
        assert len(result) >= 1
        assert result[0]["customer_id"] == "C-501"

    def test_no_history_string_for_unknown_customer(self):
        from mcp_server import get_ticket_history
        assert get_ticket_history("C-99999") == "No previous tickets found for this customer."

    def test_history_ticket_has_expected_fields(self):
        from mcp_server import get_ticket_history
        result = json.loads(get_ticket_history("C-501"))
        for key in ["ticket_id", "customer_id", "subject"]:
            assert key in result[0]
