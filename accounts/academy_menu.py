"""Learner menu catalog and section quizzes backed by the CI tables."""

from collections import defaultdict
from urllib.parse import urlencode

from django.db import transaction
from django.http import Http404, JsonResponse
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from . import academy_quiz
from .academy_orientation import media_url, video_url, youtube_video_id
from .academy_url_ids import decode_id, encode_id


QUIZ_TYPES = {
    1: ("Section quiz", models.UsersMenuSectionState, "product_regular"),
    2: ("Product detail quiz", models.UsersMenuSectionDetailState, "product_detail"),
}
MENU_IDS = ("menu", "section", "item")


def menu_url(**params):
    url = reverse("done_ui_menu")
    encoded = {kind: encode_id(kind, value, "menu") if kind in MENU_IDS else value for kind, value in params.items()}
    return f"{url}?{urlencode(encoded)}" if encoded else url


def choose(rows, requested):
    if requested is None:
        return next(iter(rows), None)
    result = next((row for row in rows if str(row.pk) == requested), None)
    if result is None:
        raise Http404
    return result


def menu_context(request, brand, location):
    catalogs = list(models.RestMenu.objects.filter(
        brand_id=brand["id"], location_id=location["id"], archived=0,
    ).order_by("step_nb", "pk"))
    menu = choose(catalogs, decode_id("menu", request.GET.get("menu"), "menu"))
    page = {"catalogs": catalogs, "menu": menu, "menu_page": True, "track_key": "menu"}
    for catalog in catalogs:
        catalog.url = menu_url(menu=catalog.pk)
    if not menu:
        return page

    sections = list(models.MenuSections.objects.filter(menu_id=menu.pk, archived=0).order_by("step_nb", "pk"))
    section = choose(sections, decode_id("section", request.GET.get("section"), "menu"))
    assignments = list(models.MenuItemAssign.objects.filter(
        section_id__in=[entry.pk for entry in sections],
    ).order_by("rank", "pk").values_list("section_id", "menu_item_id"))
    items = models.RestMenuItems.objects.filter(archived=0).in_bulk({item_id for _, item_id in assignments})
    by_section = defaultdict(dict)
    for section_id, item_id in assignments:
        if item_id in items:
            by_section[section_id][item_id] = items[item_id]
    for entry in sections:
        entry.url = menu_url(menu=menu.pk, section=entry.pk)
    page.update(sections=sections, section=section, item_count=len(items))
    if not section:
        return page

    query = request.GET.get("q", "").strip()
    item = choose(by_section[section.pk].values(), decode_id("item", request.GET["item"], "menu")) if "item" in request.GET else None
    listing = [
        {"item": product, "url": menu_url(menu=menu.pk, section=entry.pk, item=product.pk),
         "section": entry.section_name}
        for entry in (sections if query else [section])
        for product in by_section[entry.pk].values()
        if not query or query.casefold() in (product.item_name or "").casefold()
    ]
    if "quiz" not in request.GET:
        for row in listing:
            row["photo"] = academy_quiz.question_media(row["item"].photo, 1).get("image")
    page.update(items=listing, query=query, item=item, landing_url=section.url,
                menu_token=encode_id("menu", menu.pk, "menu"), section_token=encode_id("section", section.pk, "menu"))
    if item:
        video = video_url(item.video)
        steps = list(models.ItemSteps.objects.filter(item_id=item.pk).order_by("step_nb", "pk"))
        for step in steps:
            step.image_url = academy_quiz.question_media(step.photo, 1).get("image")
            step.video_url = video_url(step.video_link)
            step.youtube = youtube_video_id(step.video_url)
        ingredients = list(models.ItemIngredients.objects.filter(item_id=item.pk).order_by("step_nb", "pk"))
        for ingredient in ingredients:
            ingredient.image_url = academy_quiz.question_media(ingredient.ingredient_image, 1).get("image")
            ingredient.video_url = video_url(ingredient.video_link)
        page.update(
            item_photo=academy_quiz.question_media(item.photo, 1).get("image"),
            item_video=video, item_youtube=youtube_video_id(video), item_pdf=media_url(item.pdf_link),
            section_products=[
                {"item": product, "url": menu_url(menu=menu.pk, section=section.pk, item=product.pk),
                 "photo": academy_quiz.question_media(product.photo, 1).get("image")}
                for product in by_section[section.pk].values()
            ],
            prices=models.RestMenuItemPrices.objects.filter(item_id=item.pk).order_by("pk") if item.iitem_price else [],
            ingredients=ingredients,
            steps=steps,
        )
        if request.method == "GET" and request.headers.get("X-Menu-Detail") == "1" and not request.GET.get("quiz"):
            return page

    quiz_type = request.GET.get("quiz")
    quizzes = []
    for kind, (title, state_model, _) in QUIZ_TYPES.items():
        questions = models.SectionQuestions.objects.filter(section_id=section.pk, section_type=kind)
        if by_section[section.pk]:
            questions = questions.filter(item_id__in=by_section[section.pk])
        else:
            questions = questions.filter(item_id__isnull=True)
        count = questions.count()
        if not count:
            continue
        state = state_query(state_model, request.user.pk, menu, section).first()
        url = menu_url(menu=menu.pk, section=section.pk, quiz=kind)
        quizzes.append({"title": title, "count": count, "state": state, "url": url,
                        "passed": bool(state and state.success == 1 and state.flagit != 2)})
        if quiz_type == str(kind):
            page["quiz"] = section_quiz(request, brand, location, menu, section, kind, questions, count, url)
    if quiz_type and "quiz" not in page:
        raise Http404
    page["quizzes"] = quizzes
    page["question_count"] = sum(entry["count"] for entry in quizzes)
    page["section_progress"] = round(100 * sum(entry["passed"] for entry in quizzes) / len(quizzes)) if quizzes else 0
    page["section_status"] = (
        "No quiz yet" if not quizzes else
        "Flagged" if any(entry["state"] and entry["state"].flagit == 2 for entry in quizzes) else
        "Complete" if page["section_progress"] == 100 else
        "In progress" if any(entry["state"] and entry["state"].attempts for entry in quizzes) else
        "Not started"
    )
    page["next_item"] = next(iter(listing), None) if not query else None
    return page


def state_query(model, user_id, menu, section):
    return model.objects.filter(user_id=user_id, menu_id=menu.pk, section_id=section.pk).order_by("-pk")


def section_quiz(request, brand, location, menu, section, kind, questions, count, url):
    passing = models.ExamsConfig.objects.filter(brand_id=brand["id"]).order_by("pk").values_list("section_min", flat=True).first() or 70
    definition = academy_quiz.question_pool(questions.exclude(qtype=5), models.SectionQuestionsAnswers, count, passing)
    quiz = {"url": url, "title": QUIZ_TYPES[kind][0]}
    if definition is None or len(definition[0]) != count:
        return {**quiz, "unavailable": True}
    identity = ["menu", request.user.pk, location["id"], menu.pk, section.pk, kind]
    if request.method == "POST":
        try:
            graded = academy_quiz.score_quiz(request, definition, identity)
        except academy_quiz.QuizExpired:
            return {**quiz, "expired": True}
        if graded is not None:
            result, _, answers = graded
            record_score(request.user.pk, location["id"], menu, section, kind, result, answers)
            return {**quiz, "result": result}
        quiz["error"] = "Check your answers and try submitting again."
        if request.headers.get("Accept") == "application/json":
            return quiz
    quiz["questions"], quiz["attempt"], quiz["seconds"] = academy_quiz.start_quiz(definition, identity)
    return quiz


@transaction.atomic
def record_score(user_id, location_id, menu, section, kind, result, answers):
    models.Users.objects.select_for_update().only("pk").get(pk=user_id)
    _, model, history_type = QUIZ_TYPES[kind]
    now = timezone.now()
    timestamp = int(now.timestamp())
    state = state_query(model, user_id, menu, section).first()
    if state is None:
        state = model(user_id=user_id, menu_id=menu.pk, section_id=section.pk, attempts=0,
                      start_date=timestamp, success=0, score=0, reviewd=0, retake=0, pending=0,
                      flagtime=0, flagit=0, by_app=0, userstamp="0", userstampr="0")
    attempt_type = "Retake" if state.retake else "flag" if state.flagit == 2 else "regular"
    state.attempts += 1
    if result["passed"]:
        state.success, state.reviewd, state.end_date = 1, 1, timestamp
        state.score = result["score"]
        state.pending = state.retake = state.flagit = state.flagtime = 0
    elif state.success != 1 or state.flagit == 2:
        state.score, state.pending = result["score"], 1
    state.save()
    history = models.SessionQuizHistory.objects.create(
        user_id=user_id, program_id=menu.pk, session_id=section.pk, session_type=history_type,
        quiz_type=attempt_type, score=result["score"], status="completed" if result["passed"] else "failed",
        created=timezone.localdate(),
    )
    models.UsersQuestionAnswers.objects.bulk_create([
        models.UsersQuestionAnswers(session_quiz_id=history.pk, question_id=question_id, answer_id=answer[:250])
        for question_id, responses in answers.items() for answer in responses
    ])
    if result["passed"]:
        program_id = models.UsersProgramsState.objects.filter(user_id=user_id).order_by(
            "-start_date", "-pk",
        ).values_list("program_id", flat=True).first()
        bootcamp_id = None
        if program_id is not None:
            bootcamp_id = models.DepartmentPrograms.objects.filter(pk=program_id).values_list(
                "bootcamp_id", flat=True,
            ).first()
        models.UsersProgressCron.objects.create(
            user_id=user_id, program_id=program_id, bootcamp_id=bootcamp_id,
            location_id=location_id, status=0, type="PRODUCT", created_at=now,
        )


def quiz_response(request, context):
    quiz = context["quiz"]
    if not quiz.get("result") and not quiz.get("expired"):
        return JsonResponse({"error": quiz.get("error", "This quiz is unavailable.")}, status=400)
    html = render_to_string("accounts/academy/quiz_panel.html", context, request=request)
    return JsonResponse({"html": html})
