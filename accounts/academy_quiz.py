"""Playback and choice-quiz handling for academy training sessions."""

import json
import math
import random
import time
from contextlib import ExitStack
from hashlib import sha256
from html import unescape
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError
from django.core import signing
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb import models
from .academy_dashboard import read_json
from .academy_orientation import onboarding_programs, youtube_video_id


TRACKS = {
    "orientation": (models.BootcampQuestions, models.BootcampQuestionsAnswers,
                    models.UsersBootcampsSessionsState, "bootcamp_id", "session"),
    "program": (models.SessionsQuestions, models.SessionsQuestionsAnswers,
                models.UsersProgramsSessionsState, "program_id", "prog_session"),
    "onboarding": (models.OnboardingQuestions, models.OnboardingQuestionsAnswers,
                   models.UsersOnboardingSessionsState, "program_id", ""),
    "advance": (models.BootcampQuestionsAdv, models.BootcampQuestionsAnswersAdv,
                models.AdvanceProgress, "bootcamp_id", "adv_session"),
    "accreditation": (models.AccreditationQuestions, models.AccreditationQuestionsAnswers,
                      models.UsersAccreditationSessionsState, "accreditation_id", ""),
}
EXAMS = {
    "orientation": {"ex1": models.UsersBootcampsEx1, "ex2": models.UsersBootcampsEx2},
    "program": {"ex1": models.UsersProgramsEx1, "ex2": models.UsersProgramsEx2},
}
WATCH_SALT = "academy-video-watch"
QUIZ_SALT = "academy-choice-quiz"
VIDEO_UPLOAD_LIMIT = 50 * 1024 * 1024


class QuizExpired(Exception):
    pass


class QuizVideoError(Exception):
    pass


def video_answer_extension(upload):
    if not upload or not 0 < upload.size <= VIDEO_UPLOAD_LIMIT:
        raise QuizVideoError("Attach a video up to 50 MB for each video response.")
    header = upload.read(16)
    upload.seek(0)
    if header[4:8] == b"ftyp":
        return ".mov" if header[8:12] == b"qt  " else ".mp4"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return ".webm"
    raise QuizVideoError("Choose an MP4, MOV, or WebM video.")


def question_seconds(minutes):
    try:
        seconds = float(minutes or 0) * 60
    except (TypeError, ValueError):
        return 30
    return max(1, math.ceil(seconds)) if math.isfinite(seconds) and seconds > 0 else 30


def scope(request, location, track, session):
    video = (getattr(session["content"], "video_link", "") or "").encode()
    return [request.user.pk, location["key"], track, session["program_id"], session["key"], sha256(video).hexdigest()[:16]]


def watched(request, identity):
    return identity in request.session.get("academy_videos_watched", [])


def playback_token(identity):
    return signing.dumps([identity, time.time()], salt=WATCH_SALT)


def record_watch(request, identity):
    try:
        signed_identity, opened = signing.loads(request.POST["token"], salt=WATCH_SALT, max_age=86400)
        duration = float(request.POST["duration"])
        coverage = float(request.POST["coverage"])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return False
    if (
        signed_identity != identity or not math.isfinite(duration) or not math.isfinite(coverage)
        or duration <= 0 or coverage < duration - min(0.75, duration * 0.02) or coverage > duration + 1
        or time.time() - opened < duration / 2 - 1
    ):
        return False
    if not watched(request, identity):
        recent = request.session.get("academy_videos_watched", [])
        request.session["academy_videos_watched"] = [*recent[-19:], identity]
    return True


def quiz_definition(brand_id, track, session_id, rows=None):
    questions, answers, _, _, prefix = TRACKS[track]
    if rows is None:
        question_query = questions.objects.filter(session_id=session_id)
    else:
        prefix = ("prog_" if track == "program" else "") + ("exam1" if session_id == "ex1" else "exam2")
        eligible = [
            row["key"] for row in rows if row["content"] is not None
            and (track == "program" or row["content"].verification_type == 1)
        ]
        if session_id == "ex1":
            eligible = eligible[:(len(eligible) + 1) // 2]
        question_query = questions.objects.filter(session_id__in=eligible, qtype__in=(1, 2, 3, 4))
    if track == "onboarding":
        limit, passing = 7, 70
    elif track == "accreditation":
        limit = question_query.count()
        passing = models.ExamsConfig.objects.filter(brand_id=brand_id).order_by("pk").values_list(
            "accreditation_min_score", flat=True,
        ).first()
    else:
        config = models.ExamsConfig.objects.filter(brand_id=brand_id).order_by("pk").values(
            f"{prefix}_min_questions", f"{prefix}_min",
        ).first() or {}
        limit = config.get(f"{prefix}_min_questions")
        passing = config.get(f"{prefix}_min")
    if not limit or not passing:
        return None
    return question_pool(question_query, answers, limit, passing)


def question_pool(question_query, answers, limit, passing):
    question_rows = list(question_query.order_by("pk"))
    if not question_rows or any(question.qtype not in (1, 2, 3, 4, 5) for question in question_rows):
        return None
    options = {}
    for answer in answers.objects.filter(question_id__in=[row.pk for row in question_rows], deleted=0):
        options.setdefault(answer.question_id, []).append(answer)
    pool = {}
    for question in question_rows:
        choices = options.get(question.pk, [])
        correct = {str(answer.pk) for answer in choices if answer.answer_validity == 1}
        if question.qtype in (1, 3, 4) and (
            len(choices) < 2 or not correct or (question.qtype != 3 and len(correct) != 1)
        ):
            return None
        pool[question.pk] = {
            "id": question.pk, "text": strip_tags(unescape(question.question_text)),
            "multiple": question.qtype == 3, "correct": correct,
            "written": question.qtype == 2, "expected": question.includes,
            "video_response": question.qtype == 5,
            "seconds": 0 if question.qtype == 5 else question_seconds(question.times),
            "media": question.image, "media_type": question.media_type,
            "choices": [{"id": str(answer.pk), "text": strip_tags(unescape(answer.answer_text))} for answer in choices],
        }
    return pool, limit, passing


def question_media(value, media_type):
    if not value or str(media_type) not in {"1", "2"}:
        return {}
    try:
        if str(media_type) == "2":
            youtube = youtube_video_id(value)
            if youtube:
                return {"youtube": youtube}
        filename = unquote(urlsplit(value).path.rsplit("/", 1)[-1])
    except ValueError:
        return {}
    if not filename or filename in {".", ".."} or any(char in "/\\" or ord(char) < 32 for char in filename):
        return {}
    return {"image" if str(media_type) == "1" else "video": default_storage.url(filename)}


def word_matches(expected, submitted):
    """Use the CI helper's 70% Levenshtein word match."""
    size = max(len(expected), len(submitted))
    if not size or abs(len(expected) - len(submitted)) * 10 > size * 3:
        return False
    previous = list(range(len(submitted) + 1))
    for row, letter in enumerate(expected, 1):
        current = [row]
        for column, other in enumerate(submitted, 1):
            current.append(min(current[-1] + 1, previous[column] + 1, previous[column - 1] + (letter != other)))
        previous = current
    return previous[-1] * 10 <= size * 3


def written_answer_matches(expected, submitted):
    keywords = (expected or "").encode().lower().split(b" ")
    answer_words = set(submitted.encode().lower().split(b" "))
    matches = sum(any(word_matches(keyword, word) for word in answer_words) for keyword in keywords)
    return matches * 2 >= len(keywords)


def start_quiz(definition, identity):
    pool, limit, _ = definition
    required = [key for key, question in pool.items() if question.get("video_response")]
    scored = [key for key in pool if key not in required]
    ids = random.sample(scored, min(max(1, limit - len(required)), len(scored))) + required
    questions = []
    for question_id in ids:
        question = pool[question_id]
        questions.append({
            "id": question_id, "text": question["text"], "multiple": question["multiple"],
            "written": question.get("written", False),
            "video_response": question.get("video_response", False),
            "choices": random.sample(question["choices"], len(question["choices"])),
            **question_media(question.get("media"), question.get("media_type")),
        })
    seconds = sum(pool[question_id].get("seconds", 30) for question_id in ids)
    deadline = time.time() + seconds if seconds else None
    return questions, signing.dumps([identity, ids, deadline], salt=QUIZ_SALT), seconds


def refresh_progress(user_id, track, bootcamp_id, program_id, now):
    """Recalculate the affected part of the shared CI progress snapshot."""
    _, _, state_model, field, _ = TRACKS[track]
    if track == "orientation":
        course_id = bootcamp_id
        links = models.BootcampLinkedSessions.objects.filter(bootcamp_id=course_id)
        sessions = models.BootcampSessions.objects.filter(deleted=0, admin_verify=1)
    else:
        course_id = program_id
        links = models.LinkedSessions.objects.filter(program_id=course_id)
        sessions = models.ProgramSessions.objects.filter(deleted=0, admin_verify=1)
    sessions = sessions.filter(pk__in=links.values("sess_id"))
    completed = state_model.objects.filter(
        user_id=user_id, success=1, session_id__in=sessions.values("pk"), **{field: course_id},
    )
    success = completed.values("session_id").distinct().count()
    reviewed = completed.filter(reviewd=2).values("session_id").distinct().count()
    total = (sessions if track == "orientation" else sessions.filter(type=0)).count()
    exam_total = exam_passed = 0
    if track == "orientation":
        exams = [models.UsersBootcampsEx2]
        if models.BootcampData.objects.filter(pk=course_id, exam1=1).exists():
            exams.insert(0, models.UsersBootcampsEx1)
        for exam_model in exams:
            exam = exam_model.objects.filter(user_id=user_id, bootcamp_id=course_id).order_by("pk").first()
            if exam:
                exam_total += 1
                exam_passed += bool(exam.success)
    elif total:
        final = models.UsersProgramsEx2.objects.filter(user_id=user_id, program_id=course_id).order_by("pk").first()
        exam_total = 1
        exam_passed = int(bool(final and final.success))
    else:
        success = reviewed = 0

    snapshot = models.UsersProgress.objects.select_for_update().filter(user_id=user_id).order_by("pk").first()
    if snapshot is None:
        snapshot = models.UsersProgress(user_id=user_id, created_at=now)
    detail = read_json(snapshot.progress_detail, dict)
    detail.update({
        f"{track}_total_sessions": total,
        f"{track}_success_sessions": success,
        f"{track}_review_sessions": reviewed,
        f"{track}_percentage": (success + exam_passed) * 100 / (total + exam_total) if total + exam_total else 0,
    })
    snapshot.progress_detail = json.dumps(detail)
    setattr(snapshot, field, course_id)
    snapshot.updated_at = now
    if snapshot.pk:
        snapshot.save(update_fields=("progress_detail", field, "updated_at"))
    else:
        snapshot.save()


def refresh_onboarding_progress(user_id, program_id, brand_id, now):
    checklists = onboarding_programs(program_id, brand_id)
    active = models.OnboardingChecklistSessions.objects.filter(active=1, deleted=0)
    links = set(models.AssignOnboardingSessions.objects.filter(
        program_id__in=checklists.values("pk"), session_id__in=active.values("pk"),
    ).values_list("program_id", "session_id"))
    completed = set(models.UsersOnboardingSessionsState.objects.filter(
        user_id=user_id, program_id__in=checklists.values("pk"), success=1,
    ).values_list("program_id", "session_id"))
    total, success = len(links), len(links & completed)
    snapshot = models.UsersProgress.objects.select_for_update().filter(user_id=user_id).order_by("pk").first()
    if snapshot is None:
        snapshot = models.UsersProgress(user_id=user_id, created_at=now)
    detail = read_json(snapshot.progress_detail, dict)
    detail.update(onboarding_total_sessions=total, onboarding_success_sessions=success,
                  onboarding_percentage=success * 100 / total if total else 0)
    snapshot.progress_detail = json.dumps(detail)
    snapshot.updated_at = now
    if snapshot.pk:
        snapshot.save(update_fields=("progress_detail", "updated_at"))
    else:
        snapshot.save()


def refresh_session_progress(user_id, track, session, bootcamp_id, program_id, now):
    if track == "onboarding":
        refresh_onboarding_progress(user_id, program_id, session["brand_id"], now)
    elif track in {"advance", "accreditation"}:
        models.UsersProgressCron.objects.create(
            user_id=user_id, program_id=program_id, bootcamp_id=bootcamp_id,
            location_id=session["location_id"], status=0,
            type="ADVANCED" if track == "advance" else "ACCREDITATION",
            accreditation_id=session["program_id"] if track == "accreditation" else None, created_at=now,
        )
    else:
        refresh_progress(user_id, track, bootcamp_id, program_id, now)


def new_session_state(track, user_id, session, now):
    _, _, model, field, _ = TRACKS[track]
    dates = {"created": now, "status": 0} if track == "advance" else {
        "start_date": int(now.timestamp()), "userstamp": "0", "userstampr": "0",
    }
    return model(
        user_id=user_id, session_id=session["key"], attempts=0, by_app=0,
        **{field: session["program_id"]}, **dates,
    )


def record_exam(user_id, track, session, bootcamp_id, program_id, passed, score, now):
    _, _, _, field, _ = TRACKS[track]
    course_id = session["program_id"]
    query = EXAMS[track][session["key"]].objects.filter(user_id=user_id, **{field: course_id})
    state = query.order_by("-pk").first()
    if state and state.success:
        return {"passed": True, "score": state.score, "wrong": []}
    if state is None:
        state = EXAMS[track][session["key"]](user_id=user_id, attempts=0, reviewd=0, **{field: course_id})
    state.attempts += 1
    state.success = int(passed)
    state.pending = int(not passed)
    state.score = score
    state.date = int(now.timestamp())
    if passed:
        state.reviewd = 1
    state.save()
    if passed:
        if session["key"] == "ex2":
            enrollment = models.UsersBootcamps if track == "orientation" else models.UsersProgramsState
            updated = enrollment.objects.filter(user_id=user_id, **{field: course_id}).update(
                success=1, end_date=int(now.timestamp()),
            )
            if not updated and track == "orientation":
                enrollment.objects.create(
                    user_id=user_id, bootcamp_id=course_id, success=1,
                    start_date=int(now.timestamp()), end_date=int(now.timestamp()),
                )
        refresh_progress(user_id, track, bootcamp_id, program_id, now)
    return None


def score_quiz(request, definition, identity, *, show_correct=False):
    pool, limit, passing = definition
    try:
        signed_identity, ids, deadline = signing.loads(request.POST["token"], salt=QUIZ_SALT, max_age=86400)
    except (signing.BadSignature, KeyError, ValueError):
        return None
    required = {key for key, question in pool.items() if question.get("video_response")}
    expected_count = min(len(pool), max(limit, len(required) + 1))
    if signed_identity != identity or len(ids) != expected_count or not required <= set(ids) <= pool.keys():
        return None
    if deadline is not None and time.time() >= deadline:
        raise QuizExpired

    points = 0
    wrong = []
    uploads = []
    answers = {}
    for question_id in ids:
        question = pool[question_id]
        if question.get("video_response"):
            upload = request.FILES.get(f"question-{question_id}")
            uploads.append((question_id, upload, video_answer_extension(upload)))
            continue
        if question.get("written"):
            answer = request.POST.get(f"question-{question_id}", "").strip()
            if not answer or len(answer) > 500:
                return None
            answers[question_id] = [answer]
            if written_answer_matches(question["expected"], answer):
                points += 1
            else:
                wrong.append({
                    "question": question["text"], "selected": [answer],
                    "correct": [question["expected"]] if show_correct else [],
                })
            continue
        selected = set(request.POST.getlist(f"question-{question_id}"))
        if not selected or not selected <= {choice["id"] for choice in question["choices"]}:
            return None
        answers[question_id] = sorted(selected)
        if selected == question["correct"]:
            points += 1
        else:
            wrong.append({
                "question": question["text"],
                "selected": [choice["text"] for choice in question["choices"] if choice["id"] in selected],
                "correct": [choice["text"] for choice in question["choices"] if choice["id"] in question["correct"]]
                if show_correct else [],
            })
    scored_count = len(ids) - len(uploads)
    score = math.ceil(points * 100 / scored_count) if scored_count else 100
    passed = points * 100 >= passing * scored_count
    return {"passed": passed, "score": score, "wrong": wrong}, uploads, answers


def grade_quiz(request, definition, identity, track, session, location_id, bootcamp_id, program_id, *, learner_id=None):
    verification = learner_id is not None
    graded = score_quiz(request, definition, identity, show_correct=bool(
        getattr(session.get("content"), "show_answers_on_fail", 0),
    ))
    if graded is None:
        return None
    result, uploads, _ = graded
    passed, score, wrong = result["passed"], result["score"], result["wrong"]
    _, _, state_model, program_field, _ = TRACKS[track]
    user_id = learner_id if verification else request.user.pk
    now = timezone.now()
    with ExitStack() as cleanup:
        with transaction.atomic():
            models.Users.objects.select_for_update().only("pk").get(pk=user_id)
            if session["key"] in EXAMS.get(track, {}):
                existing = record_exam(request.user.pk, track, session, bootcamp_id, program_id, passed, score, now)
                return existing or {"passed": passed, "score": score, "wrong": wrong}
            state = state_model.objects.filter(user_id=user_id, session_id=session["key"], **{
                program_field: session["program_id"],
            }).order_by("-pk").first()
            if verification and (not state or state.success != 1 or state.flagit == 2 or state.reviewd not in (1, 2)):
                return None
            if state and state.success == 1 and state.flagit != 2 and (not verification or state.reviewd == 2):
                return {"passed": True, "score": state.score, "wrong": []}
            if state is None:
                state = new_session_state(track, user_id, session, now)
                state.success = state.score = state.reviewd = state.flagit = state.retake = state.flagtime = 0
            state.attempts += 1
            state.pending = int(not passed)
            if passed:
                state.success = 1
                if track == "advance":
                    state.status = 1
                state.score = score
                state.end_date = int(now.timestamp())
                state.reviewd = 2 if track == "onboarding" else 1
                if track == "onboarding":
                    state.verification_date = int(now.timestamp())
                    if verification:
                        state.verify_by = request.user.pk
                state.flagit = state.retake = state.flagtime = 0
            state.save()
            history = models.SessionQuizHistory.objects.create(
                user_id=user_id, session_id=session["key"],
                program_id=session["program_id"] if track not in {"orientation", "accreditation"} else None,
                session_type=track, quiz_type="regular" if verification else "normal", score=score,
                status="completed" if passed else "failed", created=timezone.localdate(),
            )
            for question_id, upload, extension in uploads:
                try:
                    filename = default_storage.save(f"space_quiz_{uuid4().hex}{extension}", upload)
                except (BotoCoreError, ClientError, OSError) as error:
                    raise QuizVideoError("Could not save the video response. Try again.") from error
                cleanup.callback(default_storage.delete, filename)
                models.UsersQuestionAnswers.objects.create(
                    session_quiz_id=history.pk, question_id=question_id, answer_id="", answer_video=filename,
                )
            if passed:
                refresh_session_progress(user_id, track, session, bootcamp_id, program_id, now)
                if track not in {"advance", "accreditation"}:
                    models.UsersProgressCron.objects.create(
                        user_id=user_id, program_id=program_id, bootcamp_id=bootcamp_id,
                        location_id=location_id, status=0, type=track.upper(), created_at=now,
                    )
        cleanup.pop_all()
    return {"passed": passed, "score": score, "wrong": wrong}
