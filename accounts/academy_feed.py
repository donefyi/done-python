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
from .academy_orientation import media_url, video_url, youtube_video_id
from .academy_url_ids import decode_id, encode_id


LABELS = {"news": "News", "dm": "Direct message", "photo": "Photo", "video": "Video",
          "session": "Session", "birthday": "Birthday", "certificate": "Certified", "post": "Update"}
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
    return kind if isinstance(kind, str) and kind in LABELS else "post"


def names_for(ids):
    return {user.pk: " ".join(filter(None, (user.first_name, user.last_name))) or user.username
            for user in models.Users.objects.filter(pk__in=ids).only("first_name", "last_name", "username")}


def recipients_for(user, location_id):
    location_users = models.UserLocations.objects.filter(location_id=location_id).values("user_id")
    return models.Users.objects.filter(
        account_id=user.account_id, pk__in=location_users, active=1,
    ).exclude(pk=user.pk).order_by("first_name", "last_name", "pk")


def create_post(request, scope, sessions):
    kind = request.POST.get("kind")
    text = request.POST.get("text", "").strip()
    if kind not in {"news", "dm", "photo", "video", "session"} or len(text) > 5000 or (kind in {"news", "dm"} and not text):
        return HttpResponseBadRequest("Choose a post type and enter a valid update.")
    target = {"brand": [scope["brand"]], "location": [scope["location"]]}
    meta = {"type": kind, "text": text, "like": int("like" in request.POST), "comment": int("comment" in request.POST)}
    content_id = None
    if kind == "dm":
        recipients = {decode_id("recipient", value, SCOPE) for value in request.POST.getlist("recipient") if value}
        if not recipients or recipients_for(request.user, scope["location"]).filter(pk__in=recipients).count() != len(recipients):
            return HttpResponseBadRequest("Select a recipient at this location.")
        target["users"] = sorted(map(int, recipients))
    elif kind == "video":
        video = request.POST.get("video", "").strip()
        if len(video) > 2000 or not video.startswith("https://") or not video_url(video):
            return HttpResponseBadRequest("Enter a valid HTTPS video link.")
        meta["video"] = video
    elif kind == "session":
        session = decode_id("session", request.POST.get("session"), SCOPE)
        if session not in sessions:
            raise Http404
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
                                type="session" if kind == "session" else "post", content_id=content_id,
                                meta=json.dumps(meta, ensure_ascii=False), assign_detail=json.dumps(target),
                                created_at=timezone.now())
    return redirect(feed_url())


def feed_page(account_id, scope, before, post_id, tab, sessions):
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
        entry = {"author": names.get(comment.user_id, "Former team member"), "text": comment.comment,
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
        author = names.get(post.user_id, "Former team member")
        video = video_url(meta.get("video")) if isinstance(meta.get("video"), str) else ""
        image = media_url(meta["image"]) if isinstance(meta.get("image"), str) else ""
        text = meta.get("text") or meta.get("caption") or ""
        posts.append({
            "id": post.pk, "token": encode_id("post", post.pk, SCOPE), "url": feed_url(post=post.pk),
            "author": author, "initials": "".join(word[0] for word in author.split()[:2]).upper(),
            "date": post.created_at, "kind": kind, "label": LABELS.get(kind, "Update"),
            "text": strip_tags(unescape(text)) if isinstance(text, str) else "",
            "image": image, "video": video, "youtube": youtube_video_id(video),
            "can_like": str(meta.get("like", 1)) == "1", "can_comment": str(meta.get("comment", 1)) == "1",
            "liked": post.pk in my_likes, "reactions": counts[post.pk] + likes[post.pk],
            "comments": by_post[post.pk], "own": post.user_id == scope["users"],
            "session": sessions.get(str(post.content_id)) if kind == "session" else None,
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
