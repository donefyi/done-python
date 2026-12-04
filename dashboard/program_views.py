import logging
from collections import defaultdict

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Min
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from legacydb.models import (
    Accounts, AdvanceLinkedSessions, AdvanceProgData, AdvanceSessions,
    AssignByLocations, AssignSessionsByLocations, BootcampQuestionsAdv,
    BootcampQuestionsAnswersAdv, BrandsData, Country, LocationAssignBrands, Locations,
)


logger = logging.getLogger(__name__)


class ProgramCopyForm(forms.Form):
    account = forms.IntegerField(min_value=1)
    brand = forms.IntegerField(min_value=1)
    country = forms.IntegerField(min_value=1)
    location = forms.IntegerField(min_value=1)
    program = forms.IntegerField(min_value=1)


def source_programs():
    return AdvanceProgData.objects.filter(active=1, deleted=0, location_id__isnull=False)


def destination_accounts():
    return Accounts.objects.filter(delete_acc=0, status=1)


def destination_brands():
    return BrandsData.objects.filter(active=1, delete_brand=0, account_id__in=destination_accounts().values('pk'))


def destination_links():
    return LocationAssignBrands.objects.filter(
        brand_id__in=destination_brands().values('pk'),
        location_id__in=Locations.objects.filter(active=1).values('pk'),
    )


def fields_for_copy(record):
    return {field.attname: getattr(record, field.attname) for field in record._meta.concrete_fields if not field.primary_key}


def error(message, status=400):
    return JsonResponse({'error': message}, status=status)


@never_cache
@login_required(login_url='superadmin_login')
@require_GET
def program_list(request):
    if not getattr(request, 'dashboard_granted', False):
        return error('Permission denied.', 403)

    query = AdvanceProgData.objects.filter(
        deleted=0, brand_id__in=BrandsData.objects.filter(account_id__in=Accounts.objects.values('pk')).values('pk'),
    ).order_by('-pk')
    title = request.GET.get('q', '').strip()[:250]
    if title:
        query = query.filter(title__icontains=title)
    page = Paginator(query.values('id', 'title', 'brand_id', 'location_id', 'active'), 25).get_page(request.GET.get('page'))
    brands = {
        row['id']: row for row in BrandsData.objects.filter(pk__in={row['brand_id'] for row in page})
        .values('id', 'brand_name', 'account_id')
    }
    accounts = dict(Accounts.objects.filter(pk__in={row['account_id'] for row in brands.values()}).values_list('pk', 'company'))
    locations = dict(Locations.objects.filter(pk__in={row['location_id'] for row in page}).values_list('pk', 'name'))
    rows = []
    for row in page:
        brand = brands.get(row['brand_id'], {})
        rows.append({
            'id': row['id'], 'title': row['title'], 'active': row['active'] == 1,
            'brand': brand.get('brand_name'), 'account': accounts.get(brand.get('account_id')),
            'location': locations.get(row['location_id']),
        })
    return JsonResponse({'programs': rows, 'page': page.number, 'pages': page.paginator.num_pages, 'total': page.paginator.count})


@never_cache
@login_required(login_url='superadmin_login')
@require_GET
def program_options(request):
    if not getattr(request, 'dashboard_granted', False):
        return error('Permission denied.', 403)
    links = list(destination_links().values('brand_id', 'country_id', 'location_id'))
    return JsonResponse({
        'accounts': list(destination_accounts().order_by('company', 'pk').values('id', name=F('company'))),
        'brands': list(destination_brands().order_by('brand_name', 'pk').values('id', 'account_id', name=F('brand_name'))),
        'countries': list(Country.objects.filter(pk__in={row['country_id'] for row in links}).order_by('name', 'pk').values('id', 'name', 'brand_id')),
        'locations': list(Locations.objects.filter(pk__in={row['location_id'] for row in links}).order_by('name', 'pk').values('id', 'name')),
        'links': links,
        'sources': list(source_programs().values('title').annotate(id=Min('pk')).order_by('title')),
    })


def copy_program(source, destination):
    # The legacy quiz tables use MyISAM and need explicit cleanup on rollback.
    inserted_questions = []
    try:
        with transaction.atomic():
            now = timezone.now()
            program = AdvanceProgData.objects.create(**{
                **fields_for_copy(source), **destination, 'users': '', 'ausers': '',
                'uads': '', 'dep_id': '', 'is_corporate': 0,
            })
            AssignByLocations.objects.create(
                program_id=program.pk, location_id=destination['location_id'], type='advance_program', created_at=now,
            )
            links = list(AdvanceLinkedSessions.objects.filter(bootcamp_id=source.pk).order_by('rank', 'pk'))
            sessions = AdvanceSessions.objects.in_bulk({link.sess_id for link in links})
            if len(sessions) != len({link.sess_id for link in links}):
                raise ValueError('The source program has missing sessions. Repair its links before copying.')
            questions = defaultdict(list)
            for question in BootcampQuestionsAdv.objects.filter(session_id__in=sessions).order_by('pk'):
                questions[question.session_id].append(question)
            answers = defaultdict(list)
            question_ids = [question.pk for group in questions.values() for question in group]
            for answer in BootcampQuestionsAnswersAdv.objects.filter(question_id__in=question_ids, deleted=0).order_by('pk'):
                answers[answer.question_id].append(answer)

            for rank, link in enumerate(links, 1):
                session = AdvanceSessions.objects.create(**{
                    **fields_for_copy(sessions[link.sess_id]), **destination, 'is_corporate': 0,
                })
                AssignSessionsByLocations.objects.create(
                    session_id=session.pk, location_id=destination['location_id'], type='advance', created_at=now,
                )
                AdvanceLinkedSessions.objects.create(sess_id=session.pk, bootcamp_id=program.pk, rank=rank)
                for question in questions[link.sess_id]:
                    new_question = BootcampQuestionsAdv.objects.create(**{
                        **fields_for_copy(question), 'session_id': session.pk,
                    })
                    inserted_questions.append(new_question.pk)
                    BootcampQuestionsAnswersAdv.objects.bulk_create(
                        BootcampQuestionsAnswersAdv(**{**fields_for_copy(answer), 'question_id': new_question.pk})
                        for answer in answers[question.pk]
                    )
            return program.pk, len(links)
    except Exception:
        if inserted_questions:
            BootcampQuestionsAnswersAdv.objects.filter(question_id__in=inserted_questions).delete()
            BootcampQuestionsAdv.objects.filter(pk__in=inserted_questions).delete()
        raise


@login_required(login_url='superadmin_login')
@require_POST
def program_copy(request):
    if not getattr(request, 'dashboard_granted', False):
        return error('Permission denied.', 403)
    form = ProgramCopyForm(request.POST)
    if not form.is_valid():
        return error('Select an account, brand, country, location, and source program.')
    data = form.cleaned_data
    if not (
        destination_brands().filter(pk=data['brand'], account_id=data['account']).exists()
        and Country.objects.filter(pk=data['country'], brand_id=data['brand']).exists()
        and destination_links().filter(
            brand_id=data['brand'], country_id=data['country'], location_id=data['location'],
        ).exists()
    ):
        return error('Select an active location belonging to the chosen account, brand, and country.')
    source = source_programs().filter(pk=data['program']).first()
    if not source:
        return error('The source program is no longer available.', 404)
    try:
        program_id, sessions = copy_program(source, {
            'account_id': data['account'], 'brand_id': data['brand'], 'location_id': data['location'],
        })
    except ValueError as exc:
        return error(str(exc))
    except Exception:
        logger.exception('Could not copy advanced program %s', source.pk)
        return error('Could not copy the program. Please try again.', 500)
    return JsonResponse({'id': program_id, 'sessions': sessions, 'message': 'Program copied successfully.'}, status=201)


@login_required(login_url='superadmin_login')
@require_POST
def program_status(request, program_id):
    if not getattr(request, 'dashboard_granted', False):
        return error('Permission denied.', 403)
    status = request.POST.get('active')
    if status not in ('0', '1'):
        return error('Select an active or inactive status.')
    if not AdvanceProgData.objects.filter(pk=program_id, deleted=0).update(active=int(status)):
        return error('Program not found.', 404)
    return JsonResponse({'active': status == '1'})
