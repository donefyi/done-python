"""Shared Academy employee form and CodeIgniter assignment updates."""

from datetime import datetime, time

import bcrypt
from django import forms
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from legacydb import models

from .add_user import available_departments, available_programs, create_user
from .academy_employee_progress import assign_employee_progress, employee_program, queue_employee_progress, refresh_employee_progress
from .academy_quiz import refresh_onboarding_progress
from .academy_session_transfer import carry_location_sessions, training_sessions


class EmployeeForm(forms.Form):
    first_name = forms.CharField(max_length=500)
    last_name = forms.CharField(max_length=50, required=False)
    ethnicity = forms.ChoiceField(required=False)
    nationality = forms.ChoiceField(required=False)
    dob = forms.DateField(label="Date of birth", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    gender = forms.ChoiceField(
        required=False, widget=forms.RadioSelect,
        choices=[("", "Not specified"), *((value, value) for value in ("Male", "Female", "Other"))],
    )
    email = forms.EmailField(max_length=100)
    employee_id = forms.CharField(max_length=250, required=False)
    phone = forms.CharField(max_length=250, required=False, widget=forms.TextInput(attrs={"type": "tel"}))
    start_date = forms.DateField(label="Start work date", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    active = forms.TypedChoiceField(
        label="Account status", choices=[("1", "Active"), ("0", "Not active")], coerce=int, widget=forms.RadioSelect,
    )
    user_type = forms.TypedChoiceField(coerce=int)
    locations = forms.TypedMultipleChoiceField(coerce=int, widget=forms.CheckboxSelectMultiple)
    department = forms.ModelChoiceField(queryset=models.BrandDepartments.objects.none(), required=False)
    program = forms.ModelChoiceField(queryset=models.DepartmentPrograms.objects.none(), required=False)
    advanced = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple)
    advanced_admin = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple)
    product_view = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple)
    product_manage = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple)
    product_detail = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple)
    set_temporary_password = forms.BooleanField(required=False)
    temporary_password = forms.CharField(required=False, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    confirm_password = forms.CharField(required=False, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, actor, brand, location, *, user=None, data=None):
        self.actor, self.brand, self.location, self.user = actor, brand, location, user
        super().__init__(data, auto_id="employee_edit_%s" if user else "employee_add_%s")
        self.company = models.Accounts.objects.filter(pk=actor.account_id).values_list("company", flat=True).first()
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.Select):
                widget.attrs["class"] = "field-select"
            elif not isinstance(widget, (forms.RadioSelect, forms.CheckboxInput, forms.CheckboxSelectMultiple)):
                widget.attrs["class"] = "field-input"
        self.fields["ethnicity"].choices = [("", "Select a group…"), *models.Ethnic.objects.filter(
            brand_id__in=(0, brand["id"]), status=1,
        ).order_by("ethnic_name").values_list("pk", "ethnic_name")]
        self.fields["nationality"].choices = [("", "Select a country…"), *models.Countries.objects.order_by(
            "country_name",
        ).values_list("country_code", "country_name")]
        roles = models.UsersTypes.objects.filter(pk__gt=0)
        if actor.user_type != 13:
            roles = roles.exclude(Q(pk=13) | Q(is_admin=1) | Q(is_god=1))
        self.fields["user_type"].choices = [("", "Select a user type…"), *roles.order_by("ord", "pk").values_list("pk", "type_name")]
        self.location_ids = {entry["id"] for entry in brand["locations"]}
        self.fields["locations"].choices = [(entry["id"], entry["name"]) for entry in brand["locations"]]

        departments = available_departments([brand["id"]])
        programs = available_programs(departments.values("pk"))
        self.fields["department"].queryset = departments.order_by("dep_name", "pk")
        self.fields["department"].label_from_instance = lambda item: item.dep_name
        self.fields["program"].queryset = programs.order_by("program_name", "pk")
        self.fields["program"].label_from_instance = lambda item: item.program_name

        available_advanced = models.AssignByLocations.objects.filter(location_id=location["id"], type="advance_program")
        self.advanced_programs = list(models.AdvanceProgData.objects.filter(
            brand_id=brand["id"], pk__in=available_advanced.values("program_id"), active=1, deleted=0,
        ).order_by("rank", "pk").only("pk", "title", "users", "ausers"))
        self.products = list(models.RestMenu.objects.filter(
            brand_id=brand["id"], location_id=location["id"], archived=0,
        ).order_by("menu_name", "pk").only("pk", "menu_name"))
        for name in ("advanced", "advanced_admin"):
            self.fields[name].choices = [(item.pk, item.title) for item in self.advanced_programs]
        for name in ("product_view", "product_manage", "product_detail"):
            self.fields[name].choices = [(item.pk, item.menu_name) for item in self.products]
        if actor.user_type != 13:
            self.fields["advanced_admin"].disabled = True
            self.fields["product_manage"].disabled = True

        self.initial.update(active=1, locations=[location["id"]], start_date=timezone.localdate())
        if user:
            self.load_existing(user)

    @property
    def personal_fields(self):
        return [self[name] for name in ("first_name", "last_name", "ethnicity", "nationality", "dob", "gender", "email", "employee_id")]

    @property
    def advanced_rows(self):
        return zip(self["advanced"], self["advanced_admin"], strict=True)

    @property
    def product_rows(self):
        return zip(self["product_view"], self["product_detail"], self["product_manage"], strict=True)

    @property
    def program_departments(self):
        programs = self.fields["program"].queryset
        links = {str(pk): [str(dep_id)] for pk, dep_id in programs.values_list("pk", "dep_id")}
        for program_id, dep_id in models.LinkedProgram.objects.filter(program_id__in=programs.values("pk")).values_list(
            "program_id", "dep_id",
        ):
            links[str(program_id)].append(str(dep_id))
        return links

    def load_existing(self, user):
        for field in ("first_name", "last_name", "ethnicity", "nationality", "dob", "gender", "email", "employee_id", "phone", "active", "user_type"):
            self.initial[field] = getattr(user, field)
        self.initial["start_date"] = timezone.localtime(user.start_date).date() if user.start_date else None
        self.initial["locations"] = list(models.UserLocations.objects.filter(
            user_id=user.pk, location_id__in=self.location_ids,
        ).values_list("location_id", flat=True))
        if self.fields["department"].queryset.filter(pk=user.dep_id).exists():
            self.initial["department"] = user.dep_id
        self.initial["program"] = current_program(user.pk, self.fields["program"].queryset)
        if not self.initial.get("department") and self.initial["program"]:
            programs = self.fields["program"].queryset
            primary = programs.filter(pk=self.initial["program"]).values_list("dep_id", flat=True).first()
            departments = self.fields["department"].queryset
            if departments.filter(pk=primary).exists():
                self.initial["department"] = primary
            else:
                linked = models.LinkedProgram.objects.filter(program_id=self.initial["program"]).values("dep_id")
                choices = list(departments.filter(pk__in=linked).values_list("pk", flat=True)[:2])
                if len(choices) == 1:
                    self.initial["department"] = choices[0]
        key = str(user.pk)
        self.initial["advanced"] = [item.pk for item in self.advanced_programs if key in member_ids(item.users)]
        self.initial["advanced_admin"] = [item.pk for item in self.advanced_programs if key in member_ids(item.ausers)]
        menus = models.ManageMenu.objects.filter(user_id=user.pk, menu_id__in=[item.pk for item in self.products])
        self.initial["product_view"] = list(menus.filter(view="1").values_list("menu_id", flat=True))
        self.initial["product_manage"] = list(menus.filter(manage="1").values_list("menu_id", flat=True))
        self.initial["product_detail"] = list(models.UserProductDetail.objects.filter(
            user_id=user.pk, product_id__in=[item.pk for item in self.products],
        ).values_list("product_id", flat=True))
        for field in ("nationality", "ethnicity", "gender"):
            value = self.initial[field]
            if value and str(value) not in {str(key) for key, _ in self.fields[field].choices}:
                self.fields[field].choices = [*self.fields[field].choices, (value, str(value))]
        if user.pk == self.actor.pk:
            self.fields["active"].disabled = True
            self.fields["user_type"].disabled = True
        if user.user_type == 13:
            self.fields["user_type"].disabled = True

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        users = models.Users.objects.exclude(pk=self.user.pk) if self.user else models.Users.objects.all()
        if users.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
            raise forms.ValidationError("That email address is already in use.")
        return email

    def clean(self):
        data = super().clean()
        program, department = data.get("program"), data.get("department")
        previous_program = self.initial.get("program")
        department_id = department.pk if department else None
        department_changed = department_id != self.initial.get("department")
        if program and (department_changed or program.pk != previous_program) and (
            not department or not available_programs([department_id]).filter(pk=program.pk).exists()
        ):
            self.add_error("program", "Choose a program linked to the selected department.")
        if self.user and previous_program and department_changed and not program and "program" not in self.errors:
            self.add_error("program", "Choose a program for the new department.")
        password = data.get("temporary_password")
        if data.get("set_temporary_password") and not password:
            self.add_error("temporary_password", "Enter a temporary password.")
        if password != data.get("confirm_password"):
            self.add_error("confirm_password", "The passwords do not match.")
        if password:
            if len(password.encode("utf-8")) > 72:
                self.add_error("temporary_password", "Use at most 72 UTF-8 bytes.")
            else:
                try:
                    validate_password(password)
                except forms.ValidationError as error:
                    self.add_error("temporary_password", error)
        if self.user and self.user.active == 0 and data.get("active") == 1 and (
            self.user.password or ""
        ).startswith("!") and not password:
            self.add_error("active", "Set a temporary password before activating this user.")
        if not self.user and self.location["id"] not in data.get("locations", []):
            self.add_error("locations", "Include the current Academy location.")
        return data


def member_ids(value):
    return list(dict.fromkeys(part.strip() for part in (value or "").split(",") if part.strip()))


def current_program(user_id, programs):
    return models.UsersProgramsState.objects.filter(
        user_id=user_id, program_id__in=programs.values("pk"),
    ).order_by("-start_date", "-pk").values_list("program_id", flat=True).first()


def save_advanced(form, user):
    data = form.cleaned_data
    keys = {"users": set(data["advanced"])}
    if form.actor.user_type == 13:
        keys["ausers"] = set(data["advanced_admin"])
    user_id = str(user.pk)
    programs = models.AdvanceProgData.objects.select_for_update().filter(
        pk__in=[item.pk for item in form.advanced_programs],
    ).order_by("pk").only("pk", *keys)
    for program in programs:
        changes = {}
        for column, selected in keys.items():
            ids = member_ids(getattr(program, column))
            included = user_id in ids
            wanted = str(program.pk) in selected
            if included != wanted:
                changes[column] = ",".join([*ids, user_id] if wanted else [item for item in ids if item != user_id])
        if changes:
            models.AdvanceProgData.objects.filter(pk=program.pk).update(**changes)


def save_products(form, user):
    data = form.cleaned_data
    product_ids = [item.pk for item in form.products]
    view_ids = {int(pk) for pk in data["product_view"]}
    detail_ids = {int(pk) for pk in data["product_detail"]}
    access = models.ManageMenu.objects.filter(user_id=user.pk, menu_id__in=product_ids)
    manage_ids = ({int(pk) for pk in data["product_manage"]} if form.actor.user_type == 13
                  else set(access.filter(manage="1").values_list("menu_id", flat=True)))
    wanted = view_ids | manage_ids
    access.exclude(menu_id__in=wanted).delete()
    for pk in sorted(wanted):
        permissions = {"view": str(int(pk in view_ids)), "manage": str(int(pk in manage_ids))}
        if not access.filter(menu_id=pk).update(**permissions):
            models.ManageMenu.objects.create(user_id=user.pk, menu_id=pk, **permissions)
    details = models.UserProductDetail.objects.filter(user_id=user.pk, product_id__in=product_ids)
    details.exclude(product_id__in=detail_ids).delete()
    for pk in sorted(detail_ids):
        if not details.filter(product_id=pk).update(status=1):
            models.UserProductDetail.objects.create(user_id=user.pk, product_id=pk, status=1)


@transaction.atomic
def save_employee(form):
    data = form.cleaned_data
    user = form.user
    department, program = data["department"], data["program"]
    department_id = department.pk if department else None
    start = timezone.make_aware(datetime.combine(data["start_date"], time.min)) if data["start_date"] else None
    created = user is None
    previous_program_id = form.initial.get("program")
    source = None
    destination_locations = set()
    selected = set(data["locations"])
    if created:
        user = create_user({
            **data, "department": department_id, "program": program.pk if program else None,
            "brands": [form.brand["id"]], "account_id": form.actor.account_id,
        }, form.actor.pk)
    changes = {key: data[key] for key in ("first_name", "last_name", "email", "phone", "employee_id", "dob")}
    changes.update(
        ethnicity=int(data["ethnicity"]) if data["ethnicity"] else None, nationality=data["nationality"] or None,
        gender=data["gender"] or None,
    )
    if not created:
        changes.update(active=data["active"], start_date=start)
        if department or form.initial.get("department"):
            changes["dep_id"] = department_id
        if data["active"] != user.active:
            changes["deactive_on"] = None if data["active"] else timezone.now()
            if data["active"]:
                changes["activation_code"] = None
                models.UsersBrands.objects.filter(user_id=user.pk, brand_id=form.brand["id"]).update(active=1)
        if user.user_type != data["user_type"]:
            old_roles = set(models.UsersTypesRoles.objects.filter(type_id=user.user_type).values_list("role_id", flat=True))
            new_roles = set(models.UsersTypesRoles.objects.filter(type_id=data["user_type"]).values_list("role_id", flat=True))
            assignments = models.UserRoles.objects.filter(userid=user.pk)
            assignments.filter(roleid__in=old_roles - new_roles).delete()
            existing = set(assignments.values_list("roleid", flat=True))
            models.UserRoles.objects.bulk_create([
                models.UserRoles(userid=user.pk, roleid=role, adddate=timezone.now()) for role in new_roles - existing
            ])
            changes["user_type"] = data["user_type"]
        locations = models.UserLocations.objects.filter(user_id=user.pk, location_id__in=form.location_ids)
        existing_locations = set(locations.values_list("location_id", flat=True))
        removed_locations = existing_locations - selected
        destination_locations = (selected - existing_locations) or selected
        if removed_locations and destination_locations:
            prior_program = employee_program(user.pk, previous_program_id)
            source = training_sessions(user.pk, form.brand["id"], removed_locations, prior_program)
        locations.exclude(location_id__in=selected).delete()
        models.UserLocations.objects.bulk_create([
            models.UserLocations(user_id=user.pk, location_id=pk) for pk in selected - existing_locations
        ])
    if data["temporary_password"]:
        password = bcrypt.hashpw(data["temporary_password"].encode("utf-8"), bcrypt.gensalt()).decode("ascii")
        changes.update(password=password, dev_password="", activation_code=None, remember_code=None)
    models.Users.objects.filter(pk=user.pk).update(**changes)
    for key, value in changes.items():
        setattr(user, key, value)
    save_advanced(form, user)
    save_products(form, user)
    now = timezone.now()
    destination_program = program
    location_id = data["locations"][0]
    carried = set()
    if source is not None:
        destination_program = program or prior_program
        destination = training_sessions(user.pk, form.brand["id"], destination_locations, destination_program)
        carried = carry_location_sessions(user.pk, source, destination)
        location_id = next(pk for pk in data["locations"] if pk in destination_locations)
    if created or (program and program.pk != previous_program_id):
        assign_employee_progress(
            user, program, previous_program_id, form.actor.pk, location_id, now,
            created=created, location_move=source is not None,
        )
    else:
        refresh_employee_progress(user.pk, destination_program, now)
        if source is not None and destination_program:
            queue_employee_progress(user.pk, destination_program, location_id, now)
        elif "advance" in carried:
            queue_employee_progress(user.pk, None, location_id, now, kind="ADVANCED")
    if "onboarding" in carried and destination_program:
        refresh_onboarding_progress(user.pk, destination_program.pk, form.brand["id"], now)
    return user
