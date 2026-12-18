"""Product Central authoring using the same tables as learner menus."""

from collections import defaultdict
from html import escape
from urllib.parse import urlencode, urlsplit
from uuid import uuid4

from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, Max, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.urls import reverse

from legacydb import models

from . import academy_menu, academy_quiz
from .academy_departments_settings import department_programs, departments_at, numeric_id
from .academy_handbook_settings import validated_files
from .academy_home_labels import plain_text
from .academy_orientation import video_url, youtube_video_id
from .academy_orientation_sessions_settings import QUESTION_TYPES, validate_drafts
from .academy_template_settings import video_upload
from .academy_wiki import wiki_media_url


DETAIL_FIELDS = {
    "description": ("item_description", 6000), "overview": ("overview", 6000),
    "allergens": ("allergens", 6000), "timetop": ("timetop", 255), "tableware": ("tableware", 255),
    "can_add": ("can_add", 255), "can_remove": ("can_remove", 255), "serverwith": ("serverwith", 255),
    "servings_with": ("servings_with", 255), "others": ("others", 6000),
    "yamount": ("yamount", 255), "yunit": ("yunit", 50),
    "item_price": ("item_price", 50), "price_title": ("price_title", 250),
}
CHILDREN = {
    "ingredient": (models.ItemIngredients, {"ingredient_name": 128, "ingredient_quantity": 64, "unit": 255,
                                             "cost": 25, "description": 6000}, "ingredient_name"),
    "step": (models.ItemSteps, {"description": 6000}, "description"),
    "price": (models.RestMenuItemPrices, {"title": 250, "price": 250}, "price"),
}
ACTIVE, ARCHIVED, DELETED = 0, 1, 2
PAGE_KEYS = ("active_page", "archived_page", "ingredient_page", "step_page", "price_page", "quiz_page")


def listing_state(data):
    return {key: data[key] for key in ("q", *PAGE_KEYS) if data.get(key)}


def paginate(rows, panel, state, data, key):
    page = Paginator(rows, 25).get_page(data.get(key))
    url_state = {**state, **listing_state(data)}
    if data.get("mode") == "questions":
        url_state["mode"] = "questions"
    return {
        "page": page,
        "previous_url": panel_url(panel, **{**url_state, key: page.previous_page_number()}) if page.has_previous() else "",
        "next_url": panel_url(panel, **{**url_state, key: page.next_page_number()}) if page.has_next() else "",
    }


def status_groups(rows, panel, state, data):
    return [
        {"title": title, "pager": paginate(rows.filter(archived=status) if hasattr(rows, "filter") else
                                          [row for row in rows if row.archived == status],
                                          panel, state, data, key)}
        for title, status, key in (("Active", ACTIVE, "active_page"), ("Archived", ARCHIVED, "archived_page"))
    ]


def panel_url(panel="menubuilder", **params):
    url = reverse("done_ui_settings_panel", args=[panel])
    return f"{url}?{urlencode(params)}" if params else url


def products_at(brand, location):
    return models.RestMenu.objects.filter(brand_id=brand["id"], location_id=location["id"],
                                          archived__in=(ACTIVE, ARCHIVED)).order_by("step_nb", "pk")


def gallery_photos(brand, location):
    products = products_at(brand, location).order_by()
    sections = models.MenuSections.objects.filter(menu_id__in=products.values("pk"), archived__in=(ACTIVE, ARCHIVED))
    assigned = models.MenuItemAssign.objects.filter(section_id__in=sections.values("pk"))
    items = models.RestMenuItems.objects.filter(
        pk__in=assigned.values("menu_item_id"), archived__in=(ACTIVE, ARCHIVED),
    )
    for records, title, field, source in (
        (products, "menu_name", "image", "Product"),
        (sections, "section_name", "image", "Product section"),
        (items, "item_name", "photo", "Product item"),
        (models.ItemIngredients.objects.filter(item_id__in=items.values("pk")), "ingredient_name",
         "ingredient_image", "Product ingredient"),
        (models.ItemSteps.objects.filter(item_id__in=items.values("pk")), "description", "photo", "Product step"),
    ):
        photos = records.exclude(**{f"{field}__isnull": True}).exclude(**{field: ""})
        for name, value in photos.values_list(title, field).iterator():
            if value.strip():
                yield plain_text(name) or source, source, None, value.strip()


def items_at(section):
    links = models.MenuItemAssign.objects.filter(section_id=section.pk)
    return models.RestMenuItems.objects.filter(pk__in=links.values("menu_item_id"), archived__in=(ACTIVE, ARCHIVED))


def selected_objects(brand, location, data):
    product = section = item = None
    if data.get("menu"):
        product = get_object_or_404(products_at(brand, location), pk=numeric_id(data["menu"]))
    if product and data.get("section"):
        section = get_object_or_404(models.MenuSections, menu_id=product.pk, pk=numeric_id(data["section"]),
                                    archived__in=(ACTIVE, ARCHIVED))
    if section and data.get("item"):
        item = get_object_or_404(items_at(section), pk=numeric_id(data["item"]))
    return product, section, item


def ordered_items(section):
    item_map = items_at(section).in_bulk()
    ids = models.MenuItemAssign.objects.filter(section_id=section.pk).order_by("rank", "pk").values_list("menu_item_id", flat=True)
    shared = set(models.MenuItemAssign.objects.filter(menu_item_id__in=item_map).exclude(
        section_id=section.pk,
    ).values_list("menu_item_id", flat=True))
    rows = [item_map[pk] for pk in dict.fromkeys(ids) if pk in item_map]
    for item in rows:
        item.can_manage_row = not item.is_corporate and item.pk not in shared
        item.builder_url = panel_url(menu=section.menu_id, section=section.pk, item=item.pk)
    return rows


def list_products(menus, *, storage=False):
    by_menu = defaultdict(list)
    sections = list(models.MenuSections.objects.filter(
        menu_id__in=[menu.pk for menu in menus], archived__in=(ACTIVE, ARCHIVED),
    ).order_by("archived", "step_nb", "pk"))
    ids = [section.pk for section in sections]
    assignments = defaultdict(set)
    for section_id, item_id in models.MenuItemAssign.objects.filter(section_id__in=ids).values_list("section_id", "menu_item_id"):
        assignments[section_id].add(item_id)
    items = models.RestMenuItems.objects.in_bulk({pk for group in assignments.values() for pk in group})
    shared = set()
    section_counts = {}
    if storage:
        section_counts = section_question_counts(ids)
        item_sections = defaultdict(set)
        for item_id, section_id in models.MenuItemAssign.objects.filter(menu_item_id__in=items).values_list("menu_item_id", "section_id"):
            item_sections[item_id].add(section_id)
        shared = {pk for pk, linked_sections in item_sections.items() if len(linked_sections) > 1}
        ingredient_counts = dict(models.ItemIngredients.objects.filter(item_id__in=items).values("item_id").annotate(
            total=Count("pk"),
        ).values_list("item_id", "total"))
        step_counts = dict(models.ItemSteps.objects.filter(item_id__in=items).values("item_id").annotate(
            total=Count("pk"),
        ).values_list("item_id", "total"))
        quiz_counts = {(section_id, item_id): count for section_id, item_id, count in
                       models.SectionQuestions.objects.filter(section_id__in=ids).values("section_id", "item_id")
                       .annotate(total=Count("pk")).values_list("section_id", "item_id", "total")}
    for section in sections:
        section.builder_url = panel_url(menu=section.menu_id, section=section.pk)
        if storage:
            section.question_count = section_counts.get(section.pk, 0)
        section.active_items = [items[pk] for pk in sorted(assignments[section.pk]) if pk in items and not items[pk].archived]
        if storage:
            section.storage_items = [
                (items[pk], ingredient_counts.get(pk, 0), step_counts.get(pk, 0), quiz_counts.get((section.pk, pk), 0),
                 pk not in shared and not items[pk].is_corporate,
                 panel_url(menu=section.menu_id, section=section.pk, item=pk))
                for pk in sorted(assignments[section.pk], key=lambda pk: (getattr(items.get(pk), "archived", DELETED), pk))
                if pk in items and items[pk].archived in (ACTIVE, ARCHIVED)
            ]
        by_menu[section.menu_id].append(section)
    for menu in menus:
        menu.sections = by_menu[menu.pk] if storage else [section for section in by_menu[menu.pk] if not section.archived]
        menu.item_count = len({item.pk for section in menu.sections if not section.archived for item in section.active_items})
        menu.builder_url = panel_url(menu=menu.pk)
    return menus


def product_assignment_options(actor, brand, location):
    departments = dict(departments_at(actor, brand, location).order_by("dep_name", "pk").values_list("pk", "dep_name"))
    programs = list(department_programs(departments.keys()).order_by("program_name", "pk"))
    relations = defaultdict(set)
    for program in programs:
        if program.dep_id in departments:
            relations[program.pk].add(program.dep_id)
    for department_id, program_id in models.LinkedProgram.objects.filter(
        dep_id__in=departments, program_id__in=[program.pk for program in programs],
    ).values_list("dep_id", "program_id"):
        relations[program_id].add(department_id)
    options = defaultdict(dict)
    for program in programs:
        for department_id in relations[program.pk]:
            options[department_id][program.pk] = plain_text(program.program_name)
    return departments, options


def assigned_ids(value):
    return [entry.strip() for entry in (value or "").split(",") if entry.strip()]


def assignment_groups(actor, brand, location, product):
    departments, options = product_assignment_options(actor, brand, location)
    selected = defaultdict(set)
    if product:
        for department_id, program_ids in models.MenuAssign.objects.filter(menu_id=product.pk).values_list("depid", "programs_id"):
            selected[department_id].update(assigned_ids(program_ids))
    groups = []
    for department_id, name in departments.items():
        choices = [(f"{department_id}:{pk}", title, str(pk) in selected[department_id])
                   for pk, title in options[department_id].items()]
        if choices:
            groups.append((name, choices))
    return groups


def save_assignments(menu_id, options, submitted):
    chosen = defaultdict(set)
    for value in submitted:
        department, separator, program = value.partition(":")
        if not separator:
            raise ValueError("Choose programs from the department table.")
        department_id, program_id = numeric_id(department), numeric_id(program)
        if program_id not in options.get(department_id, {}):
            raise ValueError("Choose programs assigned to those departments at this location.")
        chosen[department_id].add(str(program_id))
    existing = defaultdict(list)
    for row in models.MenuAssign.objects.filter(menu_id=menu_id).order_by("pk"):
        existing[row.depid].append(row)
    for department_id, programs in options.items():
        editable = {str(pk) for pk in programs}
        desired = chosen[department_id]
        rows = existing[department_id]
        if not rows:
            if desired:
                models.MenuAssign.objects.create(menu_id=menu_id, depid=department_id,
                                                 programs_id=",".join(sorted(desired, key=int)))
            continue
        pending = desired - {pk for row in rows for pk in assigned_ids(row.programs_id)}
        for index, row in enumerate(rows):
            old = assigned_ids(row.programs_id)
            updated = [pk for pk in old if pk not in editable or pk in desired]
            if index == 0:
                updated.extend(sorted(pending, key=int))
            if updated != old:
                row.programs_id = ",".join(updated) or None
                row.save(update_fields=["programs_id"])


def quiz_questions(section, item):
    return models.SectionQuestions.objects.filter(section_id=section.pk, item_id=item.pk).order_by("section_type", "pk")


def section_questions(section_ids):
    active_items = models.RestMenuItems.objects.filter(archived=ACTIVE).values("pk")
    assigned = models.MenuItemAssign.objects.filter(
        section_id=OuterRef("section_id"), menu_item_id=OuterRef("item_id"), menu_item_id__in=active_items,
    )
    return models.SectionQuestions.objects.filter(
        Q(item_id__isnull=True) | Exists(assigned),
        section_id__in=section_ids, section_type__in=academy_menu.QUIZ_TYPES,
    )


def section_question_counts(section_ids):
    return dict(section_questions(section_ids).order_by().values("section_id").annotate(
        total=Count("pk"),
    ).values_list("section_id", "total"))


def section_question_page(section, state, data):
    questions = section_questions([section.pk]).order_by("section_type", "item_id", "pk")
    pager = paginate(questions, "menubuilder", state, data, "quiz_page")
    rows = list(pager["page"].object_list)
    item_names = dict(items_at(section).filter(pk__in={row.item_id for row in rows if row.item_id}).values_list(
        "pk", "item_name",
    ))
    answers = defaultdict(list)
    for answer in models.SectionQuestionsAnswers.objects.filter(
        question_id__in=[row.pk for row in rows], deleted=0,
    ).order_by("pk"):
        answers[answer.question_id].append((plain_text(answer.answer_text), answer.answer_validity == 1))
    for row in rows:
        row.display_text = plain_text(row.question_text)
        row.answer_rows = answers[row.pk]
        row.item_name = item_names.get(row.item_id, "")
        row.item_url = panel_url(**state, item=row.item_id) if row.item_id in item_names else ""
    pager["page"].object_list = rows
    return pager


def question_options(question):
    return list(models.SectionQuestionsAnswers.objects.filter(question_id=question.pk, deleted=0).order_by("pk"))


def item_editor(section, item, data):
    children = {
        kind: model.objects.filter(item_id=item.pk).order_by(*(("step_nb", "pk") if kind != "price" else ("pk",)))
        for kind, (model, _, _) in CHILDREN.items()
    }
    for kind, image_field in (("ingredient", "ingredient_image"), ("step", "photo")):
        rows = list(children[kind])
        for row in rows:
            row.preview_image = wiki_media_url(
                getattr(row, image_field), lambda value: academy_quiz.question_media(value, 1).get("image", ""),
            )
            row.preview_video = wiki_media_url(row.video_link, video_url)
            row.preview_youtube = youtube_video_id(row.preview_video)
        children[kind] = rows
    questions = []
    for question in quiz_questions(section, item):
        options = question_options(question)
        question.answer_rows = [(plain_text(row.answer_text), row.answer_validity == 1) for row in options]
        question.kind = {1: "single", 2: "text", 3: "multiple", 4: "tf"}.get(question.qtype)
        if question.qtype == 4 and {text.casefold() for text, _ in question.answer_rows} == {"yes", "no"}:
            question.kind = "yn"
        question.options_text = "\n".join(text for text, _ in question.answer_rows)
        question.correct_text = ", ".join(str(index) for index, (_, correct) in enumerate(question.answer_rows, 1) if correct)
        question.display_text = plain_text(question.question_text)
        questions.append(question)
    edit_kind = data.get("edit")
    edit_id = numeric_id(data["entry"]) if edit_kind in {*CHILDREN, "question"} and data.get("entry") else None
    entry = None
    if edit_id and edit_kind in {"ingredient", "step"}:
        entry = next((row for row in children[edit_kind] if row.pk == edit_id), None)
    elif edit_id and edit_kind == "price":
        entry = get_object_or_404(children[edit_kind], pk=edit_id)
    elif edit_id and edit_kind == "question":
        entry = next((row for row in questions if row.pk == edit_id and row.kind), None)
    return {**children, "questions": questions, "edit_kind": edit_kind, "entry": entry}


def context(actor, brand, location, panel, data, notice=""):
    query = data.get("q", "").strip()[:100]
    product, section, item = selected_objects(brand, location, data) if panel == "menubuilder" else (None, None, None)
    state = {key: row.pk for key, row in (("menu", product), ("section", section), ("item", item)) if row}
    page = {
        "panel_id": panel, "panel_url": panel_url(panel), "product": product, "section": section, "item": item,
        "query": query, "notice": notice, "state": state, "list_state": listing_state(data), "mode": data.get("mode"),
        "overview_url": panel_url("productcentral"), "builder_url": panel_url(),
        "product_url": panel_url(menu=product.pk) if product else panel_url(),
        "section_url": panel_url(menu=product.pk, section=section.pk) if section else "",
        "item_url": panel_url(**state),
    }
    if product:
        page["learner_url"] = academy_menu.menu_url(**state)
    if not product:
        groups = status_groups(products_at(brand, location).filter(menu_name__icontains=query), panel, state, data)
        for group in groups:
            entries = group["pager"]["page"]
            entries.object_list = list_products(list(entries.object_list), storage=panel == "menustorage")
        page["product_groups"] = groups
    elif not section:
        rows = models.MenuSections.objects.filter(menu_id=product.pk, archived__in=(ACTIVE, ARCHIVED)).order_by("step_nb", "pk")
        groups = status_groups(rows, panel, state, data)
        counts = section_question_counts([row.pk for group in groups for row in group["pager"]["page"]])
        for group in groups:
            for row in group["pager"]["page"]:
                row.builder_url = panel_url(menu=product.pk, section=row.pk)
                row.questions_url = panel_url(menu=product.pk, section=row.pk, mode="questions")
                row.question_count = counts.get(row.pk, 0)
        page["section_groups"] = groups
    elif not item:
        page["section_questions_url"] = panel_url(**state, mode="questions")
        if data.get("mode") == "questions":
            page["section_question_pager"] = section_question_page(section, state, data)
        else:
            groups = status_groups(ordered_items(section), panel, state, data)
            items = [row for group in groups for row in group["pager"]["page"]]
            counts = dict(models.SectionQuestions.objects.filter(
                section_id=section.pk, section_type__in=academy_menu.QUIZ_TYPES, item_id__in=[row.pk for row in items],
            ).order_by().values("item_id").annotate(total=Count("pk")).values_list("item_id", "total"))
            for row in items:
                row.question_count = counts.get(row.pk, 0)
            page["item_groups"] = groups
            page["section_question_count"] = section_question_counts([section.pk]).get(section.pk, 0)
    else:
        page.update(item_editor(section, item, data))
        for key, param in (("ingredient", "ingredient_page"), ("step", "step_page"),
                           ("price", "price_page"), ("questions", "quiz_page")):
            pager = paginate(page[key], panel, state, data, param)
            page[f"{key}_pager"] = pager
            page[key] = pager["page"]
        quiz_types = set(models.SectionQuestions.objects.filter(
            section_id=section.pk, item_id__in=items_at(section).filter(archived=0).values("pk"),
        ).values_list("section_type", flat=True))
        page["quiz_previews"] = [
            (title, academy_menu.menu_url(menu=product.pk, section=section.pk, quiz=kind))
            for kind, (title, _, _) in academy_menu.QUIZ_TYPES.items() if kind in quiz_types
        ]
        page["shared_item"] = item.is_corporate or models.MenuItemAssign.objects.filter(menu_item_id=item.pk).exclude(
            section_id=section.pk,
        ).exists()
    if not section and panel == "menubuilder":
        groups = assignment_groups(actor, brand, location, product)
        page["assignment_groups"] = groups
        page["all_programs_selected"] = bool(groups) and all(
            checked for _, choices in groups for _, _, checked in choices
        )
    return page


def checked_fields(data, limits):
    values = {key: data.get(key, "").strip() for key in limits}
    if any(len(value) > limits[key] for key, value in values.items()):
        raise ValueError("Shorten the text to fit the field limits.")
    return values


def append_rank(rows, field):
    last = rows.aggregate(last=Max(field))["last"]
    return (last if last is not None else 0) + 1


def move_entry(rows, pk, field, direction):
    if direction not in {"up", "down"}:
        raise ValueError("Choose a direction.")
    ids = list(rows.order_by(field, "pk").values_list("pk", flat=True))
    index = ids.index(pk)
    adjacent = index + (-1 if direction == "up" else 1)
    if not 0 <= adjacent < len(ids):
        return
    ids[index], ids[adjacent] = ids[adjacent], ids[index]
    rows.model.objects.bulk_update([rows.model(pk=pk, **{field: rank})
                                    for rank, pk in enumerate(ids, 1)], [field])


def media(data, files, fields, stored):
    changes = {}
    for key, (target, kind) in fields.items():
        upload = files.get(key)
        url = data.get(key + "_url", "").strip()
        if upload and url:
            raise ValueError("Choose a file or enter a link for the same attachment.")
        if upload:
            if kind == "video":
                _, ext, _ = video_upload(upload)
                suffix = "." + ext
            else:
                suffix, _ = validated_files([upload], kind)[0]
            stored.append(default_storage.save(f"product_{uuid4().hex}{suffix}", upload))
            changes[target] = stored[-1]
        elif url:
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or len(url) > 250:
                raise ValueError("Enter a valid HTTPS media link of up to 250 characters.")
            changes[target] = url
        elif data.get("remove_" + key) == "yes":
            changes[target] = None
    return changes


def save_product(actor, brand, location, product, data):
    values = checked_fields(data, {"name": 250})
    if not values["name"]:
        raise ValueError("Enter a product name.")
    _, options = product_assignment_options(actor, brand, location)
    fields = {"menu_name": values["name"]}
    if product:
        models.RestMenu.objects.filter(pk=product.pk).update(**fields)
    else:
        product = models.RestMenu.objects.create(
            brand_id=brand["id"], location_id=location["id"], account_id=actor.account_id,
            archived=0, step_nb=append_rank(products_at(brand, location), "step_nb"),
            dep_id=0, program_ids="", quiz="ON", is_created_by_master=0, **fields,
        )
    save_assignments(product.pk, options, data.getlist("program_assignment"))
    return product.pk


def save_section(product, section, data):
    values = checked_fields(data, {"name": 128, "description": 6000})
    if not values["name"]:
        raise ValueError("Enter a section name.")
    fields = dict(section_name=values["name"], section_description=values["description"])
    rows = models.MenuSections.objects.filter(menu_id=product.pk)
    if section:
        rows.filter(pk=section.pk).update(**fields)
        return section.pk
    return rows.create(menu_id=product.pk, archived=0, step_nb=append_rank(rows, "step_nb"), **fields).pk


def save_item(section, item, data, files, stored):
    values = checked_fields(data, {"name": 250, **{key: limit for key, (_, limit) in DETAIL_FIELDS.items()}})
    if not values["name"]:
        raise ValueError("Enter an item name.")
    fields = {field: values[key] for key, (field, _) in DETAIL_FIELDS.items()}
    fields["item_name"] = values["name"]
    fields.update({f"i{field}": int(bool(fields[field])) for field in (
        "overview", "allergens", "timetop", "tableware", "can_add", "can_remove", "serverwith", "others", "servings_with",
    )})
    fields["iitem_price"] = int(bool(fields["item_price"]) or bool(
        item and models.RestMenuItemPrices.objects.filter(item_id=item.pk).exists(),
    ))
    fields.update(media(data, files, {"photo": ("photo", "image"), "walkthrough": ("video", "video"),
                                     "document": ("pdf_link", "pdf")}, stored))
    if item:
        models.RestMenuItems.objects.filter(pk=item.pk).update(**fields)
        return item.pk
    assignments = models.MenuItemAssign.objects.filter(section_id=section.pk)
    rank = append_rank(assignments, "rank")
    item = models.RestMenuItems.objects.create(section_id=section.pk, archived=0, is_corporate=0, step_nb=rank, **fields)
    assignments.create(section_id=section.pk, menu_item_id=item.pk, rank=rank)
    return item.pk


def save_child(item, kind, verb, data, files, stored):
    model, limits, required = CHILDREN[kind]
    rows = model.objects.filter(item_id=item.pk)
    entry = get_object_or_404(rows, pk=numeric_id(data["entry"])) if data.get("entry") else None
    if verb in {"delete", "up", "down"}:
        if not entry:
            raise ValueError("Choose an entry.")
        if verb != "delete":
            if kind == "price":
                raise ValueError("Choose an ingredient or step to move.")
            move_entry(rows, entry.pk, "step_nb", verb)
            return
        entry.delete()
    else:
        fields = checked_fields(data, limits)
        if not fields[required]:
            raise ValueError("Complete the required field.")
        if kind in {"ingredient", "step"}:
            photo = "ingredient_image" if kind == "ingredient" else "photo"
            fields.update(media(data, files, {"photo": (photo, "image"), "walkthrough": ("video_link", "video")}, stored))
        if entry:
            rows.filter(pk=entry.pk).update(**fields)
        else:
            if kind != "price":
                fields["step_nb"] = append_rank(rows, "step_nb")
            rows.create(item_id=item.pk, **fields)
    if kind in {"price", "ingredient"}:
        flag = "iitem_price" if kind == "price" else "ising"
        models.RestMenuItems.objects.filter(pk=item.pk).update(**{flag: int(rows.exists() or (kind == "price" and bool(item.item_price)))})


def save_question(actor, section, item, verb, data, files, stored):
    rows = quiz_questions(section, item)
    question = get_object_or_404(rows, pk=numeric_id(data["entry"])) if data.get("entry") else None
    if verb == "delete":
        if not question:
            raise ValueError("Choose a question to remove.")
        models.SectionQuestionsAnswers.objects.filter(question_id=question.pk).update(deleted=1)
        question.delete()
        return
    kind, quiz_type = data.get("question_type"), data.get("quiz_type")
    if quiz_type not in {"1", "2"}:
        raise ValueError("Choose a quiz.")
    correct = [value.strip() for value in data.get("correct", "").split(",") if value.strip()]
    if any(not value.isascii() or not value.isdecimal() or len(value) > 2 for value in correct):
        raise ValueError("Enter the correct option numbers separated by commas.")
    options = [line.strip() for line in data.get("options", "").splitlines() if line.strip()]
    if kind in {"tf", "yn"}:
        options = ["True", "False"] if kind == "tf" else ["Yes", "No"]
    draft = validate_drafts([{
        "question": data.get("question", ""), "type": kind, "answers": options,
        "correct": sorted({int(value) - 1 for value in correct}), "expected": data.get("expected", ""),
        "minutes": data.get("minutes", "0.5"),
    }])[0]
    changes = dict(question_text=escape(draft["question"].strip()), qtype=QUESTION_TYPES[kind][1],
                   includes=draft["expected"].strip() if kind == "text" else "",
                   times=draft["minutes"], user_id=actor.pk, is_true_false=int(kind in {"tf", "yn"}),
                   section_type=int(quiz_type))
    changes.update(media(data, files, {"photo": ("image", "image")}, stored))
    if "image" in changes:
        changes["media_type"] = int(bool(changes["image"]))
    if question:
        rows.filter(pk=question.pk).update(**changes)
    else:
        changes.setdefault("media_type", 0)
        question = rows.create(section_id=section.pk, item_id=item.pk, **changes)
    answers = models.SectionQuestionsAnswers.objects.filter(question_id=question.pk, deleted=0)
    desired = [] if kind == "text" else [(answer, int(index in draft["correct"])) for index, answer in enumerate(options)]
    if [(plain_text(entry.answer_text), entry.answer_validity) for entry in question_options(question)] != desired:
        answers.update(deleted=1)
        models.SectionQuestionsAnswers.objects.bulk_create([
            models.SectionQuestionsAnswers(question_id=question.pk, answer_text=escape(answer),
                                           answer_validity=validity, user_id=actor.pk, deleted=0)
            for answer, validity in desired
        ])


def save(actor, brand, location, data, files, stored):
    action = data.get("action", "")
    verb, _, kind = action.partition("_")
    if verb not in {"create", "save", "archive", "restore", "delete", "up", "down"}:
        raise ValueError("Choose a Product Central action.")
    models.Locations.objects.select_for_update().only("pk").get(pk=location["id"])
    product, section, item = selected_objects(brand, location, data)
    state = {key: row.pk for key, row in (("menu", product), ("section", section), ("item", item)) if row}
    if kind == "product" and verb in {"create", "save"}:
        if verb == "save" and not product:
            raise ValueError("Choose a product.")
        state = {"menu": save_product(actor, brand, location, product if verb == "save" else None, data)}
        if verb == "create":
            state["mode"] = "create"
        return state, "Product saved."
    if not product:
        raise ValueError("Choose a product first.")
    if kind == "section" and verb in {"create", "save"}:
        if verb == "save" and not section:
            raise ValueError("Choose a section.")
        state["section"] = save_section(product, section if verb == "save" else None, data)
        if verb == "create":
            state["mode"] = "create"
        return state, "Section saved."
    if kind in {"product", "section", "item"} and verb in {"archive", "restore", "delete"}:
        target = {"product": product, "section": section, "item": item}[kind]
        if not target:
            raise ValueError("Choose an entry.")
        if kind == "item":
            require_local_item(section, item)
        target.archived = {"archive": ARCHIVED, "restore": ACTIVE, "delete": DELETED}[verb]
        target.save(update_fields=["archived"])
        if kind == "product":
            state = {}
        elif kind == "section":
            state = {"menu": product.pk}
        else:
            state = {"menu": product.pk, "section": section.pk}
        result = {"archive": "archived", "restore": "restored", "delete": "deleted"}[verb]
        return state, f"{kind.title()} {result}."
    if not section:
        raise ValueError("Choose a section first.")
    if kind == "item" and verb in {"create", "save"}:
        if verb == "save":
            require_local_item(section, item)
        state["item"] = save_item(section, item if verb == "save" else None, data, files, stored)
        return state, "Item saved."
    if not item:
        raise ValueError("Choose an item first.")
    if kind in CHILDREN and verb in {"save", "delete", "up", "down"}:
        require_local_item(section, item)
        save_child(item, kind, verb, data, files, stored)
    elif kind == "question" and verb in {"save", "delete"}:
        save_question(actor, section, item, verb, data, files, stored)
    else:
        raise ValueError("Choose a Product Central action.")
    result = {"delete": "removed", "up": "reordered", "down": "reordered", "save": "saved"}[verb]
    return state, f"{kind.title()} {result}."


def require_local_item(section, item):
    if not item or item.is_corporate or models.MenuItemAssign.objects.filter(menu_item_id=item.pk).exclude(
        section_id=section.pk,
    ).exists():
        raise ValueError("Choose an item that belongs exclusively to this section.")
