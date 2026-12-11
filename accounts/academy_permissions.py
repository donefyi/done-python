"""Display the shared CodeIgniter user-type permission matrix."""

from collections import defaultdict

from legacydb.models import PermData, RolePerms, UsersTypes, UsersTypesRoles


GROUPS = (
    ("Core Platform Access", ("programs/training_home", "training_home", "certification", "reports", "evaluation", "mission_vision", "hr", "logs")),
    ("Settings — Users & Access", ("settings", "users_settings", "add_employee", "list_employees", "edit_employee_data", "customize_app", "accreditation", "eval_settings")),
    ("Upload Central — Orientation & Bootcamps", ("upload_central", "orientations", "bootcamps", "list_orientations", "edit_bootcamp", "list_all_sessions")),
    ("Departments & Programs", ("departments", "programs", "manage_programs", "edit_program_data", "merge_departments")),
    ("Product Central — Menu Builder", ("menu", "home_edit", "menu_settings", "manage_section_questions")),
    ("System Audit", ("systemaudit", "mission_vision/main_edit")),
    ("Evaluation & Exams", ("exams", "evaluation", "set_passing_grades")),
    ("Video & Ads", ("videos", "ads")),
    ("Platform-wide Features", ("had_a_chat", "commendation", "my_ideas")),
)


def permission_group(key, name):
    paths = [value.lower().strip("/").removeprefix("app/") for value in (key, name)]
    # Prefer an exact key (for example, Programs / Training Home) to a section prefix.
    for label, roots in GROUPS:
        if any(path in roots for path in paths):
            return label
    for label, roots in GROUPS:
        if any(path.startswith(f"{root}/") for path in paths for root in roots):
            return label
    return "Other Permissions"


def permission_matrix():
    user_types = list(UsersTypes.objects.filter(pk__gt=0).order_by("ord", "pk").values("id", "type_name"))
    permissions = list(PermData.objects.exclude(permkey="").order_by(
        "setting_orders", "permkey", "pk",
    ).values("id", "permkey", "permname"))

    types_by_role = defaultdict(set)
    for role_id, type_id in UsersTypesRoles.objects.filter(
        type_id__in=[item["id"] for item in user_types],
    ).values_list("role_id", "type_id"):
        types_by_role[role_id].add(type_id)

    # CI consumes role permission rows in sequence, letting a later value
    # replace an earlier grant or denial for the same permission.
    rights = {}
    for role_id, permission_id, value in RolePerms.objects.filter(
        roleid__in=types_by_role, permid__in=[item["id"] for item in permissions],
    ).order_by("pk").values_list("roleid", "permid", "value"):
        for type_id in types_by_role[role_id]:
            rights[type_id, permission_id] = value == 1

    groups = defaultdict(list)
    for permission in permissions:
        key, name = permission["permkey"], permission["permname"]
        area = next((value for value in (key, name) if value.lstrip("/").lower().startswith("app/")), key)
        groups[permission_group(key, name)].append({
            "area": area, "description": name if name != area else "",
            "grants": [rights.get((item["id"], permission["id"]), False) for item in user_types],
        })
    labels = [label for label, _ in GROUPS] + ["Other Permissions"]
    return {
        "user_types": user_types,
        "column_count": len(user_types) + 1,
        "permission_groups": [(label, groups[label]) for label in labels if groups[label]],
    }
