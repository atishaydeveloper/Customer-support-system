import unittest
from unittest.mock import MagicMock, patch
import datetime
from customer_support.api.services.company_service import (
    get_all_companies,
    get_company,
    update_company,
    create_company,
)
from customer_support.api.services.prompt_service import (
    get_company_prompts,
    update_company_prompt,
    render_prompt_template,
)
from customer_support.api.services.metrics_service import (
    get_company_metrics,
    get_company_conversations,
)
from customer_support.api.services.knowledge_service import (
    get_company_documents,
    create_document_record,
    update_document_status,
    toggle_document_active,
)

class MockResult:
    def __init__(self, data):
        self._data = data

    def fetchone(self):
        return self._data[0] if self._data else None

    def fetchall(self):
        return self._data

class MockConn:
    def __init__(self, responses=None):
        self.responses = responses or []
        self.queries = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def execute(self, sql, params=()):
        self.queries.append((sql, params))
        if self.responses:
            return MockResult(self.responses.pop(0))
        return MockResult([])

class MockPool:
    def __init__(self, responses=None):
        self.conn = MockConn(responses)

    def connection(self):
        return self.conn

class TestAdminServices(unittest.TestCase):
    def test_get_all_companies(self):
        pool = MockPool([
            [{"id": "crackers", "name": "Crackers"}, {"id": "northwind", "name": "Northwind"}]
        ])
        comps = get_all_companies(pool)
        self.assertEqual(len(comps), 2)
        self.assertEqual(comps[0]["name"], "Crackers")

    def test_get_company(self):
        pool = MockPool([
            [{"id": "crackers", "name": "Crackers", "support_email": "support@crackers.shop"}]
        ])
        comp = get_company(pool, "crackers")
        self.assertIsNotNone(comp)
        self.assertEqual(comp["support_email"], "support@crackers.shop")

    def test_update_company(self):
        pool = MockPool([
            [{"id": "crackers", "name": "Crackers New", "tagline": "Updated"}]
        ])
        comp = update_company(pool, "crackers", {"name": "Crackers New", "tagline": "Updated"})
        self.assertEqual(comp["name"], "Crackers New")
        self.assertIn("UPDATE public.companies", pool.conn.queries[0][0])

    def test_render_prompt_template(self):
        tpl = "Welcome to {{company_name}} on {{company_domain}}. Email: {{support_email}}."
        comp = {
            "name": "Northwind Outdoors",
            "domain": "northwind.co",
            "support_email": "help@northwind.co",
        }
        rendered = render_prompt_template(tpl, comp)
        self.assertEqual(
            rendered,
            "Welcome to Northwind Outdoors on northwind.co. Email: help@northwind.co."
        )

    def test_prompt_services(self):
        pool = MockPool([
            [{"id": "intent", "name": "Intent Classifier", "template": "Test template"}],
            [{"id": "intent", "name": "Intent Classifier", "template": "Updated template"}]
        ])
        prompts = get_company_prompts(pool, "crackers")
        self.assertEqual(len(prompts), 1)
        upd = update_company_prompt(pool, "crackers", "intent", "Updated template")
        self.assertEqual(upd["template"], "Updated template")

    def test_knowledge_services(self):
        pool = MockPool([
            [{"id": "doc-1", "title": "Doc 1", "active": True}],
            [{"id": "doc-2", "title": "Doc 2", "status": "processing"}],
            [{"id": "doc-1", "active": False, "status": "indexed"}]
        ])
        docs = get_company_documents(pool, "crackers")
        self.assertEqual(len(docs), 1)

        created = create_document_record(pool, {
            "id": "doc-2",
            "company_id": "crackers",
            "title": "Doc 2",
            "file_name": "doc2.pdf",
        })
        self.assertEqual(created["status"], "processing")

        toggled = toggle_document_active(pool, "crackers", "doc-1", False)
        self.assertFalse(toggled["active"])

    def test_metrics_service_structure(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        # Responses for: stats, active_docs, company index, daily batch breakdown, needs_team
        responses = [
            [{"total_all": 10, "total_7d": 5, "resolved": 8, "escalated": 2}],
            [{"doc_count": 3}],
            [{"index": "crackers-customer-support-v2"}],
            [{"day_dt": now, "conv_count": 1, "esc_count": 0}],
            [
                {
                    "id": "c1",
                    "status": "escalated",
                    "subject": "Overcharge issue",
                    "created_at": now,
                    "updated_at": now,
                }
            ],
        ]

        pool = MockPool(responses)
        metrics = get_company_metrics(pool, "crackers")
        self.assertIn("stats", metrics)
        self.assertEqual(len(metrics["stats"]), 4)
        self.assertEqual(len(metrics["weeklyVolume"]), 7)
        self.assertEqual(len(metrics["needsTeam"]), 1)
        self.assertEqual(metrics["needsTeam"][0]["subject"], "Overcharge issue")

if __name__ == "__main__":
    unittest.main()
