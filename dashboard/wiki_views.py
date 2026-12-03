import logging
from pathlib import Path
from uuid import uuid4

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Max
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from legacydb.models import Wiki, WikiDescription, WikiType

logger = logging.getLogger(__name__)


class WikiArticleForm(forms.Form):
    category = forms.ModelChoiceField(queryset=WikiType.objects.all())
    title = forms.CharField(max_length=250)
    credit = forms.CharField(max_length=250, required=False)
    display_logo = forms.BooleanField(required=False)
    image = forms.ImageField(required=False)
    pdf = forms.FileField(required=False)
    video = forms.FileField(required=False)


class WikiSectionForm(forms.Form):
    description = forms.CharField(max_length=50000, required=False)
    audio = forms.FileField(required=False)
    video = forms.FileField(required=False)


FILE_RULES = {
    'image': (4, {'.jpg', '.jpeg', '.png', '.gif', '.webp'}),
    'pdf': (20, {'.pdf'}),
    'audio': (25, {'.webm', '.ogg', '.mp4', '.m4a', '.mp3', '.wav'}),
    'video': (100, {'.mp4', '.webm', '.mov'}),
}


def check_upload(kind, upload):
    limit, extensions = FILE_RULES[kind]
    if Path(upload.name).suffix.lower() not in extensions or upload.size > limit * 1024 * 1024:
        raise ValueError(f'Choose a supported {kind} file no larger than {limit} MB.')
    if kind == 'pdf' and upload.read(5) != b'%PDF-':
        raise ValueError('Choose a valid PDF file.')
    upload.seek(0)


def save_upload(upload, saved):
    if not upload:
        return None
    name = default_storage.save(f'wiki/{uuid4().hex}{Path(upload.name).suffix.lower()}', upload)
    saved.append(name)
    return name


def categories():
    return WikiType.objects.order_by(F('rank').asc(nulls_last=True), 'pk')


def error(message, status=400):
    return JsonResponse({'error': message}, status=status)


@login_required(login_url='superadmin_login')
@require_http_methods(['GET', 'POST'])
def wiki_categories(request):
    if request.user.user_type != 0:
        return error('Permission denied.', 403)
    if request.method == 'GET':
        return JsonResponse({'categories': list(categories().values('id', 'title', 'created_at'))})

    operation = request.POST.get('operation')
    title = request.POST.get('title', '').strip()
    if operation in ('create', 'edit') and not 1 <= len(title) <= 250:
        return error('Enter a category title of up to 250 characters.')

    with transaction.atomic():
        rows = list(categories().select_for_update())
        if operation == 'create':
            last_rank = max((row.rank or 0 for row in rows), default=0)
            WikiType.objects.create(title=title, rank=last_rank + 1, created_at=timezone.now())
        else:
            category = next((row for row in rows if str(row.pk) == request.POST.get('id')), None)
            if category is None:
                return error('Category no longer exists.', 404)
            if operation == 'edit':
                category.title = title
                category.save(update_fields=['title'])
            elif operation == 'delete':
                if Wiki.objects.filter(type=category.pk).exists():
                    return error('Move the articles out of this category before deleting it.', 409)
                category.delete()
            elif operation in ('up', 'down'):
                index = rows.index(category)
                neighbor = index - 1 if operation == 'up' else index + 1
                if 0 <= neighbor < len(rows):
                    rows[index], rows[neighbor] = rows[neighbor], rows[index]
                    for rank, row in enumerate(rows, 1):
                        row.rank = rank
                    WikiType.objects.bulk_update(rows, ['rank'])
            else:
                return error('Invalid category action.')
    return JsonResponse({'categories': list(categories().values('id', 'title', 'created_at'))})


@login_required(login_url='superadmin_login')
@require_http_methods(['POST'])
def create_wiki(request):
    if request.user.user_type != 0:
        return error('Permission denied.', 403)
    form = WikiArticleForm(request.POST, request.FILES)
    if not form.is_valid():
        return error(' '.join(message for errors in form.errors.values() for message in errors))

    section_ids = request.POST.getlist('section')
    if len(section_ids) > 20 or len(set(section_ids)) != len(section_ids) or any(
        not index.isascii() or not index.isdecimal() or len(index) > 4 for index in section_ids
    ):
        return error('Use up to 20 description sections.')
    sections = []
    for index in section_ids:
        section = WikiSectionForm(request.POST, request.FILES, prefix=f'section-{index}')
        if not section.is_valid():
            return error('Check the description and media in each section.')
        if any(section.cleaned_data.values()):
            sections.append(section.cleaned_data)

    data = form.cleaned_data
    try:
        for group in [data, *sections]:
            for kind in FILE_RULES:
                if group.get(kind):
                    check_upload(kind, group[kind])
    except ValueError as exc:
        return error(str(exc))

    saved = []
    try:
        image = save_upload(data['image'], saved)
        pdf = save_upload(data['pdf'], saved)
        video = save_upload(data['video'], saved)
        descriptions = [
            WikiDescription(description=row['description'], rank=rank,
                            audio=save_upload(row['audio'], saved), video=save_upload(row['video'], saved))
            for rank, row in enumerate(sections, 1)
        ]
        with transaction.atomic():
            category = WikiType.objects.select_for_update().get(pk=data['category'].pk)
            rank = Wiki.objects.filter(type=category.pk).aggregate(highest=Max('rank'))['highest'] or 0
            article = Wiki.objects.create(
                user_id=request.user.pk, title=data['title'], type=category.pk,
                description=sections[0]['description'] if sections else '',
                created_by=data['credit'] or request.user.get_username(),
                status=1, active=1, approval='PENDING', is_logo=int(data['display_logo']),
                image=image, pdf_file=pdf, video=video, created_at=timezone.now(), rank=rank + 1,
            )
            for row in descriptions:
                row.wiki_id = article.pk
            WikiDescription.objects.bulk_create(descriptions)
    except Exception:
        logger.exception('Wiki article could not be saved.')
        for name in saved:
            try:
                default_storage.delete(name)
            except Exception:
                logger.exception('Wiki upload cleanup failed.')
        return error('Could not save the article. Please try again.', 500)
    return JsonResponse({'id': article.pk, 'message': 'Article saved for approval.'}, status=201)


@login_required(login_url='superadmin_login')
@require_GET
def wiki_articles(request):
    if request.user.user_type != 0:
        return error('Permission denied.', 403)

    articles = Wiki.objects.order_by('-created_at', '-pk')
    title = request.GET.get('q', '').strip()[:250]
    category_id = request.GET.get('category', '')
    approval = request.GET.get('approval', '')
    if title:
        articles = articles.filter(title__icontains=title)
    if category_id:
        if not category_id.isascii() or not category_id.isdecimal() or len(category_id) > 10:
            return error('Invalid category.')
        articles = articles.filter(type=int(category_id))
    if approval:
        if approval not in ('PENDING', 'ACCEPTED', 'REJECTED'):
            return error('Invalid approval status.')
        articles = articles.filter(approval=approval)

    page = Paginator(
        articles.values('id', 'title', 'type', 'created_by', 'approval', 'created_at', 'active'),
        25,
    ).get_page(request.GET.get('page'))
    return JsonResponse({
        'articles': list(page.object_list),
        'categories': list(categories().values('id', 'title')),
        'page': page.number,
        'pages': page.paginator.num_pages,
        'total': page.paginator.count,
    })
