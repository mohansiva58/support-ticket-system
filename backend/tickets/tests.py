from datetime import timedelta
from types import SimpleNamespace
from unittest import mock

import anthropic
import httpx
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Ticket


def make_ticket(**overrides):
    data = {"title": "T", "description": "D"}
    data.update(overrides)
    return Ticket.objects.create(**data)


class TicketApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_create_returns_201_with_defaults(self):
        res = self.client.post(
            "/api/tickets/", {"title": "Hi", "description": "Help"}, format="json"
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["status"], "open")
        self.assertEqual(res.json()["category"], "general")
        self.assertEqual(res.json()["priority"], "medium")
        self.assertIn("created_at", res.json())

    def test_create_with_overrides(self):
        res = self.client.post(
            "/api/tickets/",
            {
                "title": "Card charged twice",
                "description": "x",
                "category": "billing",
                "priority": "high",
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["category"], "billing")
        self.assertEqual(res.json()["priority"], "high")

    def test_create_validation_errors(self):
        for payload in [
            {},
            {"title": "", "description": "d"},
            {"title": "t", "description": "   "},
            {"title": "x" * 201, "description": "d"},
            {"title": "t", "description": "d", "category": "nope"},
            {"title": "t", "description": "d", "priority": "urgent"},
            {"title": "t", "description": "d", "status": "done"},
        ]:
            with self.subTest(payload=payload):
                res = self.client.post("/api/tickets/", payload, format="json")
                self.assertEqual(res.status_code, 400)

    def test_list_newest_first(self):
        first = make_ticket(title="old")
        second = make_ticket(title="new")
        Ticket.objects.filter(pk=first.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )
        res = self.client.get("/api/tickets/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual([t["id"] for t in res.json()], [second.pk, first.pk])

    def test_filters_and_search_combine(self):
        make_ticket(title="Refund", description="money", category="billing",
                    priority="high")
        make_ticket(title="Refund policy", description="q", category="billing",
                    priority="low")
        make_ticket(title="Crash", description="refund button crashes",
                    category="technical", priority="high", status="resolved")

        def ids(query):
            res = self.client.get(f"/api/tickets/?{query}")
            self.assertEqual(res.status_code, 200)
            return {t["title"] for t in res.json()}

        self.assertEqual(ids("category=billing"), {"Refund", "Refund policy"})
        self.assertEqual(ids("priority=high"), {"Refund", "Crash"})
        self.assertEqual(ids("status=resolved"), {"Crash"})
        self.assertEqual(ids("search=refund"), {"Refund", "Refund policy", "Crash"})
        self.assertEqual(ids("search=REFUND&priority=high"), {"Refund", "Crash"})
        self.assertEqual(
            ids("search=refund&category=billing&priority=high&status=open"),
            {"Refund"},
        )

    def test_invalid_filter_value_is_400(self):
        self.assertEqual(self.client.get("/api/tickets/?category=bogus").status_code, 400)

    def test_patch_updates_and_keeps_other_fields(self):
        ticket = make_ticket(title="Keep")
        res = self.client.patch(
            f"/api/tickets/{ticket.pk}/",
            {"status": "in_progress", "priority": "critical"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, "in_progress")
        self.assertEqual(ticket.priority, "critical")
        self.assertEqual(ticket.title, "Keep")

    def test_patch_invalid_and_missing(self):
        ticket = make_ticket()
        res = self.client.patch(
            f"/api/tickets/{ticket.pk}/", {"status": "bogus"}, format="json"
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(
            self.client.patch("/api/tickets/9999/", {"status": "open"},
                              format="json").status_code,
            404,
        )

    def test_put_not_allowed(self):
        ticket = make_ticket()
        res = self.client.put(f"/api/tickets/{ticket.pk}/", {}, format="json")
        self.assertEqual(res.status_code, 405)


class DatabaseConstraintTests(TestCase):
    def assert_rejected(self, **fields):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Ticket.objects.bulk_create([Ticket(title="t", description="d", **fields)])

    def test_invalid_choices_rejected_by_database(self):
        self.assert_rejected(category="bogus")
        self.assert_rejected(priority="bogus")
        self.assert_rejected(status="bogus")

    def test_empty_text_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Ticket.objects.bulk_create([Ticket(title="", description="d")])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Ticket.objects.bulk_create([Ticket(title="t", description="")])


class StatsTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_empty_database(self):
        body = self.client.get("/api/tickets/stats/").json()
        self.assertEqual(body["total_tickets"], 0)
        self.assertEqual(body["open_tickets"], 0)
        self.assertEqual(body["avg_tickets_per_day"], 0)
        self.assertEqual(
            body["priority_breakdown"],
            {"low": 0, "medium": 0, "high": 0, "critical": 0},
        )
        self.assertEqual(
            body["category_breakdown"],
            {"billing": 0, "technical": 0, "account": 0, "general": 0},
        )

    def test_counts_and_average(self):
        make_ticket(category="billing", priority="low")
        make_ticket(category="technical", priority="high", status="resolved")
        make_ticket(category="technical", priority="critical", status="closed")
        make_ticket(category="account", priority="high", status="in_progress")
        Ticket.objects.update(created_at=timezone.now() - timedelta(days=1, hours=12))
        # 4 tickets over 1.5 days
        body = self.client.get("/api/tickets/stats/").json()
        self.assertEqual(body["total_tickets"], 4)
        self.assertEqual(body["open_tickets"], 1)
        self.assertEqual(body["avg_tickets_per_day"], 2.7)
        self.assertEqual(
            body["priority_breakdown"],
            {"low": 1, "medium": 0, "high": 2, "critical": 1},
        )
        self.assertEqual(
            body["category_breakdown"],
            {"billing": 1, "technical": 2, "account": 1, "general": 0},
        )

    def test_same_day_tickets_use_minimum_one_day(self):
        make_ticket()
        make_ticket()
        self.assertEqual(
            self.client.get("/api/tickets/stats/").json()["avg_tickets_per_day"], 2.0
        )

    def test_stats_uses_a_single_aggregate_query(self):
        for _ in range(5):
            make_ticket()
        with self.assertNumQueries(1):
            self.assertEqual(self.client.get("/api/tickets/stats/").status_code, 200)


def fake_response(*blocks):
    return SimpleNamespace(content=list(blocks))


def tool_block(**payload):
    return SimpleNamespace(type="tool_use", input=payload)


@override_settings(ANTHROPIC_API_KEY="test-key")
class ClassifyTests(TestCase):
    URL = "/api/tickets/classify/"
    NO_SUGGESTION = {"suggested_category": None, "suggested_priority": None}

    def setUp(self):
        self.client = APIClient()

    def post(self, description="My card was charged twice"):
        return self.client.post(self.URL, {"description": description}, format="json")

    @mock.patch("tickets.llm.anthropic.Anthropic")
    def test_returns_suggestion(self, client_cls):
        create = client_cls.return_value.messages.create
        create.return_value = fake_response(
            tool_block(category="billing", priority="high")
        )
        res = self.post()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            res.json(),
            {"suggested_category": "billing", "suggested_priority": "high"},
        )
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["tool_choice"]["name"], "classify_ticket")
        self.assertIn("charged twice", kwargs["messages"][0]["content"])

    def test_blank_or_missing_description_is_400(self):
        self.assertEqual(self.post("   ").status_code, 400)
        self.assertEqual(self.client.post(self.URL, {}, format="json").status_code, 400)

    @override_settings(ANTHROPIC_API_KEY="")
    @mock.patch("tickets.llm.anthropic.Anthropic")
    def test_missing_api_key_degrades_gracefully(self, client_cls):
        res = self.post()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), self.NO_SUGGESTION)
        client_cls.assert_not_called()

    @mock.patch("tickets.llm.anthropic.Anthropic")
    def test_api_failure_degrades_gracefully(self, client_cls):
        client_cls.return_value.messages.create.side_effect = (
            anthropic.APIConnectionError(
                request=httpx.Request("POST", "https://api.anthropic.com")
            )
        )
        res = self.post()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), self.NO_SUGGESTION)

    @mock.patch("tickets.llm.anthropic.Anthropic")
    def test_garbage_output_degrades_gracefully(self, client_cls):
        create = client_cls.return_value.messages.create
        for response in [
            fake_response(tool_block(category="weather", priority="high")),
            fake_response(tool_block(category="billing", priority="asap")),
            fake_response(tool_block(category="billing")),
            fake_response(SimpleNamespace(type="text", text="I think billing")),
            fake_response(),
        ]:
            with self.subTest(response=response):
                create.return_value = response
                res = self.post()
                self.assertEqual(res.status_code, 200)
                self.assertEqual(res.json(), self.NO_SUGGESTION)
