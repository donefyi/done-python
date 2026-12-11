"""Published Academy Wiki articles from the shared CodeIgniter tables."""

import re
from html import unescape
from urllib.parse import unquote, urlencode, urlsplit

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce, Lower
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb.models import Users, Wiki, WikiComment, WikiDescription, WikiLikesdislikes, WikiType

from .academy_orientation import VIDEO_EXTENSIONS, media_url, video_url
from .academy_url_ids import decode_id, encode_id


def published(brand_id, location_id):
    return Wiki.objects.alias(approval_state=Lower("approval")).filter(
        Q(brand_id__isnull=True) | Q(brand_id__in=(0, brand_id)),
        Q(location_id__isnull=True) | Q(location_id__in=(0, location_id)),
        active=1, status=1,
        approval_state__in=("1", "yes", "approve", "approved", "accepted"),
    )


def plain_text(value):
    paragraphs = re.sub(r"<br\s*/?>|</(?:p|div|li|h[1-6])\s*>", "\n", value or "", flags=re.I)
    return unescape(strip_tags(paragraphs)).strip()


def article_url(article_id, filters=None):
    params = {**(filters or {}), "article": encode_id("article", article_id, "wiki")}
    return f'{reverse("done_ui_wiki")}?{urlencode(params)}'


def catalogue(articles, params):
    query = params.get("q", "").strip()[:200]
    category_id = params.get("category", "")
    categories = list(WikiType.objects.filter(pk__in=articles.values("type")).order_by("rank", "title", "pk"))
    names = {category.pk: plain_text(category.title) for category in categories}
    category = next((item for item in categories if str(item.pk) == category_id), None)
    updates_ids = [pk for pk, title in names.items() if title.casefold() in {
        "update", "updates", "academy updates", "platform updates", "what's new",
    }]
    filters = {}
    if query:
        filters["q"] = query
    if category:
        filters["category"] = category.pk
    results = articles
    updates = articles.filter(type__in=updates_ids).order_by("-created_at", "-pk")[:5]
    if category:
        results = results.filter(type=category.pk)
    elif not query:
        results = results.exclude(type__in=updates_ids)
    if query:
        sections = WikiDescription.objects.filter(description__icontains=query).values("wiki_id")
        category_matches = [pk for pk, name in names.items() if query.casefold() in name.casefold()]
        results = results.filter(
            Q(title__icontains=query) | Q(description__icontains=query)
            | Q(pk__in=sections) | Q(type__in=category_matches),
        )
    likes = WikiLikesdislikes.objects.filter(wiki_id=OuterRef("pk"), is_like=1).order_by().values("wiki_id")
    results = results.annotate(likes=Coalesce(Subquery(likes.annotate(total=Count("pk")).values("total")), 0))
    page = Paginator(results.order_by("-likes", "rank", "-created_at", "-pk"), 12).get_page(params.get("page"))

    def row(article, link_filters=None):
        return {
            "title": plain_text(article.title), "category": names.get(article.type, ""),
            "preview": plain_text(article.description), "date": article.created_at,
            "has_video": bool(article.video), "url": article_url(article.pk, link_filters),
        }

    if page.number > 1:
        filters["page"] = page.number
    return {
        "articles": [row(article, filters) for article in page],
        "updates": [row(article) for article in updates],
        "categories": [{"id": pk, "title": name} for pk, name in names.items()],
        "category_id": category.pk if category else None, "query": query,
        "page": page, "page_query": urlencode({key: value for key, value in filters.items() if key != "page"}),
    }


def get_article(articles, token):
    identifier = decode_id("article", token, "wiki")
    if not identifier or len(identifier) > 10:
        raise Http404
    return get_object_or_404(articles, pk=identifier)


def wiki_media_url(value, resolve=media_url):
    value = (value or "").strip()
    try:
        parsed = urlsplit(value)
    except ValueError:
        return ""

    # Legacy Wiki rows can store full Spaces and CDN URLs. Sign the object key
    # through the configured private storage, even if the saved URL has expired.
    endpoint = urlsplit(settings.AWS_S3_ENDPOINT_URL or "").hostname
    bucket = settings.AWS_STORAGE_BUCKET_NAME
    if not endpoint or not bucket:
        return resolve(value)
    cdn_endpoint = endpoint.replace(".digitaloceanspaces.com", ".cdn.digitaloceanspaces.com")
    host = parsed.hostname
    if host not in {endpoint, f"{bucket}.{endpoint}", f"{bucket}.{cdn_endpoint}"}:
        return resolve(value)
    if parsed.scheme not in ("", "http", "https") or parsed.username is not None:
        return ""

    path = parsed.path.removeprefix("/")
    if host == endpoint:
        stored_bucket, _, path = path.partition("/")
        if stored_bucket != bucket:
            return resolve(value)
    key = unquote(path)
    if not key or any(part in {"", ".", ".."} for part in key.split("/")) or re.search(r"[\\\x00-\x1f\x7f]", key):
        return ""
    return default_storage.url(key)


def article_content(article, user_id, location_id):
    def section(description, video="", audio=""):
        source = wiki_media_url(video, video_url)
        return {
            "text": plain_text(description), "video": source,
            "playable": bool(source and urlsplit(source).path.lower().endswith(VIDEO_EXTENSIONS)),
            "audio": wiki_media_url(audio),
        }

    sections = [section(article.description, article.video)]
    sections.extend(section(item.description, item.video, item.audio)
                    for item in WikiDescription.objects.filter(wiki_id=article.pk).order_by("rank", "pk"))
    comments = list(WikiComment.objects.filter(wiki_id=article.pk, location_id=location_id).order_by("created_at", "pk"))
    people = Users.objects.in_bulk({item.user_id for item in comments})
    for item in comments:
        person = people.get(item.user_id)
        item.author = " ".join(filter(None, (person.first_name, person.last_name))) if person else ""
    reactions = WikiLikesdislikes.objects.filter(wiki_id=article.pk)
    counts = {item["is_like"]: item["total"] for item in reactions.values("is_like").annotate(total=Count("pk"))}
    return {
        "title": plain_text(article.title), "date": article.created_at,
        "category": plain_text(WikiType.objects.filter(pk=article.type).values_list("title", flat=True).first()),
        "sections": sections, "pdf": wiki_media_url(article.pdf_file), "comments": comments,
        "likes": counts.get(1, 0), "dislikes": counts.get(0, 0),
        "reaction": reactions.filter(user_id=user_id).order_by("-pk").values_list("is_like", flat=True).first(),
    }


@transaction.atomic
def interact(articles, token, user_id, location_id, data):
    article = get_article(articles.select_for_update(), token)
    action = data.get("action")
    if action == "comment":
        message = data.get("message", "").strip()
        if not message or len(message) > 2000:
            raise ValueError("Enter a comment up to 2,000 characters.")
        WikiComment.objects.create(
            wiki_id=article.pk, user_id=user_id, location_id=location_id, message=message, created_at=timezone.now(),
        )
    elif action in {"like", "dislike"}:
        value = int(action == "like")
        reactions = WikiLikesdislikes.objects.filter(wiki_id=article.pk, user_id=user_id)
        existing = reactions.order_by("-pk").first()
        if existing is None:
            reactions.create(wiki_id=article.pk, user_id=user_id, is_like=value)
        elif existing.is_like == value:
            reactions.delete()
        else:
            reactions.exclude(pk=existing.pk).delete()
            existing.is_like = value
            existing.save(update_fields=["is_like"])
    else:
        raise ValueError("Unknown wiki action.")
    return article
