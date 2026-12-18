"""The academy feed backed by CodeIgniter's post and comment tables."""

import json
from collections import defaultdict
from html import unescape
from urllib.parse import urlencode
from uuid import uuid4

from PIL import Image, UnidentifiedImageError
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from legacydb import models

from .academy_dashboard import read_json
from .academy_menu import menu_url
from .academy_orientation import media_url, video_url, youtube_video_id
from .academy_birthday import card_style, preview_media
from .academy_quiz import QuizVideoError, video_answer_extension
from .academy_url_ids import decode_id, encode_id


LABELS = {"news": "News", "dm": "Direct message", "photo": "Photo", "video": "Video",
          "session": "Session", "product": "Product", "birthday": "Birthday", "certificate": "Certified", "post": "Update"}
REACTIONS = ("👍", "❤️", "🎉", "👏", "😂", "🙏")
SCOPE = "feed"


def feed_url(**params):
    url = reverse("done_ui_feed")
    encoded = {key: encode_id(key, value, SCOPE) if key in {"post", "before"} else value for key, value in params.items()}
    return f"{url}?{urlencode(encoded)}" if encoded else url


def audience(user, brand, location):
    return {
        "users": user.pk, "brand": brand["id"], "location": location["id"],
        "country": location.get("country_id"), "department": user.dep_id,
    }


def visible(post, scope):
    if post.user_id == scope["users"]:
        return True
    try:
        target = json.loads(post.assign_detail) if post.assign_detail else {}
    except (TypeError, ValueError):
        return False
    return isinstance(target, dict) and all(
        not values or (key in scope and scope[key] is not None and isinstance(values, list)
                       and str(scope[key]) in {str(value) for value in values})
        for key, values in target.items()
    )


def post_kind(post, meta):
    kind = post.type if post.type != "post" else meta.get("type")
    if kind == "dm" and meta.get("caption") == "Commendation":
        return "commendation"
    return kind if isinstance(kind, str) and kind in LABELS else "post"


def names_for(ids):
    return {user.pk: " ".join(filter(None, (user.first_name, user.last_name))) or user.username
            for user in models.Users.objects.filter(pk__in=ids).only("first_name", "last_name", "username")}


def recipients_for(user, location_ids):
    location_users = models.UserLocations.objects.filter(location_id__in=location_ids).values("user_id")
    return models.Users.objects.filter(
        account_id=user.account_id, pk__in=location_users, active=1,
    ).exclude(pk=user.pk).order_by("first_name", "last_name", "pk")


def shareable_products(brand_id, location_id):
    menus = models.RestMenu.objects.filter(brand_id=brand_id, location_id=location_id, archived=0)
    sections = dict(models.MenuSections.objects.filter(menu_id__in=menus.values("pk"), archived=0).values_list("pk", "menu_id"))
    assignments = list(models.MenuItemAssign.objects.filter(section_id__in=sections).order_by("rank", "pk"))
    items = models.RestMenuItems.objects.filter(archived=0).in_bulk({row.menu_item_id for row in assignments})
    return {str(row.menu_item_id): {
        "title": items[row.menu_item_id].item_name,
        "url": menu_url(menu=sections[row.section_id], section=row.section_id, item=row.menu_item_id),
    } for row in assignments if row.menu_item_id in items}


def audience_options(user, choices):
    locations = {location["id"]: location["name"] for _, location in choices.values()}
    brands = {brand["id"]: brand["brand_name"] for brand, _ in choices.values()}
    countries = {location.get("country_id") for _, location in choices.values()} - {None, 0}
    departments = models.BrandDepartments.objects.filter(
        account_id=user.account_id, location_id__in=locations, brand_id__in=brands, active=1, deleted=0,
    ).order_by("dep_name", "pk")
    people = dict(recipients_for(user, locations).values_list("pk", "dep_id"))
    memberships = defaultdict(set)
    for person, location in models.UserLocations.objects.filter(
        user_id__in=people, location_id__in=locations,
    ).values_list("user_id", "location_id"):
        memberships[location].add(person)
    options = {
        "brand": brands,
        "country": dict(models.Country.objects.filter(pk__in=countries).values_list("pk", "name")),
        "location": locations,
        "department": {entry.pk: entry.dep_name for entry in departments},
        "users": names_for(people),
    }
    departments_by_location = defaultdict(list)
    for department in departments:
        departments_by_location[department.brand_id, department.location_id].append(department.pk)
    paths = []
    for brand, location in choices.values():
        branch = {"brand": brand["id"], "country": location.get("country_id"), "location": location["id"]}
        people_here = memberships[location["id"]]
        paths.append({**branch, "users": people_here})
        for department in departments_by_location[brand["id"], location["id"]]:
            paths.append({**branch, "department": department,
                          "users": {person for person in people_here if people[person] == department}})
    return options, paths


def post_audience(request, scope, choices, kind):
    if kind == "session":
        choices = {key: pair for key, pair in choices.items()
                   if (pair[0]["id"], pair[1]["id"]) == (scope["brand"], scope["location"])}
    options, paths = audience_options(request.user, choices)
    selected = {}
    for field, available in options.items():
        try:
            values = {decode_id(field, value, SCOPE) for value in request.POST.getlist(field) if value}
        except Http404:
            return None
        if not values <= {str(key) for key in available}:
            return None
        if values:
            selected[field] = sorted(map(int, values))
    filters = {key: values for key, values in selected.items() if key != "users"}
    if not selected:
        filters = {"brand": [scope["brand"]], "location": [scope["location"]]}
    matching = [branch for branch in paths if all(branch.get(key) in values for key, values in filters.items())]
    users = set(selected.get("users", []))
    if users:
        matching = [branch for branch in matching if users & branch["users"]]
    if not matching or (kind == "dm" and not users):
        return None
    if not users.issubset(set().union(*(branch["users"] for branch in matching))):
        return None
    selected["location"] = sorted({branch["location"] for branch in matching})
    selected["brand"] = sorted({branch["brand"] for branch in matching})
    if models.FeedSettings.objects.filter(location_id__in=selected["location"], user_type_id=request.user.user_type).exclude(status="on").exists():
        return None
    return selected


def create_post(request, scope, sessions, products, choices):
    kind = request.POST.get("kind")
    text = request.POST.get("text", "").strip()
    if kind not in {"news", "dm", "photo", "video", "session"} or len(text) > 5000 or (kind in {"news", "dm"} and not text):
        return HttpResponseBadRequest("Choose a post type and enter a valid update.")
    target = post_audience(request, scope, choices, kind)
    if target is None:
        return HttpResponseBadRequest("Select an available audience. Direct messages require at least one recipient.")
    meta = {"type": kind, "text": text, "caption": text if kind in {"photo", "video", "session"} else "",
            "like": int("like" in request.POST), "comment": int("comment" in request.POST)}
    content_id = None
    post_type = "post"
    if kind == "video":
        video = request.POST.get("video", "").strip()
        upload = request.FILES.get("video_file")
        if upload:
            try:
                extension = video_answer_extension(upload)
            except QuizVideoError:
                return HttpResponseBadRequest("Choose an MP4, MOV, or WebM video up to 50 MB.")
            video = default_storage.save(f"feed_{uuid4().hex}{extension}", upload)
        elif len(video) > 2000 or not video.startswith("https://") or not video_url(video):
            return HttpResponseBadRequest("Upload a video or enter a valid HTTPS link.")
        meta["video"] = video
    elif kind == "session":
        post_type = request.POST.get("reference_type")
        if post_type not in {"session", "product"}:
            return HttpResponseBadRequest("Choose Session or Product.")
        try:
            session = decode_id(post_type, request.POST.get(post_type), SCOPE)
        except Http404:
            session = None
        if session not in (sessions if post_type == "session" else products):
            return HttpResponseBadRequest("Choose an available session or product.")
        content_id = int(session)
    elif kind == "photo":
        photo = request.FILES.get("photo")
        if not photo or photo.size > 10 * 1024 * 1024:
            return HttpResponseBadRequest("Choose an image under 10 MB.")
        try:
            with Image.open(photo) as image:
                extension = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}.get(image.format)
                image.verify()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError):
            return HttpResponseBadRequest("Choose a valid PNG, JPEG, or WebP image.")
        if not extension:
            return HttpResponseBadRequest("Choose a PNG, JPEG, or WebP image.")
        photo.seek(0)
        meta["image"] = default_storage.save(f"feed_{uuid4().hex}.{extension}", photo)
    models.Posts.objects.create(user_id=request.user.pk, account_id=request.user.account_id, deleted=0,
                                type=post_type, content_id=content_id,
                                meta=json.dumps(meta, ensure_ascii=False), assign_detail=json.dumps(target),
                                created_at=timezone.now())
    return redirect(feed_url())


def feed_page(account_id, scope, before, post_id, tab, sessions, products=None):
    query = models.Posts.objects.filter(account_id=account_id, deleted=0).order_by("-pk")
    if post_id is not None:
        query = query.filter(pk=post_id)
    elif before is not None:
        query = query.filter(pk__lt=before)
    if tab == "celebrations":
        query = query.filter(type__in=("birthday", "certificate"))
    rows = []
    for post in query.iterator(chunk_size=100):
        if visible(post, scope):
            rows.append(post)
            if len(rows) == 11:
                break
    if post_id is not None and not rows:
        raise Http404
    ids = [post.pk for post in rows[:10]]
    comments = list(models.PostComments.objects.filter(post_id__in=ids).order_by("pk"))
    comment_reactions = dict(models.CommentReactions.objects.filter(
        comment_id__in=[comment.pk for comment in comments],
    ).values("comment_id").annotate(total=Count("pk")).values_list("comment_id", "total"))
    names = names_for({post.user_id for post in rows} | {comment.user_id for comment in comments})
    counts = defaultdict(int)
    for record in models.PostReactions.objects.filter(comment_id__in=ids).values("comment_id").annotate(total=Count("pk")):
        counts[record["comment_id"]] = record["total"]
    likes = defaultdict(int)
    for record in models.PostLikes.objects.filter(post_id__in=ids).values("post_id").annotate(total=Count("pk")):
        likes[record["post_id"]] = record["total"]
    my_likes = set(models.PostLikes.objects.filter(post_id__in=ids, user_id=scope["users"]).values_list("post_id", flat=True))
    by_post = defaultdict(list)
    replies = defaultdict(list)
    for comment in comments:
        author = names.get(comment.user_id, "Former team member")
        entry = {"author": author, "text": comment.comment,
                 "initials": "".join(word[0] for word in author.split()[:2]).upper(),
                 "token": encode_id("comment", comment.pk, SCOPE), "date": comment.created_at,
                 "reactions": comment_reactions.get(comment.pk, 0)}
        if comment.parent_id:
            replies[(comment.post_id, comment.parent_id)].append(entry)
        else:
            entry["replies"] = replies[(comment.post_id, comment.pk)]
            by_post[comment.post_id].append(entry)
    posts = []
    for post in rows[:10]:
        meta = read_json(post.meta, dict)
        kind = post_kind(post, meta)
        if kind == "product" and products is None:
            products = shareable_products(scope["brand"], scope["location"])
        author = names.get(post.user_id, "Former team member")
        video = video_url(meta.get("video")) if isinstance(meta.get("video"), str) else ""
        image = media_url(meta["image"]) if isinstance(meta.get("image"), str) else ""
        birthday = meta.get("birthday_card")
        birthday_style = card_style(birthday.get("background"), birthday.get("text_color"), birthday.get("font")) if isinstance(birthday, dict) else ""
        if birthday_style:
            video = preview_media(meta["video"]) if isinstance(meta.get("video"), str) else ""
            image = preview_media(meta["image"]) if isinstance(meta.get("image"), str) else ""
        text = meta.get("text") or meta.get("caption") or ""
        posts.append({
            "id": post.pk, "token": encode_id("post", post.pk, SCOPE), "url": feed_url(post=post.pk),
            "author": author, "initials": "".join(word[0] for word in author.split()[:2]).upper(),
            "date": post.created_at, "kind": kind, "label": "Commendation" if kind == "commendation" else LABELS.get(kind, "Update"),
            "text": strip_tags(unescape(text)) if isinstance(text, str) else "",
            "image": image, "video": video, "youtube": youtube_video_id(video), "birthday_style": birthday_style,
            "can_like": str(meta.get("like", 1)) == "1", "can_comment": str(meta.get("comment", 1)) == "1",
            "liked": post.pk in my_likes, "reactions": counts[post.pk] + likes[post.pk],
            "comments": by_post[post.pk], "own": post.user_id == scope["users"],
            "session": (products or {}).get(str(post.content_id)) if kind == "product" else
                       sessions.get(str(post.content_id)) if kind == "session" else None,
        })
    return posts, feed_url(before=ids[-1], tab=tab) if len(rows) > 10 else ""


@transaction.atomic
def interact(request, account_id, scope):
    post_id = decode_id("post", request.POST.get("post"), SCOPE)
    post = models.Posts.objects.select_for_update().filter(pk=post_id, account_id=account_id, deleted=0).first()
    if not post or not visible(post, scope):
        raise Http404
    user_id = scope["users"]
    action = request.POST.get("action")
    meta = read_json(post.meta, dict)
    text = request.POST.get("text", "").strip()
    if action in {"edit", "delete"}:
        if post.user_id != user_id:
            return HttpResponseForbidden("Only the author can change this post.")
        if action == "delete":
            post.deleted = 1
            post.save(update_fields=["deleted"])
            return redirect(feed_url())
        if not text or len(text) > 5000:
            return HttpResponseBadRequest("Enter an update of 5,000 characters or fewer.")
        post.meta = json.dumps({**meta, "text": text}, ensure_ascii=False)
        post.save(update_fields=["meta"])
    elif action in {"like", "react", "react-comment"} and str(meta.get("like", 1)) == "1":
        if action == "like":
            likes = models.PostLikes.objects.filter(post_id=post.pk, user_id=user_id)
            if likes.exists():
                likes.delete()
            else:
                models.PostLikes.objects.create(post_id=post.pk, user_id=user_id)
        else:
            reaction = request.POST.get("reaction")
            if reaction not in REACTIONS:
                return HttpResponseBadRequest("Choose a reaction.")
            model, target_id = models.PostReactions, post.pk
            if action == "react-comment":
                target_id = decode_id("comment", request.POST.get("comment_id"), SCOPE)
                if not models.PostComments.objects.filter(pk=target_id, post_id=post.pk).exists():
                    raise Http404
                model = models.CommentReactions
            model.objects.filter(comment_id=target_id, user_id=user_id).delete()
            model.objects.create(comment_id=target_id, user_id=user_id, reaction_type=reaction, created_at=timezone.now())
    elif action == "comment" and str(meta.get("comment", 1)) == "1":
        if not text or len(text) > 2000:
            return HttpResponseBadRequest("Enter a comment of 2,000 characters or fewer.")
        parent_id = decode_id("comment", request.POST.get("parent") or None, SCOPE)
        if parent_id and not models.PostComments.objects.filter(pk=parent_id, post_id=post.pk).filter(
            Q(parent_id=0) | Q(parent_id__isnull=True)
        ).exists():
            raise Http404
        models.PostComments.objects.create(post_id=post.pk, user_id=user_id, comment=text,
                                           parent_id=parent_id or 0, created_at=timezone.now())
    else:
        return HttpResponseForbidden("This action is unavailable.")
    return redirect(feed_url(post=post.pk) if request.POST.get("detail") else feed_url() + f"#feed-post-{encode_id('post', post.pk, SCOPE)}")
