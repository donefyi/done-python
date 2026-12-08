"""Live verification for orientation and induction sessions."""

from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO

from django.core import signing
from django.db import transaction
from django.utils import timezone
from qrcode import QRCode, constants
from qrcode.image.svg import SvgPathFillImage

from legacydb import models

from .academy_quiz import TRACKS, new_session_state, refresh_session_progress


SALT = "academy-live-verification"
REVIEWERS = {7, 9, 10, 13}
HR_ADMIN = {7, 13}
ACCOUNT_ADMIN = 13


def may_verify(reviewer, learner):
    if (
        reviewer.user_type not in REVIEWERS
        or (reviewer.pk == learner.pk and reviewer.user_type != ACCOUNT_ADMIN)
        or not reviewer.account_id or reviewer.account_id != learner.account_id
    ):
        return False
    if learner.user_type in {6, 8, 12}:
        return reviewer.user_type in HR_ADMIN or bool(learner.dep_id and reviewer.dep_id == learner.dep_id)
    if learner.user_type == 9:
        return reviewer.user_type in HR_ADMIN or reviewer.user_type == 10
    return learner.user_type in {7, 10, 13} and reviewer.user_type in HR_ADMIN


def verification_token(user_id, location_key, track, session):
    return signing.dumps([user_id, location_key, track, session["program_id"], session["key"]], salt=SALT)


def verification_qr(url):
    qr = QRCode(error_correction=constants.ERROR_CORRECT_H, image_factory=SvgPathFillImage)
    qr.add_data(url)
    image = BytesIO()
    qr.make_image().save(image)
    return image.getvalue()


def session_state(user_id, track, session):
    _, _, model, field, _ = TRACKS[track]
    return model.objects.filter(user_id=user_id, session_id=session["key"], **{
        field: session["program_id"],
    }).order_by("-pk")


@transaction.atomic
def complete_live_session(user_id, track, session, learning, *, self_completion=False):
    models.Users.objects.select_for_update().only("pk").get(pk=user_id)
    query = session_state(user_id, track, session)
    state = query.first()
    if state and state.success == 1 and state.flagit != 2:
        return
    now = timezone.now()
    if state is None:
        state = new_session_state(track, user_id, session, now)
    state.success = 1
    if track == "advance":
        state.status = 1
    state.end_date = int(now.timestamp())
    state.reviewd = 2 if self_completion else 1
    state.score = 100
    state.pending = state.flagtime = state.flagit = state.retake = 0
    state.verify_by = state.verification_date = None
    state.save()
    refresh_session_progress(user_id, track, session, learning["orientation"]["id"], learning["program"]["id"], now)


def verification_questions(track, session):
    if track == "accreditation":
        return []
    return list(models.LiveVerificationQuestion.objects.filter(
        session_id=session["key"], type=track,
    ).order_by("pk"))


@transaction.atomic
def record_verification(reviewer, learner, track, session, learning, questions, ratings, responses):
    models.Users.objects.select_for_update().only("pk").get(pk=learner.pk)
    state = session_state(learner.pk, track, session).first()
    if state is None or state.success != 1 or state.reviewd != 1 or state.flagit == 2:
        return None
    total = sum(question.rating for question in questions)
    percentage = (Decimal(sum(ratings)) * 100 / total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if total else Decimal(100)
    score = int(percentage.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    passing_grade = models.LiveVerificationPassGrade.objects.filter(
        session_id=session["key"], type=track,
    ).order_by("pk").values_list("grade", flat=True).first()
    if total and passing_grade is None:
        return None
    passed = percentage >= passing_grade if total else True
    now = timezone.now()
    if track != "accreditation":
        history = models.LiveVerificationHistory.objects.create(
            user_id=learner.pk, session_id=session["key"], type=track,
            status="Completed" if passed else "Failed", score=score, date=now,
        )
        models.LiveVerificationUserAnswers.objects.bulk_create([
            models.LiveVerificationUserAnswers(
                question_id=question.pk, verification_id=history.pk, actual=response, rating=rating,
            ) for question, rating, response in zip(questions, ratings, responses)
        ])
    state.reviewd = 2 if passed else 1
    state.verify_by = reviewer.pk
    state.verification_date = int(now.timestamp())
    state.save(update_fields=("reviewd", "verify_by", "verification_date"))
    refresh_session_progress(learner.pk, track, session, learning["orientation"]["id"], learning["program"]["id"], now)
    return {"passed": passed, "score": score}
