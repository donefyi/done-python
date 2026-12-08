"""Employee Handbook documents, assignment checks and CI acceptance records."""

from urllib.parse import urlencode

from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from legacydb import models

from .academy_url_ids import encode_id


SCOPE = "handbook"
ACCEPTANCE = {
    "understood": "I have read and understood the handbook.",
    "agree": "I agree to follow the policies in the handbook.",
    "aware": "I understand my responsibilities under these policies.",
    "question": "I had the opportunity to ask questions.",
    "property": "I understand my responsibilities for company property.",
}


def handbook_url(**params):
    encoded = {key: encode_id(key, value, SCOPE) if key in {"file", "page"} else value for key, value in params.items()}
    url = reverse("done_ui_handbook")
    return f"{url}?{urlencode(encoded)}" if encoded else url


def assigned_files(handbook, user, franchise_unlocked=False):
    documents = models.CompanyHandbookFiles.objects.filter(handbook_id=handbook.pk)
    programs = models.UsersProgramsState.objects.filter(user_id=user.pk).values("program_id")
    direct = models.CompanyHandbookFilesAssignUser.objects.filter(user_id=user.pk, status=1).values("file_id")
    by_program = models.CompanyHandbookFilesAssignProgram.objects.filter(program_id__in=programs, status=1).values("file_id")
    eligible = Q(assign_type=3, pk__in=direct) | Q(assign_type=2, pk__in=by_program)
    if user.dep_id:
        by_department = models.CompanyHandbookFilesAssignDepartment.objects.filter(dep_id=user.dep_id, status=1).values("file_id")
        eligible |= Q(assign_type=1, pk__in=by_department)
    types = ("handbook", "franchise") if franchise_unlocked else ("handbook",)
    return documents.filter(Q(type__in=types) | (Q(type="document") & eligible)).order_by("pk")


@transaction.atomic
def record_acceptance(user_id, document, answers):
    models.Users.objects.select_for_update().only("pk").get(pk=user_id)
    accepted = document.type == "document" or all(answers.values())
    status = models.UsersHandbookStatus.objects.filter(user_id=user_id, handbook_file_id=document.pk)
    if not status.update(status=int(accepted), accepted_at=timezone.now() if accepted else None):
        models.UsersHandbookStatus.objects.create(
            user_id=user_id, handbook_file_id=document.pk, status=int(accepted),
            accepted_at=timezone.now() if accepted else None,
        )
    responses = models.HandbookReadAcceptStatus.objects.filter(user_id=user_id, file_id=document.pk)
    if not responses.update(**answers):
        models.HandbookReadAcceptStatus.objects.create(user_id=user_id, file_id=document.pk, **answers)
    return accepted
