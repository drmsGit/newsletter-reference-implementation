"""Tests for the route→permission policy (ADR-150).

The most valuable test here is the last one: every write route in the UI must
have a policy entry. Without it, adding an endpoint and forgetting the policy
is caught at runtime by a refusal — safe, but discovered by a confused user.
With it, it is caught in CI.
"""
import re
from pathlib import Path

from app.auth.permissions import (
    AI_RUN, AUDIENCES_MANAGE, AUDIENCES_PIN, CAMPAIGNS_MANAGE, CONTENT_MANAGE,
    OVERRIDES_MANAGE, SENDS_EXECUTE, SENDS_PLAN, SETTINGS_MANAGE, USERS_MANAGE,
    VIEW,
)
from app.auth.policy import UNMAPPED, required_permission


class TestReads:

    def test_reads_need_only_view(self):
        assert required_permission("GET", "/settings") == VIEW
        assert required_permission("GET", "/ui/campaigns/{campaign_id}") == VIEW
        assert required_permission("HEAD", "/content/") == VIEW


class TestWrites:

    def test_editorial_and_audience_writes(self):
        assert required_permission("POST", "/content/") == CONTENT_MANAGE
        assert required_permission("POST", "/content/category-relations") == CONTENT_MANAGE
        assert required_permission("POST", "/ui/audience-groups") == AUDIENCES_MANAGE
        assert required_permission("POST", "/ui/campaigns") == CAMPAIGNS_MANAGE

    def test_administration_writes(self):
        assert required_permission("PUT", "/settings/ai/spend-cap") == SETTINGS_MANAGE
        assert required_permission("POST", "/ui/users") == USERS_MANAGE

    def test_anything_that_reaches_real_people_needs_sends_execute(self):
        """Note what left this list on 2026-09-18: creating a send instance.

        It was here when `sends.execute` meant both preparing and firing, and
        it made the test contradict its own name — creating a send instance
        reaches nobody. ADR-166 point 2 split the key, and the list now means
        what it says.
        """
        for route in (
            "/delivery/send-test",
            "/ui/deliveries/process-due",
            "/ui/send-instances/{send_instance_id}/send",
            # The JSON siblings. `/delivery/process-due` landed BELOW the broad
            # `/delivery/` prefix on 2026-09-19 and was silently downgraded to
            # `sends.plan` — the permission that only prepares a send — which is
            # the hazard this table's own review logged the day before. It is
            # here so the next one fails a test rather than a print statement.
            "/delivery/process-due",
            "/delivery/send-instances/{send_instance_id}/send",
        ):
            assert required_permission("POST", route) == SENDS_EXECUTE, route


class TestSpecificityOrdering:
    """The narrow cases must win over the broad prefixes they sit inside."""

    def test_suggest_subject_is_an_ai_action_not_a_campaign_edit(self):
        # It spends real money, so owning the campaign is not enough.
        route = "/ui/campaigns/{campaign_id}/variants/{variant_id}/suggest-subject"
        assert required_permission("POST", route) == AI_RUN

    def test_planning_a_send_is_a_send_action(self):
        route = "/ui/campaigns/{campaign_id}/snapshots/{snapshot_id}/send-instances"
        assert required_permission("POST", route) == SENDS_PLAN

    def test_planning_a_send_as_json_is_a_send_action(self):
        # The JSON twin of the form above (task-49, C8). It rides the broad
        # `/delivery/` entry; this pins that it neither needs a narrower entry
        # nor has slid into `sends.execute` — planning mails nobody.
        assert required_permission(
            "POST", "/delivery/snapshots/{snapshot_id}/send-instances"
        ) == SENDS_PLAN

    def test_firing_a_send_wins_over_the_prefix_that_prepares_one(self):
        """The ordering that matters most in the whole table.

        `/ui/send-instances/` maps to `sends.plan` and the one route under it
        that dispatches maps to `sends.execute`. Both match the dispatch route,
        so the narrow entry has to sit above the broad one. Reversed — which is
        a plausible tidy-up, since the broad entry reads like the general case
        — firing a real send would need only the permission to prepare one, and
        nothing else in the suite would notice.
        """
        assert required_permission(
            "POST", "/ui/send-instances/{send_instance_id}/send"
        ) == SENDS_EXECUTE
        assert required_permission("POST", "/ui/send-instances/") == SENDS_PLAN

    def test_pinning_a_member_is_not_restructuring_the_audience(self):
        """ADR-166 point 2's worked example, as a test.

        A website form may add one recipient to a group. Under the old
        vocabulary that grant also carried the right to rewrite the group's
        rules or delete it, because both were `audiences.manage`.
        """
        for route in (
            "/ui/audience-groups/{group_id}/members",
            "/ui/audience-groups/{group_id}/members/{recipient_id}/remove",
        ):
            assert required_permission("POST", route) == AUDIENCES_PIN, route
        assert required_permission("POST", "/ui/audience-groups") == AUDIENCES_MANAGE

    def test_overriding_a_pick_is_not_editing_the_campaign(self):
        """These sat under `campaigns.manage` by URL prefix alone.

        The override layer (ADR-040/041) exists to keep correcting a system
        pick distinct from rebuilding the composition it sits in; the policy
        table did not reflect that until the ADR-166 split.
        """
        for route in (
            "/ui/campaigns/{campaign_id}/variants/{variant_id}/overrides",
            "/ui/campaigns/{campaign_id}/overrides/{override_id}/reset",
        ):
            assert required_permission("POST", route) == OVERRIDES_MANAGE, route

    def test_suggest_audience_is_an_audience_action(self):
        # Filed under /ui/campaigns by URL only — it creates an audience group.
        route = "/ui/campaigns/{campaign_id}/suggest-audience"
        assert required_permission("POST", route) == AUDIENCES_MANAGE

    def test_ordinary_campaign_writes_still_fall_through_to_campaigns(self):
        route = "/ui/campaigns/{campaign_id}/variants/{variant_id}/modules"
        assert required_permission("POST", route) == CAMPAIGNS_MANAGE


class TestFailsClosed:

    def test_an_unclassified_write_is_refused(self):
        # The whole point: forgetting a policy entry must deny, not allow.
        assert required_permission("POST", "/ui/something-brand-new") == UNMAPPED
        assert required_permission("DELETE", "/ui/nope") == UNMAPPED

    def test_unmapped_is_not_a_real_permission(self):
        # No role can hold it, so the sentinel cannot accidentally grant.
        from app.auth.permissions import ALL_PERMISSIONS
        assert UNMAPPED not in ALL_PERMISSIONS

    def test_every_ui_write_route_has_a_policy_entry(self):
        """Catch an unguarded new endpoint in CI, not in production."""
        src = Path("app/frontend/router.py").read_text()
        routes = sorted(set(
            re.findall(r'@router\.(post|put|patch|delete)\("([^"]+)"', src)
        ))
        assert routes, "no write routes found — has the router moved?"

        unmapped = [
            f"{method.upper()} {path}"
            for method, path in routes
            if required_permission(method, path) == UNMAPPED
        ]
        assert not unmapped, (
            "write routes with no entry in app/auth/policy.py:\n  "
            + "\n  ".join(unmapped)
        )


class TestCsrf:
    """The CSRF guard (launch gate 4).

    Applied once over the UI router alongside enforce_policy, because a
    per-route decorator across 62 forms is a list someone eventually forgets to
    extend — and the omission would be silent.
    """

    def test_token_is_bound_to_the_session(self):
        from app.auth.service import csrf_token_for

        a = csrf_token_for("session-token-a")
        b = csrf_token_for("session-token-b")
        assert a and b and a != b, "the token must differ per session"
        assert csrf_token_for("session-token-a") == a, "and be stable for one"

    def test_token_is_not_the_stored_session_hash(self):
        """Domain separation.

        Both derive from the session token; if they were equal, the value in
        auth_sessions.token_hash would also be a usable CSRF token.
        """
        from app.auth.service import csrf_token_for, hash_secret

        token = "some-session-token"
        assert csrf_token_for(token) != hash_secret(token)

    def test_no_session_yields_no_token(self):
        from app.auth.service import csrf_token_for

        assert csrf_token_for(None) == ""
        assert csrf_token_for("") == ""

    def test_every_post_form_carries_the_field(self):
        """Fails closed by construction: a new form without the field is a 403,
        so this test exists to catch it at authoring time instead."""
        import pathlib
        import re

        missing = []
        for path in sorted(pathlib.Path("app/templates").glob("*.html")):
            src = path.read_text()
            for m in re.finditer(r"<form\b.*?>", src, re.S | re.I):
                if 'method="post"' not in m.group(0).lower():
                    continue
                if "csrf_token" not in src[m.end():m.end() + 400]:
                    line = src[: m.start()].count("\n") + 1
                    missing.append(f"{path.name}:{line}")
        assert not missing, (
            "these POST forms have no csrf_token field and would be refused at "
            f"runtime: {missing}"
        )
