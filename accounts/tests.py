from contextlib import nullcontext
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.http import Http404
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import resolve, reverse

from legacydb.models import UsersProgramsSessionsState

from .create_views import ProvisionError, _validate_brands
from .academy_dashboard import course_cards, snapshot_counts
from .academy_advanced import advanced_url
from .academy_accreditation import accreditation_url, load_accreditation
from .academy_url_ids import decode_id, encode_id
from .academy_menu import menu_context
from .academy_orientation import sequence, video_url
from .academy_quiz import (
    QuizExpired, QuizVideoError, grade_quiz, playback_token, question_seconds,
    scope, start_quiz, video_answer_extension, written_answer_matches,
)
from .academy_verification import may_verify, verification_token
from .done_ui import DYNAMIC_FRAGMENTS, UI, dashboard_data, home, orientation, verify_session


class AcademyRenderingTests(SimpleTestCase):
    def test_department_commendation_creates_a_scoped_feed_post(self):
        import json

        from .academy_commendations import send
        from .academy_feed import post_kind, visible

        request = RequestFactory().post("/commendations/", {
            "department": encode_id("department", 4, "commendations"), "message": "Great work on the handover.",
        })
        request.user = SimpleNamespace(pk=7, account_id=3)
        departments = SimpleNamespace(filter=lambda **kwargs: SimpleNamespace(count=lambda: 1))
        recipients = SimpleNamespace(filter=lambda **kwargs: SimpleNamespace(values_list=lambda *args, **kw: [9]))
        with (
            patch("accounts.academy_commendations.audience", return_value=(departments, recipients)),
            patch("accounts.academy_commendations.Messages.objects.create", return_value=SimpleNamespace(pk=8)),
            patch("accounts.academy_commendations.UsersMessageMapped.objects.bulk_create"),
            patch("accounts.academy_commendations.ConCom.objects.bulk_create"),
            patch("accounts.academy_commendations.Posts.objects.create") as create_post,
        ):
            self.assertEqual(send.__wrapped__(request, 10), 1)
        post = SimpleNamespace(**create_post.call_args.kwargs)
        metadata = json.loads(post.meta)
        self.assertEqual(metadata["text"], "Great work on the handover.")
        self.assertEqual(post_kind(post, metadata), "commendation")
        scope = {"users": 9, "department": 4, "location": 10}
        self.assertTrue(visible(post, scope))
        self.assertFalse(visible(post, {**scope, "users": 12}))
        self.assertFalse(visible(post, {**scope, "location": 22}))

    def test_hadachat_detail_shows_followup_actions_only_to_giver(self):
        user = SimpleNamespace(pk=7)
        chat = SimpleNamespace(pk=1, token="signed", other="Sam", topic="Feedback",
                               status="awaiting_followup", is_giver=True, message="Review the handover.")
        context = {"request": SimpleNamespace(user=user), "hadachat": {"chat": chat}}
        giver = render_to_string("accounts/academy/hadachat.html", context)
        self.assertIn("data-chat-detail", giver)
        self.assertIn("filter=received", giver)
        self.assertIn("<h1>Activity</h1>", giver)
        self.assertIn("Review the handover.", giver)
        self.assertIn('value="not_yet_effective"', giver)
        chat.is_giver = False
        recipient = render_to_string("accounts/academy/hadachat.html", context)
        self.assertNotIn('value="not_yet_effective"', recipient)
        self.assertNotIn('value="note"', recipient)

    def test_checklist_reports_render_pending_badge_and_searchable_runs(self):
        run = SimpleNamespace(
            token=encode_id("run", 7, "checklists"), display_status="overdue", assigned_name="Alex",
            template=SimpleNamespace(name="Opening checks", type="opening", department="Kitchen"),
        )
        html = render_to_string("accounts/academy/checklists.html", {"checklists": {
            "tab": "reports", "period": "weekly", "periods": ("daily", "weekly", "monthly"),
            "pending_count": 2, "runs": [run], "can_manage": True,
            "summary": {"rate": 0, "runs": 1, "flagged": 0, "missed": 1, "minutes": 0},
        }})
        self.assertIn('aria-label="2 pending"', html)
        self.assertIn('data-search="Opening checks Alex"', html)
        self.assertIn("period=weekly&amp;run=", html)

    def test_checklist_runner_renders_required_and_critical_items(self):
        run = SimpleNamespace(
            token=encode_id("run", 7, "checklists"), status="progress", display_status="progress",
            template=SimpleNamespace(name="Opening checks", type="opening", department="Kitchen"),
        )
        item = SimpleNamespace(pk=3, label="Cold store temperature", type="text", required=True, critical=True)
        html = render_to_string("accounts/academy/checklists.html", {
            "checklists": {"tab": "today", "run": run, "items": [item], "editable": True},
        })
        self.assertIn("Opening checks", html)
        self.assertIn("Cold store temperature", html)
        self.assertIn("Submit Checklist", html)

    def test_checklist_validates_required_answers_and_flags_out_of_range_values(self):
        from .academy_checklists import response_values

        item = SimpleNamespace(pk=3, label="Temperature", type="text", required=True, critical=True,
                               config_json='{"mode":"range","min":0,"max":5}')
        factory = RequestFactory()
        with self.assertRaisesMessage(ValueError, "Complete Temperature"):
            list(response_values(factory.post("/checklists/"), [item]))
        for value, expected in (("4", False), ("8", True)):
            request = factory.post("/checklists/", {"item_3": value})
            self.assertEqual(next(response_values(request, [item]))[2], expected)

    def test_certification_unlocks_only_after_training_and_self_evaluation(self):
        from .academy_certification import journey

        user = SimpleNamespace(pk=42, ckey="issued-key")
        keys = ("mvv", "handbook", "job", "orientation")
        courses = [{"key": key, "title": key, "description": "", "count_status": "done", "percentage": 100}
                   for key in keys]
        with (
            patch("accounts.academy_certification.latest_program", return_value=SimpleNamespace(pk=11)),
            patch("accounts.academy_certification.UserEvaluation.objects.filter") as evaluations,
        ):
            values = evaluations.return_value.order_by.return_value.values
            values.return_value = []
            result = journey(user, {"courses": courses})
            self.assertFalse(result["earned"])
            self.assertIn("/evaluate_program/", result["steps"][-1]["url"])

            values.return_value = [{"evaldatem": 0, "certdate": 1767225600}]
            result = journey(user, {"courses": courses})
            self.assertTrue(result["earned"])
            self.assertFalse(result["manager_evaluated"])
            self.assertIn("/self_evaluation_pdf/", result["steps"][-1]["url"])
            self.assertTrue(result["certificate_url"].endswith("/issued-key"))
            self.assertFalse(journey(user, {"courses": courses[1:]})["earned"])
        html = render_to_string("accounts/academy/certification.html", {"certification": result})
        self.assertIn("Your certification journey", html)
        self.assertIn("Open certificate", html)

    def test_feed_ajax_request_renders_only_feed_fragment(self):
        user = SimpleNamespace(pk=42, user_type=6, account_id=None, dep_id=3, is_active=True,
                               is_authenticated=True, first_name="Tess", last_name="Lee", username="tess")
        location = {"id": 11, "key": "10:11", "name": "North"}
        brand = {"id": 10, "locations": [location]}
        path = reverse("done_ui_feed")
        request = RequestFactory().get(path, {"compose": "session"}, HTTP_X_ACADEMY_FEED="1")
        request.user, request.session = user, {}
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_location", return_value={"brand": brand, "location": location}),
            patch("accounts.done_ui.load_dashboard", return_value={"courses": []}),
            patch("accounts.done_ui.FeedSettings.objects.filter") as settings,
            patch("accounts.done_ui.load_learning", return_value={}),
            patch("accounts.done_ui.academy_feed.feed_page", return_value=([], "")),
            patch("accounts.done_ui.academy_feed.audience_options",
                  return_value=({"location": {11: "North"}}, [{"location": 11, "users": set()}])),
            patch("accounts.done_ui.academy_feed.shareable_products",
                  return_value={"17": {"title": "Coffee", "url": "/menu/"}}),
        ):
            settings.return_value.order_by.return_value.first.return_value = None
            response = resolve(path).func(request)
        self.assertContains(response, "data-feed-posts")
        self.assertContains(response, 'data-feed-reference-group="product"')
        self.assertContains(response, encode_id("product", 17, "feed"))
        self.assertContains(response, encode_id("location", 11, "feed"))
        self.assertNotContains(response, 'id="app-main"')

    def test_feed_create_restricts_products_to_the_available_catalog(self):
        from .academy_feed import create_post

        path = reverse("done_ui_feed")
        request = RequestFactory().post(path, {
            "kind": "session", "reference_type": "product", "product": encode_id("product", 17, "feed"),
            "text": "Try this product", "like": "on",
        })
        request.user = SimpleNamespace(pk=42, account_id=5)
        with (
            patch("accounts.academy_feed.post_audience", return_value={"location": [11]}),
            patch("accounts.academy_feed.models.Posts.objects.create") as save,
        ):
            self.assertEqual(create_post(request, {}, {}, {}, {}).status_code, 400)
            save.assert_not_called()
            response = create_post(request, {}, {}, {"17": {"title": "Coffee"}}, {})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(save.call_args.kwargs["type"], "product")
            self.assertEqual(save.call_args.kwargs["content_id"], 17)

    def test_feed_audience_filters_users_by_brand_and_department(self):
        from .academy_feed import post_audience

        options = {"brand": {10: "North", 20: "South"}, "department": {4: "Training"},
                   "users": {7: "Ana", 8: "Lou", 9: "Sam"}}
        paths = [
            {"brand": 10, "location": 11, "users": {7, 8}},
            {"brand": 10, "location": 11, "department": 4, "users": {7}},
            {"brand": 20, "location": 21, "users": {9}},
        ]
        request = RequestFactory()
        user = SimpleNamespace(user_type=6)
        scope = {"brand": 10, "location": 11}
        with (
            patch("accounts.academy_feed.audience_options", return_value=(options, paths)),
            patch("accounts.academy_feed.models.FeedSettings.objects.filter") as settings,
        ):
            settings.return_value.exclude.return_value.exists.return_value = False
            direct = request.post("/feed/", {"users": ["7", "9"]})
            direct.user = user
            self.assertEqual(post_audience(direct, scope, {}, "dm")["location"], [11, 21])
            invalid = request.post("/feed/", {"brand": "10", "department": "4", "users": "8"})
            invalid.user = user
            self.assertIsNone(post_audience(invalid, scope, {}, "dm"))

    def test_feed_audience_applies_to_direct_post_actions(self):
        from .academy_feed import interact, visible

        post = SimpleNamespace(pk=7, user_id=99, meta='{"comment":1}',
                               assign_detail='{"brand":[10],"location":[11],"users":["42"]}')
        scope = {"users": 42, "brand": 10, "location": 11}
        self.assertTrue(visible(post, scope))
        self.assertFalse(visible(post, {**scope, "location": 12}))
        self.assertFalse(visible(post, {**scope, "users": 43}))
        path = reverse("done_ui_feed")
        request = RequestFactory().post(path, {"action": "comment", "post": encode_id("post", 7, "feed"),
                                               "text": "Thanks", "user_id": "99"})
        with (
            patch("accounts.academy_feed.transaction.atomic"),
            patch("accounts.academy_feed.models.Posts.objects.select_for_update") as posts,
            patch("accounts.academy_feed.models.PostComments.objects.create") as comments,
        ):
            posts.return_value.filter.return_value.first.return_value = post
            with self.assertRaises(Http404):
                interact.__wrapped__(request, 5, {**scope, "users": 43})
            comments.assert_not_called()
            response = interact.__wrapped__(request, 5, scope)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(comments.call_args.kwargs["user_id"], 42)
            posts.return_value.filter.assert_called_with(pk="7", account_id=5, deleted=0)

    def test_job_description_renders_ci_role_and_records_acceptance_for_current_user(self):
        user = SimpleNamespace(pk=42, user_type=6, account_id=None, is_active=True, is_authenticated=True,
                               first_name="Tess", last_name="Lee", username="tess", rdone=0)
        program = SimpleNamespace(
            program_name="Concierge", description="<p>Welcome arriving guests.</p>",
            msg_desc='{"reports_to":"Front Office Manager","activities_of_this_job":{"daily_activities":["Review arrivals"]}}',
            video_link="", image="", pdf_file="concierge.pdf",
        )
        location = {"id": 11, "key": "10:11", "name": "North"}
        brand = {"id": 10, "locations": [location]}
        path = reverse("done_ui_job_description")
        route = resolve(path)
        factory = RequestFactory()
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_location", return_value={"brand": brand, "location": location}),
            patch("accounts.done_ui.load_dashboard", return_value={"courses": []}),
            patch("accounts.done_ui.academy_job_description.latest_program", return_value=program) as latest,
            patch("accounts.done_ui.academy_job_description.accept") as accept,
        ):
            request = factory.get(path)
            request.user, request.session = user, {}
            response = route.func(request)
            self.assertContains(response, "Front Office Manager")
            self.assertContains(response, "Welcome arriving guests.")
            self.assertContains(response, "Review arrivals")
            self.assertContains(response, f'data-pdf-source="{path}?pdf=open"')
            self.assertContains(response, "data-pdf-next")
            self.assertNotContains(response, 'class="jd-document"')
            latest.assert_called_once_with(user.pk)
            request = factory.post(path, {"action": "accept", "user_id": "999"})
            request.user, request.session = user, {}
            self.assertEqual(route.func(request).url, reverse("done_ui") + "#home")
            accept.assert_called_once_with(user.pk)
            latest.return_value = None
            self.assertEqual(route.func(request).status_code, 403)

    def test_handbook_acceptance_requires_assigned_file_and_all_confirmations(self):
        from .academy_handbook import ACCEPTANCE, handbook_url

        user = SimpleNamespace(pk=42, user_type=6, account_id=None, is_active=True, is_authenticated=True)
        document = SimpleNamespace(pk=6, type="handbook", media_type="pdf", file_name="guide.pdf")
        handbook = SimpleNamespace(pk=2, type="pdf")
        location = {"id": 11, "key": "10:11", "name": "North"}
        brand = {"id": 10, "locations": [location]}
        route = resolve(reverse("done_ui_handbook"))
        factory = RequestFactory()
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.CompanyHandbook.objects.filter") as handbooks,
            patch("accounts.done_ui.academy_handbook.assigned_files", return_value=[document]),
            patch("accounts.done_ui.CompanyHandbookImages.objects.filter"),
            patch("accounts.done_ui.academy_handbook.record_acceptance", return_value=True) as record,
        ):
            handbooks.return_value.order_by.return_value.first.return_value = handbook
            request = factory.post(handbook_url(file=6), {"action": "accept"})
            request.user, request.session = user, {}
            self.assertEqual(route.func(request).status_code, 403)
            record.assert_not_called()
            answers = dict.fromkeys(ACCEPTANCE, 1)
            request = factory.post(handbook_url(file=6), {"action": "accept", **answers})
            request.user, request.session = user, {}
            self.assertEqual(route.func(request).url, handbook_url(file=6, reviewed="accepted"))
            record.assert_called_once_with(42, document, answers)
            request = factory.get(handbook_url(file=99, media="open"))
            request.user, request.session = user, {}
            with self.assertRaises(Http404):
                route.func(request)

    def test_mvv_read_and_accept_is_separate_from_location_quiz(self):
        user = SimpleNamespace(pk=42, user_type=6, account_id=None, is_active=True, is_authenticated=True,
                               first_name="Tess", last_name="Lee", username="tess", mdone=0)
        location = {"id": 11, "key": "10:11", "name": "North"}
        brand = {"id": 10, "locations": [location]}
        path = reverse("done_ui_mvv")
        route = resolve(path)
        factory = RequestFactory()
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_location", return_value={"brand": brand, "location": location}),
            patch("accounts.done_ui.load_dashboard", return_value={"courses": []}),
            patch("accounts.done_ui.academy_mvv.load_content", return_value=(
                SimpleNamespace(pk=18), [{"label": "Mission", "text": "Serve every guest."}],
            )) as content,
            patch("accounts.done_ui.academy_mvv.accept") as accept,
            patch("accounts.done_ui.MissionVisionQuestions.objects.filter") as questions,
            patch("accounts.done_ui.UsersMissionQuizState.objects.filter") as states,
        ):
            states.return_value.order_by.return_value.first.return_value = None
            request = factory.get(path)
            request.user, request.session = user, {}
            overview = route.func(request)
            self.assertContains(overview, "Serve every guest.")
            self.assertContains(overview, "Read &amp; accept")
            self.assertContains(overview, path + "?quiz=1")
            content.assert_called_with(10, 11)
            questions.assert_called_once_with(location_id=11)

            request = factory.post(path, {"action": "accept"})
            request.user, request.session = user, {}
            self.assertEqual(route.func(request).url, path)
            accept.assert_called_once_with(42, 11, content.return_value[0])

    def test_manuals_folder_tree_nests_visible_children_and_excludes_private_branches(self):
        from .academy_manuals import folders_for

        root = SimpleNamespace(pk=1, parent_id=None, name="Master Franchise Manual", users=None)
        child = SimpleNamespace(pk=2, parent_id=1, name="Accounting", users='["42"]')
        hidden = SimpleNamespace(pk=3, parent_id=1, name="Restricted", users='["99"]')
        hidden_child = SimpleNamespace(pk=4, parent_id=3, name="Private descendant", users=None)
        with patch("accounts.academy_manuals.models.Folders.objects.filter") as folders:
            folders.return_value.order_by.return_value = [root, child, hidden, hidden_child]
            visible = folders_for(42, 11)
        self.assertEqual(list(visible), ["1", "2"])
        self.assertEqual(root.children, [child])
        html = render_to_string("accounts/academy/franchise_folder_tree.html", {"nodes": [root], "current": child})
        self.assertIn("<details open>", html)
        self.assertIn('aria-current="page"', html)
        self.assertNotIn("Private descendant", html)

    def test_franchise_manuals_require_password_before_loading_or_opening_files(self):
        from .academy_manuals import manuals_url

        path = reverse("done_ui_manuals")
        factory = RequestFactory()
        user = SimpleNamespace(pk=42, user_type=6, account_id=None, is_active=True, is_authenticated=True,
                               first_name="Tess", last_name="Lee", username="tess", password="stored-hash")
        location = {"id": 11, "key": "10:11", "name": "North"}
        brand = {"id": 10, "locations": [location]}
        route = resolve(path)
        session = SessionStore()
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_location", return_value={"brand": brand, "location": location}),
            patch("accounts.done_ui.load_dashboard", return_value={"courses": []}),
            patch("accounts.done_ui.academy_manuals.handbook_for", return_value=SimpleNamespace(pk=6)),
            patch("accounts.done_ui.academy_manuals.folders_for") as folders,
            patch("accounts.done_ui.cache") as cache,
            patch("accounts.done_ui.verify_legacy_password", side_effect=[False, True]) as verify,
        ):
            cache.incr.return_value = 1
            request = factory.get(manuals_url(file=7))
            request.user, request.session = user, session
            self.assertEqual(route.func(request).status_code, 403)
            for password in ("incorrect", "my password"):
                request = factory.post(path, {"action": "unlock", "password": password})
                request.user, request.session = user, session
                response = route.func(request)
                if password == "incorrect":
                    self.assertContains(response, "Incorrect password")
                    self.assertNotIn("academy_manuals_access", session)
            folders.assert_not_called()
            self.assertEqual(response.url, path)
            self.assertEqual(session["academy_manuals_access"], [42, "10:11", 6])
            verify.assert_called_with("my password", "stored-hash")

    def test_accreditation_requires_enrollment_link_and_individual_assignment(self):
        user = SimpleNamespace(pk=42)
        accreditation = SimpleNamespace(pk=12, program_name="Service accreditation")
        with (
            patch("accounts.academy_accreditation.models.UsersProgramsState.objects.filter") as enrollments,
            patch("accounts.academy_accreditation.models.DepartmentPrograms.objects.filter"),
            patch("accounts.academy_accreditation.models.AccreditationProgram.objects.filter") as links,
            patch("accounts.academy_accreditation.models.AccreditationUserDetail.objects.filter") as assignments,
            patch("accounts.academy_accreditation.models.Accreditation.objects.filter") as programs,
            patch("accounts.academy_accreditation.session_rows", return_value=[]) as rows,
        ):
            enrollments.return_value.order_by.return_value.first.return_value = SimpleNamespace(program_id=7)
            programs.return_value.filter.return_value.order_by.return_value = [accreditation]
            data = load_accreditation(user, 10, 11)
            links.assert_called_once_with(prog_id=7)
            assignments.assert_called_once_with(user_id=42)
            self.assertEqual(programs.call_args.kwargs["deleted"], 0)
            self.assertEqual(programs.return_value.filter.call_args.kwargs["pk__in"],
                             assignments.return_value.values.return_value)
            self.assertEqual(rows.call_args.args[2:4], ("accreditation", 12))
        entry = data["accreditation"][0]
        self.assertEqual(entry["url"], accreditation_url(program=12))
        html = render_to_string("accounts/academy/orientation.html", {
            "orientation_page": True, "track_key": "accreditation", "program_catalog": True, "learning": data,
        })
        self.assertIn("Service accreditation", html)
        self.assertIn(entry["url"], html)

    def test_advanced_program_route_opens_assigned_sessions_and_rejects_other_programs(self):
        user = SimpleNamespace(pk=42, user_type=6, account_id=None, is_active=True, is_authenticated=True,
                               first_name="Tess", last_name="Lee", username="tess")
        path = reverse("done_ui_advanced")
        program_url = advanced_url(program=5)
        session_url = advanced_url(program=5, session=8)
        session = {"key": "8", "title": "Opening duties", "program_id": 5, "locked": False,
                   "complete": True, "url": session_url,
                   "content": SimpleNamespace(times="5", verification_type=1)}
        program = {"id": 5, "name": "Concierge", "title": "Concierge", "url": program_url,
                   "rows": [session], "progress": 100, "complete": 1}
        learning = {"advanced": [program], "average_progress": 100, "completed_programs": 1}
        brand = {"id": 10, "locations": [{"id": 11, "key": "10:11", "name": "North"}]}
        factory = RequestFactory()
        route = resolve(path)
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_location", return_value={"brand": brand, "location": brand["locations"][0]}),
            patch("accounts.done_ui.load_dashboard", return_value={"courses": []}),
            patch("accounts.done_ui.academy_advanced.load_advanced", return_value=learning),
        ):
            request = factory.get(path)
            request.user, request.session = user, {}
            overview = route.func(request, **route.kwargs)
            self.assertContains(overview, f'href="{program_url}"')
            request = factory.get(program_url)
            request.user, request.session = user, {}
            self.assertContains(route.func(request, **route.kwargs), "Opening duties")
            request = factory.get(path, {"program": "5", "session": "8"})
            request.user, request.session = user, {}
            self.assertEqual(route.func(request, **route.kwargs).url, session_url)
            request = factory.get(path, {"program": "99", "session": "8"})
            request.user, request.session = user, {}
            with self.assertRaises(Http404):
                route.func(request, **route.kwargs)

    def test_advanced_url_tokens_are_signed_and_scoped_by_id_kind(self):
        token = encode_id("session", 8)
        self.assertEqual(decode_id("session", token), "8")
        with self.assertRaises(Http404):
            decode_id("program", token)
        with self.assertRaises(Http404):
            decode_id("session", token + "x")

    def test_product_detail_renders_inline_players(self):
        context = {
            "menu": SimpleNamespace(pk=5),
            "item": SimpleNamespace(item_name="Apple tart"),
            "item_video": "https://media.example.com/tart.mp4",
        }
        page = render_to_string("accounts/academy/menu.html", context)
        self.assertIn('<video controls playsinline', page)
        self.assertIn('src="https://media.example.com/tart.mp4"', page)

        context["item_youtube"] = "abcdefghijk"
        page = render_to_string("accounts/academy/menu.html", context)
        self.assertIn('src="https://www.youtube-nocookie.com/embed/abcdefghijk"', page)
        self.assertNotIn("<video", page)

    def test_menu_search_is_scoped_to_active_catalog_and_item_assignments(self):
        menu = SimpleNamespace(pk=5, menu_name="Lunch")
        section = SimpleNamespace(pk=7, section_name="Mains", section_description="")
        another_section = SimpleNamespace(pk=8, section_name="Desserts", section_description="")
        product = SimpleNamespace(pk=11, item_name="Apple tart", photo="")
        menu_path = reverse("done_ui_menu")
        request = RequestFactory().get(menu_path, {"q": "tart"})
        request.user = SimpleNamespace(pk=42)
        with (
            patch("accounts.academy_menu.models.RestMenu.objects.filter") as menus,
            patch("accounts.academy_menu.models.MenuSections.objects.filter") as sections,
            patch("accounts.academy_menu.models.MenuItemAssign.objects.filter") as assignments,
            patch("accounts.academy_menu.models.RestMenuItems.objects.filter") as products,
            patch("accounts.academy_menu.models.SectionQuestions.objects.filter") as questions,
        ):
            menus.return_value.order_by.return_value = [menu]
            sections.return_value.order_by.return_value = [section, another_section]
            assignments.return_value.order_by.return_value.values_list.return_value = [(8, 11)]
            products.return_value.in_bulk.return_value = {11: product}
            questions.return_value.count.return_value = 0
            page = menu_context(request, {"id": 10}, {"id": 12})
            self.assertEqual([row["item"] for row in page["items"]], [product])
            params = parse_qs(urlsplit(page["items"][0]["url"]).query)
            self.assertNotEqual(params["item"], ["11"])
            self.assertEqual(decode_id("section", params["section"][0], "menu"), "8")
            self.assertEqual(decode_id("item", params["item"][0], "menu"), "11")
            self.assertTrue(page["items"][0]["url"].startswith(menu_path + "?"))
            self.assertNotIn("track=menu", page["items"][0]["url"])
            html = render_to_string("accounts/academy/orientation.html", {**page, "orientation_page": True})
            self.assertIn("Apple tart", html)
            self.assertIn("Desserts", html)
            menus.assert_called_once_with(brand_id=10, location_id=12, archived=0)
            products.assert_called_once_with(archived=0)
            request = RequestFactory().get(menu_path, {"menu": 99})
            with self.assertRaises(Http404):
                menu_context(request, {"id": 10}, {"id": 12})

    def test_old_menu_url_preserves_selection_and_search(self):
        request = RequestFactory().get(reverse("done_ui_orientation"), {
            "track": "menu", "menu": "280", "section": "932", "q": "apple tart",
        })
        request.user = SimpleNamespace(is_authenticated=True, is_active=True, user_type=6)
        response = orientation(request)
        self.assertEqual(response.url, reverse("done_ui_menu") + "?menu=280&section=932&q=apple+tart")

    def test_onboarding_overview_shows_assigned_cards_and_pending_item(self):
        learner = SimpleNamespace(pk=42, user_type=6, is_active=True, is_authenticated=True,
                                  account_id=5, dep_id=4, first_name="Tess", last_name="Lee", username="tess")
        location = {"id": 11, "key": "10:11", "name": "North"}
        brand = {"id": 10, "locations": [location]}
        row = {"key": "5", "title": "Meet your manager", "program_id": 101, "brand_id": 10,
               "complete": True, "flagged": False, "pending_verification": True, "reviewed": 1,
               "content": SimpleNamespace(quiz=0, verification_type=1, video_link="lesson.mp4")}
        checklist = {**sequence([row], "onboarding"), "id": 101, "title": "First week",
                     "verified_count": 0}
        learning = {"onboarding": [checklist], "orientation": {"id": 8}, "program": {"id": 9}}
        pool = {1: {"id": 1, "text": "Choose one", "multiple": False, "choices": [{"id": "10", "text": "Yes"}],
                    "correct": {"10"}, "seconds": 30}}
        factory = RequestFactory()
        request = factory.get(reverse("done_ui_orientation"), {"track": "onboarding"})
        request.user, request.session = learner, {}
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_location", return_value={"brand": brand, "location": location}),
            patch("accounts.done_ui.load_dashboard", return_value={"courses": []}),
            patch("accounts.done_ui.load_onboarding", return_value=learning),
            patch("accounts.done_ui.player_content", return_value={"live_verification": False, "has_quiz": True}),
            patch("accounts.done_ui.Accounts.objects.filter"),
            patch("accounts.done_ui.Users.objects.filter") as find_learner,
            patch("accounts.done_ui.OnboardingQuestions.objects.filter") as find_questions,
            patch("accounts.academy_quiz.quiz_definition", return_value=(pool, 7, 70)),
            patch("accounts.academy_quiz.transaction.atomic", return_value=nullcontext()),
            patch("accounts.academy_quiz.models.Users.objects.select_for_update"),
            patch("accounts.academy_quiz.models.UsersOnboardingSessionsState.objects.filter") as states,
            patch("accounts.academy_quiz.models.SessionQuizHistory.objects.create") as history,
            patch("accounts.academy_quiz.models.UsersProgressCron.objects.create"),
            patch("accounts.academy_quiz.refresh_session_progress") as refresh,
        ):
            page = orientation(request).content.decode()
            self.assertTrue(row["qr_image"].endswith("/qr.svg"))
            request = factory.get(row["url"] + "&show_qr=1")
            request.user, request.session = learner, {}
            detail = orientation(request)
            self.assertContains(detail, '<details id="verification-qr" open>')
            self.assertContains(detail, '/qr.svg"')
            self.assertNotContains(detail, "Take quiz")
            token = resolve(row["qr_image"]).kwargs["token"]
            reviewer = SimpleNamespace(pk=43, user_type=13, is_active=True, is_authenticated=True, account_id=5)
            request = factory.get(reverse("done_ui_verify", args=[token]))
            request.user = reviewer
            find_learner.return_value.first.return_value = learner
            find_questions.return_value.exists.return_value = True
            scan = verify_session(request, token)
            self.assertContains(scan, "Verification quiz")
            self.assertContains(scan, f'href="{reverse("done_ui_orientation")}?track=onboarding">Back to onboarding sessions')
            self.assertContains(scan, 'action="' + request.path + '"')
            self.assertContains(scan, "Choose one")
            _, attempt, _ = start_quiz((pool, 7, 70), ["onboarding-verification", reviewer.pk, token])
            request = factory.post(request.path, {"token": attempt, "question-1": "10"},
                                   HTTP_ACCEPT="application/json")
            request.user = reviewer
            state = states.return_value.order_by.return_value.first.return_value
            state.success, state.flagit, state.reviewd, state.attempts = 1, 0, 1, 1
            submit = verify_session(request, token)
            self.assertContains(submit, "You passed.")
            self.assertIn("Back to onboarding sessions", submit.content.decode())
            states.assert_called_once_with(user_id=42, session_id="5", program_id=101)
            self.assertEqual((state.reviewd, state.verify_by), (2, reviewer.pk))
            self.assertEqual(history.call_args.kwargs["user_id"], learner.pk)
            self.assertEqual(refresh.call_args.args[0], learner.pk)
        self.assertIn("Training / Orientation", page)
        self.assertIn("card program-card", page)
        self.assertIn("First week", page)
        self.assertIn("Pending verification", page)
        self.assertIn("Show QR", page)
        self.assertIn("show_qr=1#verification-qr", page)
        self.assertIn(row["url"].replace("&", "&amp;"), page)
        self.assertIn('value="0" max="1"', page)
        self.assertNotIn("academy-orient-list", page)

    def test_onboarding_sessions_keep_their_checklist_scope_without_sequential_locking(self):
        rows = [{"key": "5", "program_id": checklist, "complete": False, "flagged": False}
                for checklist in (101, 102)]
        track = sequence(rows, "onboarding")
        self.assertFalse(any(row["locked"] for row in track["rows"]))
        for row, checklist in zip(track["rows"], (101, 102)):
            params = parse_qs(urlsplit(row["url"]).query)
            self.assertNotEqual(params["session"][0], "5")
            self.assertEqual(decode_id("session", params["session"][0], "onboarding"), "5")
            self.assertEqual(decode_id("checklist", params["checklist"][0], "onboarding"), str(checklist))

    def test_new_induction_state_uses_the_legacy_normal_session_default(self):
        self.assertEqual(UsersProgramsSessionsState().is_from_post, 0)

    def test_live_session_checkbox_requires_playback_and_then_shows_qr_link(self):
        user = SimpleNamespace(pk=42, user_type=6, is_active=True, is_authenticated=True,
                               account_id=None, first_name="Tess", last_name="Lee", username="tess", rdone=1)
        location = {"id": 11, "key": "10:11", "name": "North"}
        brand = {"id": 10, "locations": [location]}
        row = {"key": "1952", "title": "Live training", "program_id": 7, "complete": False,
               "flagged": False, "reviewed": 0, "content": SimpleNamespace(video_link="lesson.mp4")}
        learning = {"orientation": {**sequence([row], "orientation"), "id": 7, "name": "Orientation"}}
        factory = RequestFactory()
        request = factory.post("/app/orientation/?session=1952", {"action": "live-complete", "completed": "yes"})
        request.user, request.session = user, {}
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_location", return_value={"brand": brand, "location": location}),
            patch("accounts.done_ui.load_dashboard", return_value={"courses": []}),
            patch("accounts.done_ui.load_learning", return_value=learning),
            patch("accounts.done_ui.player_content", return_value={"live_verification": True, "inline_video": True}),
            patch("accounts.done_ui.academy_quiz.watched", side_effect=[False, True]),
            patch("accounts.done_ui.academy_verification.complete_live_session") as complete,
        ):
            self.assertEqual(orientation(request).status_code, 403)
            complete.assert_not_called()
            self.assertEqual(orientation(request).status_code, 302)
            complete.assert_called_once_with(user.pk, "orientation", row, learning)
            row.update(complete=True, reviewed=1)
            request = factory.get("/app/orientation/?session=1952")
            request.user, request.session = user, {}
            response = orientation(request)
            self.assertContains(response, "Verify me")
            self.assertContains(response, '/qr.svg"')

    def test_verification_qr_route_serves_an_svg_only_to_the_learner(self):
        token = verification_token(42, "10:11", "onboarding", {"program_id": 101, "key": "5"})
        path = reverse("done_ui_verify_qr", args=[token])
        route = resolve(path)
        request = RequestFactory().get(path)
        request.user = SimpleNamespace(pk=42, is_authenticated=True, is_active=True, user_type=6)
        response = route.func(request, **route.kwargs)
        self.assertContains(response, "<svg")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response["Content-Type"], "image/svg+xml")
        request.user.pk = 43
        with self.assertRaises(Http404):
            route.func(request, **route.kwargs)

    def test_live_verification_requires_authorized_reviewer_and_assigned_location(self):
        learner = SimpleNamespace(pk=42, user_type=6, account_id=5, dep_id=4, first_name="Tess", last_name="Lee")
        reviewer = SimpleNamespace(pk=8, user_type=9, account_id=5, dep_id=4, is_active=True, is_authenticated=True)
        self.assertTrue(may_verify(reviewer, learner))
        self.assertFalse(may_verify(reviewer, SimpleNamespace(**{**vars(learner), "dep_id": 6})))
        self.assertFalse(may_verify(reviewer, SimpleNamespace(**{**vars(learner), "account_id": 6})))
        self.assertFalse(may_verify(reviewer, SimpleNamespace(**{**vars(learner), "pk": 8})))
        session = {"key": "1952", "title": "Live session", "program_id": 7, "complete": True, "flagged": False,
                   "reviewed": 1, "content": SimpleNamespace(verification_type=2)}
        token = verification_token(learner.pk, "10:11", "orientation", session)
        brand = {"id": 10, "locations": [{"id": 11, "key": "10:11", "name": "North"}]}
        factory = RequestFactory()
        request = factory.get("/app/orientation/verify/")
        request.user = reviewer
        question = SimpleNamespace(pk=1, question="Explain the process", answer="", image="", rating=5)
        with (
            patch("accounts.done_ui.Users.objects.filter") as users,
            patch("accounts.done_ui.assigned_brands", side_effect=[[brand], [], [brand], [brand], [brand]]) as assignments,
            patch("accounts.done_ui.load_learning", return_value={"orientation": {"rows": [session]}}),
            patch("accounts.done_ui.academy_verification.verification_questions", return_value=[question]),
        ):
            users.return_value.first.return_value = learner
            self.assertEqual(verify_session(request, token).status_code, 403)
            self.assertContains(verify_session(request, token), "Explain the process")
            request.user = SimpleNamespace(**{**vars(reviewer), "user_type": 13})
            self.assertContains(verify_session(request, token), "Explain the process")
            self.assertEqual(assignments.call_count, 5)
            request.user.account_id = 99
            self.assertEqual(verify_session(request, token).status_code, 403)

    def test_type_13_can_submit_own_pending_verification(self):
        admin = SimpleNamespace(pk=42, user_type=13, account_id=5, is_active=True, is_authenticated=True)
        session = {"key": "1952", "title": "Live session", "program_id": 7, "complete": False, "flagged": False,
                   "reviewed": 1, "content": SimpleNamespace(verification_type=2)}
        learning = {"orientation": {"rows": [session]}}
        token = verification_token(admin.pk, "10:11", "orientation", session)
        request = RequestFactory().post(reverse("done_ui_verify", args=[token]), {"confirm": "yes", "rating-1": "5"})
        request.user = admin
        brand = {"id": 10, "locations": [{"id": 11, "key": "10:11", "name": "North"}]}
        question = SimpleNamespace(pk=1, image="", rating=5)
        with (
            patch("accounts.done_ui.Users.objects.filter") as users,
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_learning", return_value=learning),
            patch("accounts.done_ui.academy_verification.verification_questions", return_value=[question]),
            patch("accounts.done_ui.academy_verification.record_verification", return_value={"passed": True, "score": 100}) as record,
        ):
            users.return_value.first.return_value = admin
            self.assertEqual(verify_session(request, token).status_code, 403)
            record.assert_not_called()
            session["complete"] = True
            self.assertEqual(verify_session(request, token).status_code, 200)
            record.assert_called_once_with(admin, admin, "orientation", session, learning, [question], [5], [""])

    def test_required_video_question_is_included_and_requires_a_video(self):
        pool = {
            1: {"id": 1, "text": "Pick one", "multiple": False, "choices": [{"id": "10", "text": "One"}],
                "correct": {"10"}, "seconds": 30},
            2: {"id": 2, "text": "Upload a video", "multiple": False, "choices": [],
                "video_response": True, "seconds": 0},
        }
        definition = (pool, 2, 80)
        questions, token, seconds = start_quiz(definition, [42])
        self.assertEqual(seconds, 30)
        self.assertTrue(questions[-1]["video_response"])
        with self.assertRaises(QuizVideoError):
            request = RequestFactory().post("/", {"token": token, "question-1": "10"})
            grade_quiz(request, definition, [42], "orientation", {}, 11, 7, 8)
        upload = SimpleUploadedFile("clip.mp4", b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00")
        self.assertEqual(video_answer_extension(upload), ".mp4")
        self.assertEqual(upload.tell(), 0)
        with self.assertRaises(QuizVideoError):
            video_answer_extension(SimpleUploadedFile("clip.mp4", b"not a video"))

    def test_quiz_renders_media_and_written_answer_without_exposing_key(self):
        pool = {
            1: {"id": 1, "text": "Read the diagram", "multiple": False, "choices": [],
                "media": "https://done.fyi/app/assets/images/diagram.png", "media_type": "1"},
            2: {"id": 2, "text": "Type the answer", "multiple": False, "choices": [],
                "written": True, "expected": "service standards"},
        }
        with patch("accounts.academy_quiz.default_storage.url", return_value="https://example.com/diagram.png") as sign:
            questions, _, seconds = start_quiz((pool, 2, 80), [42])
        by_id = {question["id"]: question for question in questions}
        sign.assert_called_once_with("diagram.png")
        self.assertEqual(by_id[1]["image"], "https://example.com/diagram.png")
        self.assertTrue(by_id[2]["written"])
        self.assertNotIn("expected", by_id[2])
        self.assertEqual(seconds, 60)
        self.assertEqual(question_seconds("1.5"), 90)
        self.assertTrue(written_answer_matches("service standards", "Service standard"))
        self.assertFalse(written_answer_matches("service standards", "holiday break"))

    def test_timed_quiz_rejects_an_expired_attempt_before_grading(self):
        definition = ({1: {"id": 1, "text": "Test", "multiple": False, "choices": [], "seconds": 45}}, 1, 80)
        identity = [42]
        with patch("accounts.academy_quiz.time.time", return_value=100):
            _, token, seconds = start_quiz(definition, identity)
        self.assertEqual(seconds, 45)
        request = RequestFactory().post("/", {"token": token})
        with patch("accounts.academy_quiz.time.time", return_value=145), self.assertRaises(QuizExpired):
            grade_quiz(request, definition, identity, "orientation", {}, 11, 7, 8)

    def test_session_quiz_requires_full_playback_before_showing_questions(self):
        factory = RequestFactory()
        user = SimpleNamespace(pk=42, user_type=1, is_active=True, is_authenticated=True,
                               first_name="Tess", last_name="Lee", username="tess", account_id=None, rdone=1)
        location = {"id": 11, "key": "10:11", "name": "North"}
        brand = {"id": 10, "locations": [location]}
        row = {"key": "2", "title": "Training tools", "complete": False, "flagged": False,
               "program_id": 7, "content": SimpleNamespace(video_link="lesson.mp4")}
        learning = {"orientation": {**sequence([row], "orientation"), "id": 7, "name": "Orientation"},
                    "program": {"id": 8}}
        browser_session = {}
        pool = {1: {"id": 1, "text": "What is the first step?", "multiple": False,
                    "choices": [{"id": "10", "text": "Read the guide"}], "correct": {"10"}}}

        def page(action=None, quiz=False):
            url = "/app/orientation/?session=2" + ("&quiz=1" if quiz else "")
            request = factory.post(url, action, HTTP_ACCEPT="application/json") if action is not None else factory.get(url)
            request.user = user
            request.session = browser_session
            return request

        identity = scope(page(), location, "orientation", row)
        with patch("accounts.academy_quiz.time.time", return_value=100):
            token = playback_token(identity)
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_location", return_value={"brand": brand, "location": location}),
            patch("accounts.done_ui.load_dashboard", return_value={"courses": []}),
            patch("accounts.done_ui.load_learning", return_value=learning),
            patch("accounts.done_ui.player_content", return_value={"has_quiz": True, "inline_video": True}),
            patch("accounts.done_ui.academy_quiz.quiz_definition", return_value=(pool, 1, 70)),
            patch("accounts.academy_quiz.time.time", return_value=140),
        ):
            self.assertContains(orientation(page()), "Watch the full video to unlock the quiz.")
            self.assertEqual(orientation(page(quiz=True)).status_code, 403)
            watch = {"token": token, "action": "watch", "duration": 60, "coverage": 2}
            self.assertEqual(orientation(page(watch)).status_code, 400)
            watch["coverage"] = 60
            self.assertJSONEqual(orientation(page(watch)).content, {"unlocked": True})
            self.assertContains(orientation(page()), "Take quiz")
            quiz_page = orientation(page(quiz=True))
            self.assertContains(quiz_page, "What is the first step?")
            self.assertNotContains(quiz_page, "academy-orient-list")
            with patch("accounts.done_ui.academy_quiz.grade_quiz", return_value={
                "passed": True, "score": 80,
                "wrong": [{"question": "What is the first step?", "selected": ["<wrong>"], "correct": []}],
            }):
                result = orientation(page({"token": "fixture"}, quiz=True))
            self.assertEqual(result.headers["Content-Type"], "application/json")
            self.assertContains(result, "Incorrect answers")
            self.assertContains(result, "&lt;wrong&gt;")
            self.assertNotContains(result, "academy-orient-list")

    def test_legacy_video_paths_sign_the_spaces_filename_only(self):
        with patch("accounts.academy_orientation.default_storage.url", return_value="https://spaces.example/video.mp4") as sign:
            for link in (
                "done.fyi/app/assets/videos/video.mp4",
                "https://done.fyi/app/assets/videos/archive/video.mp4?old=1",
                "/app/assets/videos/video.mp4",
            ):
                with self.subTest(link=link):
                    self.assertEqual(video_url(link), "https://spaces.example/video.mp4")
                    sign.assert_called_with("video.mp4")
            self.assertEqual(video_url("https://done.fyi/app/assets/videos/a%2Fb.mp4"), "")
            self.assertEqual(video_url("https://youtu.be/abcdefghijk"), "https://youtu.be/abcdefghijk")
            self.assertEqual(sign.call_count, 3)

    def test_orientation_renders_assigned_sessions_and_guards_direct_links(self):
        factory = RequestFactory()
        user = SimpleNamespace(pk=42, user_type=1, is_active=True, is_authenticated=True,
                               first_name="Tess", last_name="Lee", username="tess", account_id=None, rdone=1)
        location = {"id": 11, "key": "10:11", "name": "North"}
        brand = {"id": 10, "locations": [location]}
        rows = [
            {"key": "1", "title": "Welcome session", "complete": True, "flagged": False},
            {"key": "2", "title": "Training tools", "complete": False, "flagged": False},
            {"key": "3", "title": "Team standards", "complete": False, "flagged": False},
        ]
        learning = {"orientation": {**sequence(rows, "orientation"), "name": "Orientation", "title": "Welcome to Done"}}

        def request_page(params=None):
            request = factory.get("/app/orientation/", params or {})
            request.user = user
            request.session = {}
            return orientation(request)

        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.load_location", return_value={"brand": brand, "location": location}),
            patch("accounts.done_ui.load_dashboard", return_value={"courses": []}),
            patch("accounts.done_ui.load_learning", return_value=learning) as load_learning,
            patch("accounts.done_ui.player_content", return_value={
                "description": "The assigned video", "youtube": "abcdefghijk",
            }) as player,
        ):
            landing = request_page()
            self.assertContains(landing, "Welcome session")
            self.assertContains(landing, "Next session")
            self.assertContains(landing, "Locked")
            self.assertContains(landing, 'src="/app/assets/app.js"')
            load_learning.assert_called_once_with(user, 10, 11)
            response = request_page({"session": "2"})
            self.assertContains(response, "The assigned video")
            self.assertContains(response, 'referrerpolicy="strict-origin-when-cross-origin"')
            self.assertContains(response, "https://www.youtube.com/watch?v=abcdefghijk")
            self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")
            self.assertEqual(request_page({"session": "3"}).status_code, 403)
            with self.assertRaises(Http404):
                request_page({"session": "99"})
            player.assert_called_once_with(rows[1])

    def test_ci_course_rules_prioritize_required_items_and_distinguish_statuses(self):
        counts = snapshot_counts({
            "orientation_total_sessions": "10", "orientation_success_sessions": "5", "orientation_percentage": "50",
            "product_total_section": 3, "product_percentage": 50,
            "program_total_sessions": 2, "program_success_sessions": 0, "program_percentage": 0,
            "advance_total_sessions": 4, "advance_total_success": 4, "advance_percentage": 100,
            "accreditation_total_sessions": 5, "accreditation_success_sessions": 2, "accreditation_percentage": 38.5,
            "onboarding_total_sessions": 1, "onboarding_success_sessions": 1, "onboarding_percentage": 100,
        })
        counts.update({
            "mvv": (1, 0, Decimal(0)), "handbook": (1, 0, Decimal(0)),
            "job": (1, 1, Decimal(100)), "franchise": (3, 2, Decimal("66.67")),
        })
        cards = course_cards({}, counts)
        self.assertEqual([card["key"] for card in cards], [
            "mvv", "handbook", "orientation", "onboarding", "program", "product",
            "advance", "accreditation", "franchise", "job",
        ])
        by_key = {card["key"]: card for card in cards}
        self.assertEqual(counts["product"][1], 2)
        self.assertEqual(by_key["accreditation"]["percentage"], 38.5)
        self.assertEqual(by_key["program"]["status_label"], "Not started")
        self.assertEqual(by_key["advance"]["status_label"], "Complete")
        self.assertTrue(by_key["orientation"]["locked"])
        self.assertFalse(by_key["handbook"]["locked"])
        self.assertEqual(by_key["franchise"]["description"], "1 file to read and accept")

    def test_academy_renders_location_and_session_templates(self):
        request = RequestFactory().get("/app/")
        request.user = SimpleNamespace(
            pk=42, user_type=1, is_active=True, is_authenticated=True,
            first_name="Tess", last_name="Lee", username="tess", account_id=5,
        )
        request.session = {}
        location = {"id": 11, "name": "North", "key": "10:11", "timezone": "Asia/Kolkata"}
        brand = {"id": 10, "brand_name": "Training", "country_count": 1, "locations": [location]}
        with (
            patch("accounts.done_ui.assigned_brands", return_value=[brand]),
            patch("accounts.done_ui.Accounts.objects.filter") as account,
            patch("accounts.done_ui.load_location", return_value={
                "brand": brand, "location": location,
            }),
            patch("accounts.done_ui.load_dashboard", return_value={
                "courses": [{"title": "North Program", "percentage": 50, "status": "progress", "count_status": "progress"}],
                "overall": 50, "total": 1,
            }) as load_dashboard,
        ):
            account.return_value.values_list.return_value.first.return_value = "Training Group"
            response = home(request)

        self.assertContains(response, "Welcome back, Tess!")
        self.assertContains(response, "North Program")
        self.assertContains(response, "50% overall progress")
        self.assertContains(response, "Training Group")
        self.assertContains(response, "Tess Lee")
        self.assertContains(response, "1 country · 1 location")
        self.assertContains(response, 'value="10:11"')
        self.assertContains(response, 'data-location-key="10:11"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'class="app-view active" id="view-home"')
        self.assertContains(response, 'class="app-view" id="view-brand"')
        self.assertNotContains(response, "Change location")
        load_dashboard.assert_called_once_with(request.user, 10, 11)
        self.assertNotContains(response, "{% if selected %}")
        self.assertNotContains(response, "{{ selected.location.name }}")

    def test_legacy_static_includes_cannot_expose_django_templates(self):
        for fragment in DYNAMIC_FRAGMENTS:
            with self.subTest(fragment=fragment):
                source = (UI / fragment).read_text(encoding="utf-8")
                self.assertNotIn("{%", source)
                self.assertNotIn("{{", source)

    def test_home_data_uses_validated_location_and_requires_selection(self):
        request = RequestFactory().get("/app/api/home/?location=999")
        request.user = SimpleNamespace(pk=42, user_type=1, is_active=True, is_authenticated=True)
        request.session = {"academy_location": "10:999"}
        brands = [{"id": 10, "locations": [{"id": 11, "key": "10:11"}, {"id": 12, "key": "10:12"}]}]
        with (
            patch("accounts.done_ui.assigned_brands", return_value=brands),
            patch("accounts.done_ui.load_dashboard", return_value={"total": 2}) as load_dashboard,
        ):
            self.assertEqual(dashboard_data(request).status_code, 409)
            load_dashboard.assert_not_called()
            request.session["academy_location"] = "10:12"
            self.assertJSONEqual(dashboard_data(request).content, {"total": 2})
            load_dashboard.assert_called_once_with(request.user, 10, 12)


class AccountCreationTests(SimpleTestCase):
    def test_brand_and_location_fields_use_legacy_types(self):
        brands = [{
            'name': 'Test brand',
            'active': False,
            'custom_app': True,
            'renew_date': '2027-12-01',
            'feature_ids': ['5'],
            'countries': [{
                'name': 'India',
                'locations': [{
                    'name': 'Test location',
                    'active': True,
                    'timezone': 'Asia/Kolkata',
                    'number_of_users': '20',
                    'renew_date': '2027-12-15',
                }],
            }],
        }]
        with patch('accounts.create_views.CompanyFeatures.objects.filter') as features:
            features.return_value.values_list.return_value = [5]
            (name, custom_app, active, renewal, feature_ids, countries), = _validate_brands(brands)
        self.assertEqual((name, custom_app, active, renewal.date(), feature_ids),
                         ('Test brand', True, False, date(2027, 12, 1), [5]))
        (country_name, (location,)), = countries
        loc_name, loc_active, user_limit, tz, loc_renewal = location
        self.assertEqual((country_name, loc_name, loc_active, user_limit, tz, loc_renewal.date()),
                         ('India', 'Test location', True, 20, 'Asia/Kolkata', date(2027, 12, 15)))

        brands[0]['countries'][0]['locations'][0]['timezone'] = 'Invalid/Timezone'
        with self.assertRaisesMessage(ProvisionError, 'Invalid timezone for Test location.'):
            _validate_brands(brands)

    def test_form_renders_ids_and_administrator_fields_for_submission(self):
        html = render_to_string('dashboard/superadmin/views/create_account.html', {
            'account_owners': [{'pk': 21, 'first_name': 'Test', 'last_name': 'Owner'}],
            'account_brand_features': [{'id': 5, 'title': 'Test feature'}],
            'account_live_training': [{'pk': 19, 'title': 'Train the Trainer', 'price': '4950'}],
            'account_integrations': [{'pk': 15, 'title': 'Test integration', 'price': '200'}],
        })
        self.assertIn('<option value="21">Test Owner</option>', html)
        self.assertIn('<option value="5">Test feature</option>', html)
        self.assertIn('data-package-id="15"', html)
        self.assertIn('data-group="live" data-package-id="19"', html)
        self.assertIn('id="ca-admin-email"', html)
        self.assertIn('id="ca-account-renewal"', html)

class AdministratorOnboardingTests(SimpleTestCase):
    def test_invitation_sets_legacy_password_and_cannot_be_reused(self):
        from types import SimpleNamespace
        from urllib.parse import urlsplit

        from django.test import RequestFactory

        from .admin_onboarding import send_administrator_invite
        from .legacy_password import verify_legacy_password

        user = SimpleNamespace(
            pk=42, email='admin@example.com', password='!account-invite:example',
        )
        request = RequestFactory().get('/', secure=True)
        with patch('accounts.admin_onboarding.send_mail', return_value=1) as send:
            self.assertTrue(send_administrator_invite(request, user))
        text = send.call_args.args[1]
        link = next(line for line in text.splitlines() if line.startswith('https://'))
        self.assertNotIn(user.password, link)
        path = urlsplit(link).path
        password = '4!Novel-Blue-Entry'
        with patch('accounts.admin_onboarding.pending_administrators') as pending:
            queryset = pending.return_value.filter.return_value
            queryset.first.side_effect = [user, user, None]
            queryset.update.return_value = 1
            self.assertContains(self.client.get(path, secure=True), 'Set your password')
            result = self.client.post(path, {
                'password': password, 'confirm': password,
            }, secure=True)
            self.assertContains(result, 'Password set')
            changes = queryset.update.call_args.kwargs
            self.assertEqual(changes['active'], 1)
            self.assertEqual(changes['resettoken'], '')
            self.assertTrue(verify_legacy_password(password, changes['password']))
            replay = self.client.post(path, {'password': password, 'confirm': password}, secure=True)
            self.assertContains(replay, 'Invitation unavailable', status_code=400)
            queryset.update.assert_called_once()

    def test_tampered_invitation_does_not_change_account(self):
        from types import SimpleNamespace

        from django.urls import reverse

        path = reverse('administrator_set_password', args=[42, 'invalid-signature'])
        with patch('accounts.admin_onboarding.pending_administrators') as pending:
            queryset = pending.return_value.filter.return_value
            queryset.first.return_value = SimpleNamespace(
                pk=42, email='admin@example.com', password='!account-invite:example',
            )
            self.assertContains(self.client.post(path, {
                'password': '4!Novel-Blue-Entry', 'confirm': '4!Novel-Blue-Entry',
            }), 'Invitation unavailable', status_code=400)
            queryset.update.assert_not_called()

class PointOfContactTests(TestCase):
    def test_contact_fields_are_saved_separately_and_returned_in_account_details(self):
        from types import SimpleNamespace
        from django.urls import reverse
        from .create_views import _validate_contact
        from .models import AccountContact

        contact = _validate_contact({
            'first_name': ' Sam ', 'last_name': 'Patel', 'email': 'sam@example.com',
            'phone': '+1 555 0100', 'role': 'Operations',
        })
        AccountContact.objects.create(account_id=42, **contact)
        staff = SimpleNamespace(pk=1, is_authenticated=True)
        with (
            patch('django.contrib.auth.middleware.auth.get_user', return_value=staff),
            patch('teamaccounts.dashboard_access.dashboard_access', return_value=('SUPER_ADMIN', set())),
            patch('accounts.views.is_accounts_super_admin', return_value=True),
            patch('accounts.views.Accounts.objects.filter') as accounts,
            patch('accounts.views.build_accounts_data', return_value=[{'company': 'Test Company'}]),
        ):
            accounts.return_value.first.return_value = SimpleNamespace(pk=42)
            response = self.client.get(reverse('account_detail', args=[42]))
        self.assertEqual(response.json()['account']['contact'], contact)

    def test_blank_contact_and_invalid_email(self):
        from .create_views import _validate_contact

        self.assertEqual(_validate_contact({'first_name': ' '}), {})
        with self.assertRaisesMessage(ProvisionError, 'Enter a valid Point of Contact email.'):
            _validate_contact({'email': 'invalid'})

class EditAccountTests(TestCase):
    def test_account_list_edit_loads_and_saves_the_selected_account(self):
        from types import SimpleNamespace

        from django.urls import reverse

        from legacydb.models import Accounts, BrandsData
        from .models import AccountContact

        account = Accounts(id=42, company='Original', company_name='Original', address='Original address')
        url = reverse('edit_account', args=[account.pk])
        user = SimpleNamespace(pk=1, is_authenticated=True)
        with (
            patch('django.contrib.auth.middleware.auth.get_user', return_value=user),
            patch('teamaccounts.dashboard_access.dashboard_access', return_value=('SUPER_ADMIN', set())),
            patch('accounts.edit_views.is_accounts_super_admin', return_value=True) as access,
            patch('accounts.edit_views.get_object_or_404', return_value=account) as load,
            patch.object(Accounts, 'save') as save,
            patch('accounts.edit_views.BrandsData.objects.filter', return_value=BrandsData.objects.none()),
            patch('accounts.edit_views.account_configuration', return_value={
                'brands': [{'brand_name': 'Existing Brand', 'countries': []}],
                'integrations': [{'title': 'Existing Integration'}],
            }),
        ):
            page = self.client.get(url)
            self.assertContains(page, 'value="Original"')
            self.assertContains(page, 'Back to Account List')
            embedded = self.client.get(url, HTTP_X_ACCOUNT_EDITOR='dashboard')
            self.assertContains(embedded, 'data-account-editor-content')
            self.assertNotContains(embedded, '<!doctype html>')
            self.assertContains(embedded, f'action="{url}"')
            view_url = reverse('view_account', args=[account.pk])
            readonly = self.client.get(view_url)
            self.assertContains(readonly, 'View Account')
            self.assertContains(readonly, 'Existing Brand')
            self.assertContains(readonly, 'Existing Integration')
            self.assertContains(readonly, 'disabled')
            self.assertNotContains(readonly, 'Save changes')
            self.assertEqual(self.client.post(view_url, {'company': 'Unauthorized'}).status_code, 405)
            response = self.client.post(url, {
                'company': 'Updated Company',
                'address': 'Updated address',
                'email': 'office@example.com',
                'renudate': '2027-12-15',
                'contact-first_name': 'Sam',
                'contact-email': 'sam@example.com',
            })
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.url, reverse('superadmin_dashboard') + '?view=accountlist')
            self.assertEqual(load.call_args.kwargs['pk'], 42)
            self.assertEqual(account.company_name, 'Updated Company')
            self.assertEqual(account.renudate, date(2027, 12, 15))
            self.assertIn('company_name', save.call_args.kwargs['update_fields'])
            self.assertEqual(AccountContact.objects.get(account_id=42).email, 'sam@example.com')
            embedded_save = self.client.post(url, {
                'company': account.company,
                'address': account.address,
                'email': account.email,
                'renudate': account.renudate.isoformat(),
                'contact-first_name': 'Sam',
                'contact-email': 'sam@example.com',
            }, HTTP_X_ACCOUNT_EDITOR='dashboard')
            self.assertEqual(embedded_save.status_code, 204)

            access.return_value = False
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url, {'company': 'Unauthorized'}).status_code, 403)
            save.assert_called_once()

class RevenueReportTests(SimpleTestCase):
    def test_forecast_rolls_saved_month_and_day_forward(self):
        from decimal import Decimal
        from .revenue_views import renewal_forecast, renewal_rows

        accounts = [
            {'id': 1, 'company': 'Future', 'renewal': date(2027, 1, 5), 'license': Decimal('150')},
            {'id': 2, 'company': 'Past', 'renewal': date(2026, 11, 29), 'license': Decimal('200')},
        ]
        today = date(2026, 12, 1)
        renewals = renewal_rows(accounts, today)
        self.assertEqual([row['company'] for row in renewals], ['Future', 'Past'])
        self.assertEqual(renewals[1]['renewal'], date(2027, 11, 29))
        forecast = renewal_forecast(renewals, today)
        self.assertEqual(forecast['monthly'][1], {'label': 'Jan 2027', 'amount': Decimal('150')})
        self.assertEqual(forecast['annual'][0]['amount'], 0)
        self.assertEqual(forecast['annual'][1]['amount'], Decimal('350'))

    def test_february_29_uses_last_day_of_february_in_non_leap_year(self):
        from .revenue_views import next_renewal

        saved = date(2024, 2, 29)
        self.assertEqual(next_renewal(saved, date(2027, 2, 28)), date(2027, 2, 28))
        self.assertEqual(next_renewal(saved, date(2027, 3, 1)), date(2028, 2, 29))

    def test_split_preserves_unallocated_amounts(self):
        from decimal import Decimal
        from unittest.mock import MagicMock
        from .revenue_views import revenue_split

        global_shares, region_shares, partner_shares = MagicMock(), MagicMock(), MagicMock()
        for model, rows in (
            (global_shares, [{'account_id': 1, 'year': '2026', 'license_share': 50}]),
            (region_shares, [{'account_id': 1, 'year': '2026', 'license_share': 25}]),
            (partner_shares, []),
        ):
            model.objects.filter.return_value.order_by.return_value.values.return_value = rows
        with patch('accounts.revenue_views.SEGMENTS', {
            'global': global_shares, 'region': region_shares, 'partner': partner_shares,
        }):
            split = revenue_split([{'id': 1, 'license': Decimal('500'), 'integration': Decimal('80'), 'extra': Decimal('0')}])
        self.assertEqual(split['global']['license'], Decimal('250'))
        self.assertEqual(split['region']['license'], Decimal('125'))
        self.assertEqual(split['unallocated']['license'], Decimal('125'))
        self.assertEqual(split['unallocated']['integration'], Decimal('80'))
