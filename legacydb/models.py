# This is an auto-generated Django model module.
# You'll have to do the following manually to clean this up:
#   * Rearrange models' order
#   * Make sure each model has one field with primary_key=True
#   * Make sure each ForeignKey and OneToOneField has `on_delete` set to the desired behavior
#   * Remove `managed = False` lines if you wish to allow Django to create, modify, and delete the table
# Feel free to rename the models, but don't rename db_table values or field names.
from django.db import models


class HowItWorksGuide(models.Model):
    id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=255)
    department_id = models.IntegerField()
    guide_type = models.CharField(max_length=7, default="Task")
    video_path = models.CharField(max_length=500, null=True, blank=True)
    ppe = models.TextField(null=True, blank=True)
    materials = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=9, default="published")
    created_by = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    location_id = models.IntegerField(null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = "hiw_guides"


class HowItWorksSection(models.Model):
    id = models.AutoField(primary_key=True)
    guide = models.ForeignKey(HowItWorksGuide, on_delete=models.CASCADE, related_name="sections")
    sort_order = models.PositiveIntegerField()
    name = models.CharField(max_length=255)
    time_label = models.CharField(max_length=100, null=True, blank=True)
    responsible_by = models.CharField(max_length=150, null=True, blank=True)
    notes = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "hiw_sections"
        ordering = ["sort_order", "pk"]


class HowItWorksStep(models.Model):
    id = models.AutoField(primary_key=True)
    section = models.ForeignKey(HowItWorksSection, on_delete=models.CASCADE, related_name="steps")
    sort_order = models.PositiveIntegerField()
    instruction = models.TextField()

    class Meta:
        managed = False
        db_table = "hiw_steps"
        ordering = ["sort_order", "pk"]


class AcademyGuideUser(models.Model):
    name = models.CharField(max_length=250)
    email = models.CharField(max_length=250)
    industry = models.CharField(max_length=250, blank=True, null=True)
    location = models.CharField(max_length=250, blank=True, null=True)
    team = models.CharField(max_length=250, blank=True, null=True)
    role = models.CharField(max_length=250, blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'academy_guide_user'


class AcademyStepsStatus(models.Model):
    step_id = models.IntegerField()
    user_id = models.IntegerField()
    status = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'academy_steps_status'


class AccountOwner(models.Model):
    first_name = models.CharField(max_length=250)
    last_name = models.CharField(max_length=250)
    email = models.CharField(max_length=250)
    phone = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'account_owner'


class AccountOwnerShare(models.Model):
    account_id = models.IntegerField()
    owner_id = models.IntegerField()
    license_share = models.IntegerField()
    integration_share = models.IntegerField()
    extra_share = models.IntegerField()
    year = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'account_owner_share'


class AccountPartner(models.Model):
    first_name = models.CharField(max_length=250)
    last_name = models.CharField(max_length=250)
    email = models.CharField(max_length=250)
    phone = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'account_partner'


class AccountPartnerShare(models.Model):
    account_id = models.IntegerField()
    partner_id = models.IntegerField()
    license_share = models.IntegerField()
    integration_share = models.IntegerField()
    extra_share = models.IntegerField()
    year = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'account_partner_share'


class AccountRegion(models.Model):
    name = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'account_region'


class AccountRegionShare(models.Model):
    account_id = models.IntegerField()
    region_id = models.IntegerField()
    license_share = models.IntegerField()
    integration_share = models.IntegerField()
    extra_share = models.IntegerField()
    year = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'account_region_share'


class Accounts(models.Model):
    id = models.BigAutoField(primary_key=True)
    company = models.CharField(max_length=128)
    email = models.CharField(max_length=128, blank=True, null=True)
    phone = models.CharField(max_length=50, blank=True, null=True)
    address = models.TextField()
    company_name = models.CharField(max_length=255, blank=True, null=True)
    company_number = models.CharField(max_length=255, blank=True, null=True)
    website = models.CharField(max_length=250, blank=True, null=True)
    package = models.IntegerField(blank=True, null=True)
    amount = models.IntegerField(blank=True, null=True)
    renudate = models.DateField(blank=True, null=True)
    delete_acc = models.IntegerField()
    status = models.IntegerField()
    is_complimentary = models.IntegerField()
    authorized_by = models.IntegerField(blank=True, null=True)
    note = models.CharField(max_length=1000, blank=True, null=True)
    request_price = models.CharField(max_length=250, blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    landing_image = models.CharField(max_length=250, blank=True, null=True)
    is_online_account = models.IntegerField()
    onboarding_check = models.IntegerField()
    payment_option = models.CharField(max_length=250)
    organization_size = models.CharField(max_length=250, blank=True, null=True)
    language_translate = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'accounts'


class AccountsFiles(models.Model):
    account_id = models.IntegerField()
    type = models.CharField(max_length=5)
    section = models.CharField(max_length=250)
    link = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'accounts_files'


class Accreditation(models.Model):
    program_name = models.CharField(max_length=250)
    accreditation_body = models.CharField(max_length=250)
    validity_month = models.CharField(max_length=50)
    remainder = models.CharField(max_length=50)
    legally = models.CharField(max_length=50)
    certificate_required = models.CharField(max_length=50)
    account_id = models.IntegerField()
    brand_id = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    is_corporate = models.IntegerField()
    deleted = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'accreditation'


class AccreditationCertificateSetting(models.Model):
    accreditation_id = models.IntegerField(blank=True, null=True)
    first_sign = models.CharField(max_length=250, blank=True, null=True)
    first_sign_title = models.CharField(max_length=250, blank=True, null=True)
    second_sign = models.CharField(max_length=250, blank=True, null=True)
    second_sign_title = models.CharField(max_length=250, blank=True, null=True)
    second_sign_check = models.CharField(max_length=250, blank=True, null=True)
    logo = models.CharField(max_length=250, blank=True, null=True)
    date_format = models.IntegerField()
    signature_type_1 = models.IntegerField()
    first_digital_sign = models.CharField(max_length=1000, blank=True, null=True)
    signature_type_2 = models.IntegerField()
    second_digital_sign = models.CharField(max_length=1000, blank=True, null=True)
    first_sign_name_check = models.IntegerField(blank=True, null=True)
    second_sign_name_check = models.IntegerField(blank=True, null=True)
    background_image = models.CharField(max_length=250, blank=True, null=True)
    background_image_check = models.IntegerField(blank=True, null=True)
    cert_text_css = models.CharField(max_length=250, blank=True, null=True)
    font_color = models.CharField(max_length=250, blank=True, null=True)
    background_color = models.CharField(max_length=250, blank=True, null=True)
    text_check = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'accreditation_certificate_setting'


class AccreditationDepartment(models.Model):
    accred_id = models.IntegerField()
    dep_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'accreditation_department'


class AccreditationLinkedSessions(models.Model):
    sess_id = models.IntegerField()
    accreditation_id = models.IntegerField()
    rank = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'accreditation_linked_sessions'


class AccreditationProgram(models.Model):
    accred_id = models.IntegerField()
    prog_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'accreditation_program'


class AccreditationQuestions(models.Model):
    question_text = models.TextField()
    session_id = models.IntegerField()
    qtype = models.IntegerField(db_comment='5-upload video')
    image = models.CharField(max_length=255, blank=True, null=True)
    media_type = models.CharField(max_length=50)
    includes = models.CharField(max_length=255)
    times = models.CharField(max_length=15)
    user_id = models.CharField(max_length=50)
    is_true_false = models.CharField(max_length=11)

    class Meta:
        managed = False
        db_table = 'accreditation_questions'


class AccreditationQuestionsAnswers(models.Model):
    answer_text = models.TextField()
    answer_validity = models.IntegerField()
    question_id = models.IntegerField()
    user_id = models.IntegerField()
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'accreditation_questions_answers'


class AccreditationSessions(models.Model):
    user_id = models.IntegerField()
    brand_id = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    account_id = models.IntegerField(blank=True, null=True)
    is_corporate = models.IntegerField()
    ref = models.CharField(max_length=250, blank=True, null=True)
    title = models.TextField()
    description = models.TextField(blank=True, null=True)
    video_link = models.TextField(blank=True, null=True)
    times = models.CharField(max_length=250, blank=True, null=True)
    intro_video_check = models.IntegerField(blank=True, null=True)
    outro_video_check = models.IntegerField(blank=True, null=True)
    show_answers_on_fail = models.IntegerField()
    rank = models.IntegerField(blank=True, null=True)
    active = models.IntegerField()
    pdf_link = models.CharField(max_length=250, blank=True, null=True)
    pdf_link1 = models.CharField(max_length=250, blank=True, null=True)
    pdf_link2 = models.CharField(max_length=250, blank=True, null=True)
    pdf_link3 = models.CharField(max_length=250, blank=True, null=True)
    audio_link = models.CharField(max_length=250, blank=True, null=True)
    deleted = models.IntegerField()
    questions = models.IntegerField(blank=True, null=True)
    admin_verify = models.IntegerField()
    type = models.IntegerField(blank=True, null=True)
    verification_type = models.IntegerField()
    is_edit = models.IntegerField()
    session_preview = models.CharField(max_length=250, blank=True, null=True)
    learning_objects = models.CharField(max_length=250, blank=True, null=True)
    quiz = models.IntegerField(blank=True, null=True)
    session_icon = models.CharField(max_length=250, blank=True, null=True)
    force_timer = models.CharField(max_length=250, blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'accreditation_sessions'


class AccreditationUserDetail(models.Model):
    certified_date = models.DateTimeField()
    certificate_pdf = models.CharField(max_length=250, blank=True, null=True)
    accreditation_id = models.IntegerField()
    user_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'accreditation_user_detail'


class AdditionalServices(models.Model):
    account_id = models.IntegerField()
    type = models.CharField(max_length=11)
    item_id = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'additional_services'


class AdminEvaluation(models.Model):
    user_id = models.IntegerField()
    manager_id = models.IntegerField()
    program_id = models.IntegerField()
    date = models.IntegerField()
    manager_thoughts = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'admin_evaluation'


class AdsClick(models.Model):
    ad_id = models.IntegerField()
    emial = models.CharField(max_length=255, blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    details = models.TextField(blank=True, null=True)
    createdon = models.DateTimeField(blank=True, null=True)
    name = models.CharField(max_length=255)
    link = models.TextField()
    image = models.TextField()

    class Meta:
        managed = False
        db_table = 'ads_click'


class AdsManager(models.Model):
    title = models.CharField(max_length=255, blank=True, null=True)
    image = models.CharField(max_length=255, blank=True, null=True)
    url = models.TextField(blank=True, null=True)
    start_date = models.CharField(max_length=25, blank=True, null=True)
    enddate = models.CharField(max_length=25, blank=True, null=True)
    brand = models.IntegerField(blank=True, null=True)
    sessions = models.TextField()
    programs = models.TextField()
    is_active = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'ads_manager'


class AdvanceLinkedSessions(models.Model):
    sess_id = models.IntegerField()
    bootcamp_id = models.IntegerField()
    rank = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'advance_linked_sessions'


class AdvanceProgData(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField()
    brand_id = models.IntegerField()
    active = models.IntegerField()
    deleted = models.IntegerField()
    users = models.TextField(db_collation='latin1_swedish_ci', blank=True, null=True)
    dep_id = models.CharField(max_length=250, blank=True, null=True)
    needed_experience = models.IntegerField(blank=True, null=True)
    issue_date = models.DateTimeField(blank=True, null=True)
    user_id = models.IntegerField()
    ausers = models.TextField(db_collation='latin1_swedish_ci')
    uads = models.TextField(db_collation='latin1_swedish_ci')
    jobsec = models.IntegerField()
    for_sale = models.IntegerField(blank=True, null=True)
    approved = models.IntegerField(blank=True, null=True)
    prog_price = models.IntegerField()
    currency = models.CharField(max_length=250, blank=True, null=True)
    show_ads = models.IntegerField()
    banner = models.CharField(max_length=250, blank=True, null=True)
    quiz_type = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    rank = models.IntegerField()
    target_check = models.IntegerField(blank=True, null=True)
    account_id = models.IntegerField()
    is_corporate = models.IntegerField()
    is_lock = models.IntegerField()
    lock_duration = models.IntegerField(blank=True, null=True)
    interval_per_session = models.IntegerField(blank=True, null=True)
    session_unlock = models.IntegerField()
    certificate_required = models.CharField(max_length=3, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'advance_prog_data'

class AdvanceProgSort(models.Model):
    user_id = models.IntegerField()
    pid = models.IntegerField()
    sort = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'advance_prog_sort'


class AdvanceProgramAssign(models.Model):
    advance_program_id = models.IntegerField()
    dep_id = models.IntegerField()
    program_id = models.TextField()

    class Meta:
        managed = False
        db_table = 'advance_program_assign'


class AdvanceProgress(models.Model):
    user_id = models.IntegerField()
    session_id = models.IntegerField()
    status = models.IntegerField()
    created = models.DateTimeField()
    attempts = models.IntegerField()
    score = models.CharField(max_length=25, blank=True, null=True)
    flagit = models.IntegerField(blank=True, null=True)
    retake = models.IntegerField(blank=True, null=True)
    pending = models.IntegerField(blank=True, null=True)
    reviewd = models.IntegerField(blank=True, null=True)
    bootcamp_id = models.IntegerField()
    success = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)
    flagtime = models.CharField(max_length=250, blank=True, null=True)
    verify_by = models.IntegerField(blank=True, null=True)
    verification_date = models.IntegerField(blank=True, null=True)
    by_app = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'advance_progress'


class AdvanceSessionTargetDate(models.Model):
    program_id = models.IntegerField()
    session_id = models.IntegerField()
    date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'advance_session_target_date'


class AdvanceSessions(models.Model):
    ref = models.CharField(max_length=250, blank=True, null=True)
    title = models.TextField(db_collation='utf8mb3_general_ci')
    description = models.TextField(db_collation='utf8mb3_general_ci')
    learning_objects = models.TextField(blank=True, null=True)
    session_preview = models.CharField(max_length=128, db_collation='utf8mb3_general_ci', blank=True, null=True)
    pdf_link = models.CharField(max_length=128, db_collation='utf8mb3_general_ci', blank=True, null=True)
    video_link = models.TextField(db_collation='utf8mb3_general_ci', blank=True, null=True)
    deleted = models.IntegerField()
    active = models.IntegerField()
    brand_id = models.IntegerField()
    step_nb = models.IntegerField()
    times = models.CharField(max_length=255)
    pdf_link1 = models.CharField(max_length=500, blank=True, null=True)
    pdf_link2 = models.CharField(max_length=500, blank=True, null=True)
    audio_link = models.CharField(max_length=255, blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    quiz = models.IntegerField(blank=True, null=True)
    show_answers_on_fail = models.IntegerField(blank=True, null=True)
    pdf_link3 = models.CharField(max_length=500, blank=True, null=True)
    type = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)
    force_timer = models.CharField(max_length=250, blank=True, null=True)
    session_icon = models.CharField(max_length=250, blank=True, null=True)
    verification_type = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    intro_video_check = models.IntegerField(blank=True, null=True)
    outro_video_check = models.IntegerField(blank=True, null=True)
    questions = models.IntegerField(blank=True, null=True)
    admin_verify = models.IntegerField()
    account_id = models.IntegerField()
    is_corporate = models.IntegerField()
    is_edit = models.IntegerField()
    is_video_subtitle = models.IntegerField(db_comment='0-NO | 1-Yes\t')
    default_language = models.IntegerField(blank=True, null=True)
    second_language = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'advance_sessions'


class AdvanceSessionsHistoryLog(models.Model):
    advance_sess_id = models.IntegerField(db_comment='table - advance_sessions')
    user_id = models.IntegerField(db_comment='who change it')
    ref = models.CharField(max_length=250, blank=True, null=True)
    title = models.TextField(blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    verification_type = models.IntegerField(blank=True, null=True)
    video_link = models.TextField(blank=True, null=True)
    times = models.CharField(max_length=255, blank=True, null=True)
    pdf_link1 = models.CharField(max_length=1000, blank=True, null=True)
    pdf_link2 = models.CharField(max_length=1000, blank=True, null=True)
    pdf_link3 = models.CharField(max_length=500, blank=True, null=True)
    audio_link = models.CharField(max_length=255, blank=True, null=True)
    pdf_link = models.CharField(max_length=1000, blank=True, null=True)
    show_answers_on_fail = models.IntegerField(blank=True, null=True)
    intro_video_check = models.IntegerField(blank=True, null=True)
    outro_video_check = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'advance_sessions_history_log'


class AdvanceTargetValue(models.Model):
    program_id = models.IntegerField()
    target = models.IntegerField()
    date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'advance_target_value'


class AdvancedProgramCertificateSetting(models.Model):
    program_id = models.IntegerField(blank=True, null=True)
    first_sign = models.CharField(max_length=250, blank=True, null=True)
    first_sign_title = models.CharField(max_length=250, blank=True, null=True)
    second_sign = models.CharField(max_length=250, blank=True, null=True)
    second_sign_title = models.CharField(max_length=250, blank=True, null=True)
    second_sign_check = models.CharField(max_length=250, blank=True, null=True)
    logo = models.CharField(max_length=250, blank=True, null=True)
    date_format = models.IntegerField()
    signature_type_1 = models.IntegerField()
    first_digital_sign = models.CharField(max_length=1000, blank=True, null=True)
    signature_type_2 = models.IntegerField()
    second_digital_sign = models.CharField(max_length=1000, blank=True, null=True)
    first_sign_name_check = models.IntegerField(blank=True, null=True)
    second_sign_name_check = models.IntegerField(blank=True, null=True)
    background_image = models.CharField(max_length=250, blank=True, null=True)
    background_image_check = models.IntegerField(blank=True, null=True)
    cert_text_css = models.CharField(max_length=250, blank=True, null=True)
    font_color = models.CharField(max_length=250, blank=True, null=True)
    background_color = models.CharField(max_length=250, blank=True, null=True)
    text_check = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'advanced_program_certificate_setting'


class AiUsageLogs(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    model = models.CharField(max_length=50, blank=True, null=True)
    input_tokens = models.IntegerField(blank=True, null=True)
    output_tokens = models.IntegerField(blank=True, null=True)
    total_tokens = models.IntegerField(blank=True, null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=6, blank=True, null=True)
    credits_used = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'ai_usage_logs'


class Apointments(models.Model):
    todoid = models.IntegerField()
    whappen = models.CharField(max_length=20)
    strat = models.CharField(max_length=20)
    end = models.CharField(max_length=20)
    title = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = 'apointments'


class AppSettings(models.Model):
    account_id = models.IntegerField()
    brand_id = models.IntegerField(blank=True, null=True)
    title = models.CharField(max_length=250, blank=True, null=True)
    academy_icon = models.CharField(max_length=250, blank=True, null=True)
    login_background_color = models.CharField(max_length=50, blank=True, null=True)
    login_button_background_color = models.CharField(max_length=250, blank=True, null=True)
    login_font_color = models.CharField(max_length=250, blank=True, null=True)
    login_image = models.CharField(max_length=250, blank=True, null=True)
    menu_background_color = models.CharField(max_length=50, blank=True, null=True)
    menu_icon_color = models.CharField(max_length=50, blank=True, null=True)
    menu_font_color = models.CharField(max_length=250, blank=True, null=True)
    font_color = models.CharField(max_length=50, blank=True, null=True)
    onesignal_app_id = models.TextField(blank=True, null=True, db_comment='One signal app id for a pushnotification (Each app)')
    onesignal_api_key = models.TextField(blank=True, null=True, db_comment='One signal app api key for a pushnotification (Each app) ')
    updated_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField()
    app_store_id = models.CharField(max_length=50, blank=True, null=True, db_comment='deeplink')
    android_package_name = models.TextField(blank=True, null=True, db_comment='deeplink')
    ios_verification_url = models.TextField(blank=True, null=True, db_comment='deeplink')
    android_verification_url = models.TextField(blank=True, null=True, db_comment='deeplink')
    font_familiy = models.TextField()
    background_color = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'app_settings'


class ApplyLeave(models.Model):
    user_id = models.IntegerField()
    reason = models.CharField(max_length=250)
    apply_date = models.DateTimeField()
    image_url = models.CharField(max_length=250)
    apply_date_from = models.DateTimeField(blank=True, null=True)
    apply_date_to = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'apply_leave'


class Archives(models.Model):
    name = models.CharField(max_length=25)
    user_id = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'archives'


class AssignAdvanceProgramToDepartment(models.Model):
    dep_id = models.IntegerField()
    advance_program_id = models.IntegerField()
    program_id = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'assign_advance_program_to_department'


class AssignAllergensItem(models.Model):
    item_id = models.IntegerField()
    allergen_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'assign_allergens_item'


class AssignByLocations(models.Model):
    program_id = models.IntegerField()
    location_id = models.IntegerField()
    type = models.CharField(max_length=19, blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'assign_by_locations'


class AssignCompanyExtraToAccount(models.Model):
    account_id = models.IntegerField()
    company_extra_id = models.IntegerField()
    brand_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'assign_company_extra_to_account'


class AssignCompanyFeatureToAccount(models.Model):
    account_id = models.IntegerField()
    company_feature_id = models.IntegerField()
    brand_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'assign_company_feature_to_account'


class AssignCompanyIntegrationToAccount(models.Model):
    account_id = models.IntegerField()
    company_integration_id = models.IntegerField()
    brand_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'assign_company_integration_to_account'


class AssignCorporateSession(models.Model):
    location_id = models.IntegerField()
    session_id = models.IntegerField()
    type = models.CharField(max_length=11)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'assign_corporate_session'


class AssignEvaluationOnDemand(models.Model):
    evaluation_id = models.IntegerField()
    dep_id = models.IntegerField()
    program_ids = models.TextField()

    class Meta:
        managed = False
        db_table = 'assign_evaluation_on_demand'


class AssignHandbookByLocation(models.Model):
    handbook_id = models.IntegerField()
    location_id = models.IntegerField()
    date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'assign_handbook_by_location'


class AssignOnboardingPrograms(models.Model):
    dep_id = models.IntegerField(blank=True, null=True)
    program_id = models.TextField()
    onboarding_program_id = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'assign_onboarding_programs'


class AssignOnboardingSessions(models.Model):
    program_id = models.IntegerField()
    session_id = models.IntegerField()
    rank = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'assign_onboarding_sessions'


class AssignSessionsByLocations(models.Model):
    session_id = models.IntegerField()
    location_id = models.IntegerField()
    type = models.CharField(max_length=13, blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'assign_sessions_by_locations'


class AttachmentAssgin(models.Model):
    attachment_id = models.IntegerField()
    session_id = models.IntegerField()
    session_type = models.CharField(max_length=11, blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'attachment_assgin'


class Attachments(models.Model):
    user_id = models.IntegerField()
    location_id = models.IntegerField()
    brand_id = models.IntegerField(blank=True, null=True)
    title = models.CharField(max_length=250)
    ref = models.CharField(max_length=50)
    policy_scope_check = models.IntegerField(blank=True, null=True)
    policy_scope = models.TextField(blank=True, null=True)
    standards_check = models.IntegerField(blank=True, null=True)
    steps_check = models.IntegerField(blank=True, null=True)
    steps = models.TextField(blank=True, null=True)
    standards = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=8, blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'attachments'


class AutoCreateAcademySteps(models.Model):
    steps = models.CharField(max_length=255)
    sub_step = models.IntegerField(blank=True, null=True)
    description = models.TextField()

    class Meta:
        managed = False
        db_table = 'auto_create_academy_steps'


class BankDetail(models.Model):
    user_id = models.IntegerField()
    account_id = models.IntegerField()
    number = models.CharField(max_length=250)
    account_name = models.CharField(max_length=250)
    bank_name = models.CharField(max_length=250)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'bank_detail'


class BdayImages(models.Model):
    image = models.TextField()
    brand_id = models.IntegerField(blank=True, null=True)
    default_c = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'bday_images'


class BirthdayCardSettings(models.Model):
    brand_id = models.IntegerField()
    image = models.CharField(max_length=250)
    first_line_text = models.CharField(max_length=250, blank=True, null=True)
    second_line_text = models.CharField(max_length=250, blank=True, null=True)
    first_line_css = models.CharField(max_length=250, blank=True, null=True)
    second_line_css = models.CharField(max_length=250, blank=True, null=True)
    background_color = models.CharField(max_length=50, blank=True, null=True)
    font_color = models.CharField(max_length=50, blank=True, null=True)
    show_bottom_image = models.IntegerField(db_comment='0-Hide | 1-Show')

    class Meta:
        managed = False
        db_table = 'birthday_card_settings'


class BirthdayCommentReactions(models.Model):
    user_id = models.IntegerField()
    comment_id = models.IntegerField()
    reaction = models.CharField(max_length=10)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'birthday_comment_reactions'
        unique_together = (('user_id', 'comment_id'),)


class BirthdayComments(models.Model):
    user_id = models.IntegerField()
    comment_id = models.IntegerField(blank=True, null=True)
    birthday_user_id = models.IntegerField()
    comment = models.TextField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'birthday_comments'


class BootcampData(models.Model):
    title = models.CharField(max_length=64)
    description = models.TextField(blank=True, null=True)
    needed_experience = models.IntegerField()
    brand_id = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    active = models.IntegerField()
    deleted = models.IntegerField()
    user_id = models.IntegerField()
    image = models.CharField(max_length=250, blank=True, null=True)
    video_link = models.CharField(max_length=250, blank=True, null=True)
    exam1 = models.IntegerField()
    exam1_icon = models.CharField(max_length=250, blank=True, null=True)
    exam2_icon = models.CharField(max_length=250, blank=True, null=True)
    account_id = models.IntegerField()
    is_corporate = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'bootcamp_data'


class BootcampExamUserAnswer(models.Model):
    user_id = models.IntegerField()
    question = models.IntegerField()
    answer = models.CharField(max_length=250)
    bootcamp_id = models.IntegerField()
    exam_type = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'bootcamp_exam_user_answer'


class BootcampLinkedSessions(models.Model):
    sess_id = models.IntegerField()
    bootcamp_id = models.IntegerField()
    rank = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'bootcamp_linked_sessions'


class BootcampQuestions(models.Model):
    question_text = models.TextField()
    session_id = models.IntegerField()
    qtype = models.IntegerField(db_comment='5-upload video')
    image = models.CharField(max_length=255, blank=True, null=True)
    media_type = models.CharField(max_length=50)
    includes = models.CharField(max_length=255)
    times = models.CharField(max_length=15)
    user_id = models.CharField(max_length=50)
    is_true_false = models.CharField(max_length=11)

    class Meta:
        managed = False
        db_table = 'bootcamp_questions'


class BootcampQuestionsAdv(models.Model):
    question_text = models.TextField()
    session_id = models.IntegerField()
    qtype = models.IntegerField()
    image = models.CharField(max_length=255, db_collation='latin1_swedish_ci', blank=True, null=True)
    media_type = models.CharField(max_length=50)
    includes = models.CharField(max_length=255, db_collation='latin1_swedish_ci')
    times = models.CharField(max_length=15, db_collation='latin1_swedish_ci')
    user_id = models.CharField(max_length=50)
    is_true_false = models.CharField(max_length=11)

    class Meta:
        managed = False
        db_table = 'bootcamp_questions_adv'


class BootcampQuestionsAnswers(models.Model):
    answer_text = models.TextField()
    answer_validity = models.IntegerField()
    question_id = models.IntegerField()
    user_id = models.IntegerField()
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'bootcamp_questions_answers'


class BootcampQuestionsAnswersAdv(models.Model):
    answer_text = models.TextField()
    answer_validity = models.IntegerField()
    question_id = models.IntegerField()
    user_id = models.IntegerField()
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'bootcamp_questions_answers_adv'


class BootcampSessions(models.Model):
    ref = models.CharField(max_length=250, blank=True, null=True)
    title = models.TextField()
    description = models.TextField()
    learning_objects = models.TextField(blank=True, null=True)
    session_preview = models.CharField(max_length=128, blank=True, null=True)
    pdf_link = models.CharField(max_length=1000, blank=True, null=True)
    video_link = models.TextField(blank=True, null=True)
    deleted = models.IntegerField()
    active = models.IntegerField()
    brand_id = models.IntegerField()
    step_nb = models.IntegerField()
    times = models.CharField(max_length=255)
    pdf_link1 = models.CharField(max_length=1000, blank=True, null=True)
    pdf_link2 = models.CharField(max_length=1000, blank=True, null=True)
    audio_link = models.CharField(max_length=255, blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    quiz = models.IntegerField(blank=True, null=True)
    show_answers_on_fail = models.IntegerField(blank=True, null=True)
    pdf_link3 = models.CharField(max_length=500, blank=True, null=True)
    type = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)
    session_icon = models.CharField(max_length=250, blank=True, null=True)
    force_timer = models.TextField(blank=True, null=True)
    verification_type = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    intro_video_check = models.IntegerField(blank=True, null=True)
    outro_video_check = models.IntegerField(blank=True, null=True)
    questions = models.IntegerField(blank=True, null=True)
    admin_verify = models.IntegerField()
    account_id = models.IntegerField()
    is_corporate = models.IntegerField()
    is_edit = models.IntegerField()
    is_video_subtitle = models.IntegerField(db_comment='0-NO | 1-Yes')
    default_language = models.IntegerField(blank=True, null=True)
    second_language = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'bootcamp_sessions'


class BootcampSessionsHistoryLog(models.Model):
    bootcamp_sess_id = models.IntegerField(db_comment='table - bootcamp_sessions')
    user_id = models.IntegerField(db_comment='who change it')
    ref = models.CharField(max_length=250, blank=True, null=True)
    title = models.TextField(blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    verification_type = models.IntegerField(blank=True, null=True)
    video_link = models.TextField(blank=True, null=True)
    times = models.CharField(max_length=255, blank=True, null=True)
    pdf_link1 = models.CharField(max_length=1000, blank=True, null=True)
    pdf_link2 = models.CharField(max_length=1000, blank=True, null=True)
    pdf_link3 = models.CharField(max_length=500, blank=True, null=True)
    audio_link = models.CharField(max_length=255, blank=True, null=True)
    pdf_link = models.CharField(max_length=1000, blank=True, null=True)
    show_answers_on_fail = models.IntegerField(blank=True, null=True)
    intro_video_check = models.IntegerField(blank=True, null=True)
    outro_video_check = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'bootcamp_sessions_history_log'


class BrandDepartments(models.Model):
    dep_name = models.TextField()
    brand_id = models.IntegerField(blank=True, null=True)
    active = models.SmallIntegerField()
    deleted = models.IntegerField()
    user_id = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    account_id = models.IntegerField()
    is_corporate = models.IntegerField()
    step_nb = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'brand_departments'


class BrandMission(models.Model):
    brand_id = models.IntegerField()
    title = models.TextField(blank=True, null=True)
    content = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'brand_mission'


class BrandValues(models.Model):
    brand_id = models.IntegerField()
    title = models.TextField(blank=True, null=True)
    content = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'brand_values'


class BrandVision(models.Model):
    brand_id = models.IntegerField()
    title = models.TextField(blank=True, null=True)
    content = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'brand_vision'


class BrandsData(models.Model):
    id = models.BigAutoField(primary_key=True)
    brand_name = models.CharField(max_length=100, blank=True, null=True)
    account_id = models.BigIntegerField(blank=True, null=True)
    logo = models.CharField(max_length=100, blank=True, null=True)
    background_img = models.CharField(max_length=64, blank=True, null=True)
    header_background_color = models.CharField(max_length=16, blank=True, null=True)
    active = models.IntegerField()
    add_date = models.IntegerField(blank=True, null=True)
    activation_date = models.IntegerField(blank=True, null=True)
    active_until = models.CharField(max_length=50)
    delete_brand = models.IntegerField()
    cover_image = models.CharField(max_length=500, blank=True, null=True)
    orientation_description = models.TextField(blank=True, null=True)
    program_description = models.TextField(blank=True, null=True)
    advance_description = models.TextField(blank=True, null=True)
    product_description = models.TextField(blank=True, null=True)
    mvv_description = models.TextField(blank=True, null=True)
    orientation_title = models.CharField(max_length=250, blank=True, null=True)
    program_title = models.CharField(max_length=250, blank=True, null=True)
    product_title = models.CharField(max_length=250, blank=True, null=True)
    advance_title = models.CharField(max_length=250, blank=True, null=True)
    mvv_title = models.TextField(blank=True, null=True)
    onboarding_title = models.CharField(max_length=250, blank=True, null=True)
    onboarding_description = models.CharField(max_length=250, blank=True, null=True)
    font_color = models.CharField(max_length=250, blank=True, null=True)
    icon_color = models.CharField(max_length=250, blank=True, null=True)
    box_image = models.CharField(max_length=250, blank=True, null=True)
    chat_box_color = models.CharField(max_length=250, blank=True, null=True)
    chat_image = models.CharField(max_length=250, blank=True, null=True)
    image_mask = models.CharField(max_length=250, blank=True, null=True)
    rating = models.CharField(max_length=250)
    renew_date = models.DateTimeField(blank=True, null=True)
    image_type = models.CharField(max_length=250, blank=True, null=True)
    email_image = models.CharField(max_length=250, blank=True, null=True)
    email_image_check = models.CharField(max_length=50, blank=True, null=True)
    login_background_image = models.TextField(blank=True, null=True)
    login_name = models.TextField(blank=True, null=True)
    custom_app = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'brands_data'


class CarryForward(models.Model):
    user_id = models.IntegerField()
    year_from = models.IntegerField()
    year_to = models.IntegerField()
    carried_days = models.DecimalField(max_digits=5, decimal_places=2)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'carry_forward'


class CertificateSetting(models.Model):
    first_sign = models.CharField(max_length=250, blank=True, null=True)
    first_sign_title = models.CharField(max_length=250, blank=True, null=True)
    second_sign = models.CharField(max_length=250, blank=True, null=True)
    second_sign_title = models.CharField(max_length=250, blank=True, null=True)
    second_sign_check = models.CharField(max_length=250, blank=True, null=True)
    logo = models.CharField(max_length=250, blank=True, null=True)
    date_format = models.IntegerField()
    signature_type_1 = models.IntegerField()
    first_digital_sign = models.CharField(max_length=1000, blank=True, null=True)
    signature_type_2 = models.IntegerField()
    second_digital_sign = models.CharField(max_length=1000, blank=True, null=True)
    first_sign_name_check = models.IntegerField(blank=True, null=True)
    second_sign_name_check = models.IntegerField(blank=True, null=True)
    background_image = models.CharField(max_length=250, blank=True, null=True)
    background_image_check = models.IntegerField(blank=True, null=True)
    cert_text_css = models.CharField(max_length=250, blank=True, null=True)
    font_color = models.CharField(max_length=250, blank=True, null=True)
    background_color = models.CharField(max_length=250, blank=True, null=True)
    text_check = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    brand_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'certificate_setting'


class CertificateStatusHistory(models.Model):
    program_id = models.IntegerField()
    user_id = models.IntegerField()
    status = models.SmallIntegerField()
    reason = models.CharField(max_length=255, blank=True, null=True)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'certificate_status_history'


class Chat(models.Model):
    from_field = models.CharField(db_column='from', max_length=255)  # Field renamed because it was a Python reserved word.
    to = models.CharField(max_length=255)
    message = models.TextField()
    sent = models.DateTimeField()
    recd = models.PositiveIntegerField()

    class Meta:
        managed = False
        db_table = 'chat'


class ChatMessage(models.Model):
    user_id = models.IntegerField()
    task_id = models.IntegerField()
    message = models.TextField()
    status = models.IntegerField(blank=True, null=True)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'chat_message'


class Checklist(models.Model):
    location_id = models.IntegerField(blank=True, null=True)
    brand_id = models.IntegerField(blank=True, null=True)
    name = models.CharField(max_length=255, blank=True, null=True)
    program_responsible_user_id = models.IntegerField(blank=True, null=True)
    status = models.IntegerField(db_comment='0-pending, 1-active, 3-delete')
    ip = models.CharField(max_length=255, blank=True, null=True)
    latitude = models.CharField(max_length=255, blank=True, null=True)
    longitude = models.CharField(max_length=255, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    createdby = models.IntegerField(db_column='createdBy', blank=True, null=True)  # Field name made lowercase.
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'checklist'


class ChecklistFiles(models.Model):
    checklist_task_id = models.IntegerField(blank=True, null=True)
    checklist_task_performed_id = models.IntegerField(blank=True, null=True)
    type = models.IntegerField(db_comment='1:image;2:video')
    upload_path = models.TextField(blank=True, null=True)
    file_name = models.TextField()
    status = models.IntegerField(db_comment='0:pending,1:active,2:deleted')
    createddate = models.IntegerField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'checklist_files'


class ChecklistInstances(models.Model):
    template = models.ForeignKey('ChecklistTemplates', models.DO_NOTHING, blank=True, null=True)
    schedule = models.ForeignKey('ChecklistSchedules', models.DO_NOTHING, blank=True, null=True)
    assigned_user_id = models.IntegerField(blank=True, null=True)
    business_date = models.DateField(blank=True, null=True)
    status = models.CharField(max_length=11, blank=True, null=True)
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    device = models.CharField(max_length=255, blank=True, null=True)
    started_lat = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    started_lng = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    completed_lat = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    completed_lng = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_instances'


class ChecklistItemOptions(models.Model):
    item_id = models.IntegerField()
    option_text = models.CharField(max_length=255)
    option_value = models.CharField(max_length=100, blank=True, null=True)
    score = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    color = models.CharField(max_length=20, blank=True, null=True)
    icon = models.CharField(max_length=50, blank=True, null=True)
    jump_to_item_id = models.IntegerField(blank=True, null=True)
    is_fail = models.IntegerField(blank=True, null=True)
    sort_order = models.IntegerField(blank=True, null=True)
    status = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_item_options'


class ChecklistItems(models.Model):
    template = models.ForeignKey('ChecklistTemplates', models.DB_CASCADE)
    parent_item_id = models.IntegerField(blank=True, null=True)
    sort_order = models.IntegerField(blank=True, null=True)
    label = models.CharField(max_length=500)
    placeholder = models.CharField(max_length=255, blank=True, null=True)
    helper_text = models.TextField(blank=True, null=True)
    item_type = models.CharField(max_length=9, blank=True, null=True)
    is_required = models.IntegerField(blank=True, null=True)
    allow_comment = models.IntegerField(blank=True, null=True)
    allow_photo = models.IntegerField(blank=True, null=True)
    allow_attachment = models.IntegerField(blank=True, null=True)
    allow_video = models.IntegerField(blank=True, null=True)
    capture_gps = models.IntegerField(blank=True, null=True)
    allow_multiple = models.IntegerField(blank=True, null=True)
    allow_other = models.IntegerField(blank=True, null=True)
    shuffle_options = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_items'


class ChecklistLabel(models.Model):
    label_name = models.CharField(max_length=255, blank=True, null=True)
    department_id = models.IntegerField(blank=True, null=True)
    expiry_day = models.IntegerField(blank=True, null=True)
    expiry_date = models.DateField(blank=True, null=True)
    createdby = models.IntegerField(db_column='createdBy', blank=True, null=True)  # Field name made lowercase.
    createddate = models.IntegerField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate', blank=True, null=True)  # Field name made lowercase.
    status = models.IntegerField(db_comment='0-pending, 1-active, 2-delete')

    class Meta:
        managed = False
        db_table = 'checklist_label'


class ChecklistLabelPrograms(models.Model):
    checklist_label_id = models.IntegerField(blank=True, null=True)
    programs_id = models.IntegerField(blank=True, null=True)
    status = models.IntegerField(db_comment='0-pending, 1-active, 2-delete')
    createddate = models.IntegerField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'checklist_label_programs'


class ChecklistLogs(models.Model):
    instance_id = models.IntegerField(blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    action = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_logs'


class ChecklistMedia(models.Model):
    response = models.ForeignKey('ChecklistResponses', models.DB_CASCADE, blank=True, null=True)
    media_type = models.CharField(max_length=5, blank=True, null=True)
    file_name = models.CharField(max_length=255, blank=True, null=True)
    file_path = models.CharField(max_length=500, blank=True, null=True)
    uploaded_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_media'


class ChecklistResponses(models.Model):
    instance = models.ForeignKey(ChecklistInstances, models.DB_CASCADE, blank=True, null=True)
    item = models.ForeignKey(ChecklistItems, models.DO_NOTHING, blank=True, null=True)
    completed_by = models.IntegerField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    value = models.TextField(blank=True, null=True)
    comment = models.TextField(blank=True, null=True)
    flagged = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_responses'


class ChecklistSchedules(models.Model):
    template = models.ForeignKey('ChecklistTemplates', models.DB_CASCADE)
    role_id = models.IntegerField(blank=True, null=True)
    assigned_user_id = models.IntegerField(blank=True, null=True)
    days_of_week = models.CharField(max_length=30, blank=True, null=True)
    due_time = models.TimeField(blank=True, null=True)
    reminder_offset_minutes = models.IntegerField(blank=True, null=True)
    timezone = models.CharField(max_length=100, blank=True, null=True)
    is_active = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_schedules'


class ChecklistSections(models.Model):
    template_id = models.IntegerField()
    section_id = models.IntegerField(blank=True, null=True)
    title = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    sort_order = models.IntegerField(blank=True, null=True)
    icon = models.CharField(max_length=50, blank=True, null=True)
    color = models.CharField(max_length=20, blank=True, null=True)
    is_collapsed = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_sections'


class ChecklistSetting(models.Model):
    user_id = models.PositiveIntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    brand_id = models.IntegerField(blank=True, null=True)
    ip = models.CharField(max_length=255, blank=True, null=True)
    latitude = models.CharField(max_length=255, blank=True, null=True)
    longitude = models.CharField(max_length=255, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'checklist_setting'


class ChecklistTask(models.Model):
    checklist_id = models.IntegerField(blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    brand_id = models.IntegerField(blank=True, null=True)
    task = models.CharField(max_length=255, blank=True, null=True)
    department_id = models.IntegerField(blank=True, null=True)
    program_id = models.IntegerField(blank=True, null=True)
    session_id = models.IntegerField(blank=True, null=True)
    response_type = models.TextField(blank=True, null=True, db_comment='1:text,2:images,3:video')
    when = models.IntegerField(db_comment='1:Daily,2:Weekly,3:Monthly')
    completion_time = models.CharField(max_length=255, blank=True, null=True)
    createddate = models.IntegerField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate', blank=True, null=True)  # Field name made lowercase.
    status = models.IntegerField(db_comment='0-pending, 1-active, 3-delete')

    class Meta:
        managed = False
        db_table = 'checklist_task'


class ChecklistTaskPerformed(models.Model):
    checklist_id = models.IntegerField()
    checklist_task_id = models.IntegerField(blank=True, null=True)
    task_completed_at = models.IntegerField(blank=True, null=True)
    task_completed_date = models.DateField(blank=True, null=True)
    task_text_response = models.TextField(blank=True, null=True)
    is_closed = models.IntegerField()
    createddate = models.IntegerField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'checklist_task_performed'


class ChecklistTaskWhenPerform(models.Model):
    location_id = models.IntegerField(blank=True, null=True)
    brand_id = models.IntegerField(blank=True, null=True)
    type = models.IntegerField(db_comment='1:daily,2:weekly,3:monthly')
    checklist_task_id = models.IntegerField()
    weekly_day = models.TextField(blank=True, null=True)
    monthly_date = models.TextField(blank=True, null=True)
    createddate = models.IntegerField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'checklist_task_when_perform'


class ChecklistTemplateAssignments(models.Model):
    template_id = models.PositiveIntegerField()
    brand_id = models.PositiveIntegerField(blank=True, null=True)
    country_id = models.PositiveIntegerField(blank=True, null=True)
    location_id = models.PositiveIntegerField(blank=True, null=True)
    department_id = models.PositiveIntegerField(blank=True, null=True)
    program_id = models.PositiveIntegerField(blank=True, null=True)
    role_id = models.PositiveIntegerField(blank=True, null=True)
    user_id = models.PositiveIntegerField(blank=True, null=True)
    is_active = models.IntegerField()
    created_by = models.PositiveIntegerField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_template_assignments'


class ChecklistTemplateSettings(models.Model):
    template_id = models.IntegerField()
    allow_comment = models.IntegerField(blank=True, null=True)
    allow_attachment = models.IntegerField(blank=True, null=True)
    allow_photo = models.IntegerField(blank=True, null=True)
    allow_video = models.IntegerField(blank=True, null=True)
    require_signature = models.IntegerField(blank=True, null=True)
    require_gps = models.IntegerField(blank=True, null=True)
    allow_save_draft = models.IntegerField(blank=True, null=True)
    allow_skip = models.IntegerField(blank=True, null=True)
    reminder_minutes = models.IntegerField(blank=True, null=True)
    pass_percentage = models.IntegerField(blank=True, null=True)
    max_duration = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_template_settings'


class ChecklistTemplates(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    department_id = models.IntegerField(blank=True, null=True)
    checklist_type = models.CharField(max_length=10, blank=True, null=True)
    theme_color = models.CharField(max_length=250, blank=True, null=True)
    time = models.IntegerField(blank=True, null=True)
    version = models.IntegerField(blank=True, null=True)
    is_active = models.IntegerField(blank=True, null=True)
    created_by = models.IntegerField()
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'checklist_templates'


class CommentLikes(models.Model):
    comment_id = models.IntegerField()
    user_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'comment_likes'


class CommentReactions(models.Model):
    user_id = models.IntegerField()
    comment_id = models.IntegerField()
    reaction_type = models.CharField(max_length=20, db_collation='utf8mb4_bin')
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'comment_reactions'


class CompanyExtraFeature(models.Model):
    title = models.CharField(max_length=250)
    price = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'company_extra_feature'


class CompanyFeatures(models.Model):
    title = models.CharField(max_length=250)
    price = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'company_features'


class CompanyHandbook(models.Model):
    title = models.CharField(max_length=250, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    description_franchise = models.TextField(blank=True, null=True)
    users = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=3, blank=True, null=True)
    type = models.CharField(max_length=50, blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    brand_id = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    is_created_by_master = models.IntegerField()
    is_handbook_franchise = models.CharField(max_length=9)

    class Meta:
        managed = False
        db_table = 'company_handbook'


class CompanyHandbookFiles(models.Model):
    handbook_id = models.IntegerField()
    title = models.CharField(max_length=250, blank=True, null=True)
    file_name = models.CharField(max_length=250, blank=True, null=True)
    icon = models.CharField(max_length=250, blank=True, null=True)
    created_at = models.DateTimeField()
    type = models.CharField(max_length=9)
    media_type = models.CharField(max_length=250)
    assign_type = models.IntegerField(blank=True, null=True, db_comment='1-department 2-program 3-users ')

    class Meta:
        managed = False
        db_table = 'company_handbook_files'


class CompanyHandbookFilesAssignDepartment(models.Model):
    file_id = models.IntegerField()
    dep_id = models.IntegerField(blank=True, null=True, db_comment='when type-1')
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate')  # Field name made lowercase.
    status = models.IntegerField(db_comment='0-inactive 1-Active 2-Delete')

    class Meta:
        managed = False
        db_table = 'company_handbook_files_assign_department'


class CompanyHandbookFilesAssignProgram(models.Model):
    file_id = models.IntegerField()
    program_id = models.IntegerField(blank=True, null=True, db_comment='when type-2')
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate')  # Field name made lowercase.
    status = models.IntegerField(db_comment='0-inactive 1-Active 2-Delete')

    class Meta:
        managed = False
        db_table = 'company_handbook_files_assign_program'


class CompanyHandbookFilesAssignUser(models.Model):
    file_id = models.IntegerField()
    user_id = models.IntegerField(blank=True, null=True, db_comment='when type-3')
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate')  # Field name made lowercase.
    status = models.IntegerField(db_comment='0-inactive 1-Active 2-Delete')

    class Meta:
        managed = False
        db_table = 'company_handbook_files_assign_user'


class CompanyHandbookImages(models.Model):
    file_id = models.IntegerField()
    image = models.TextField()

    class Meta:
        managed = False
        db_table = 'company_handbook_images'


class CompanyIntegration(models.Model):
    title = models.CharField(max_length=250)
    price = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'company_integration'


class CompanyLavel(models.Model):
    title = models.CharField(max_length=250)
    price = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'company_lavel'


class CompanyTraining(models.Model):
    title = models.CharField(max_length=250)
    price = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'company_training'


class ComplimentoryAccountReason(models.Model):
    account_id = models.IntegerField()
    reason = models.TextField()
    date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'complimentory_account_reason'


class ComposeEmailCheck(models.Model):
    user_type_id = models.IntegerField()
    location_id = models.IntegerField()
    status = models.CharField(max_length=11)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'compose_email_check'


class ConCom(models.Model):
    user_id = models.IntegerField()
    status = models.IntegerField()
    subject = models.CharField(max_length=255)
    sdate = models.DateTimeField(blank=True, null=True)
    content = models.TextField()
    ctype = models.CharField(max_length=11)
    sender = models.IntegerField()
    rescind = models.IntegerField()
    rescind_desc = models.TextField()
    rsender = models.IntegerField()
    rdone = models.IntegerField()
    image = models.CharField(max_length=255)
    audio_note = models.CharField(max_length=250, blank=True, null=True)
    msg_image = models.CharField(max_length=250, blank=True, null=True)
    new_arrive = models.IntegerField(blank=True, null=True)
    trash = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'con_com'


class CostingUsers(models.Model):
    brand_id = models.IntegerField()
    users = models.TextField()

    class Meta:
        managed = False
        db_table = 'costing_users'


class Countries(models.Model):
    country_code = models.CharField(max_length=2)
    country_name = models.CharField(max_length=100)

    class Meta:
        managed = False
        db_table = 'countries'


class Country(models.Model):
    brand_id = models.IntegerField()
    name = models.CharField(max_length=250)
    created_on = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'country'


class CustomEvals(models.Model):
    title = models.CharField(max_length=255)
    user_id = models.IntegerField()
    brandid = models.IntegerField()
    createdon = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'custom_evals'


class CustomEvaluation(models.Model):
    location_id = models.IntegerField()
    user_id = models.IntegerField()
    evaluation_title = models.TextField()
    iknowmyjob_title = models.TextField()
    work_love_title = models.TextField()
    idea_title = models.TextField()
    ambition_title = models.TextField()
    ability_title = models.TextField()
    do_title = models.TextField()
    speciality_title = models.TextField()
    buy_title = models.TextField()
    trust_title = models.TextField()
    fun_title = models.TextField()
    fun_manager_check = models.CharField(max_length=50)
    trust_manager_check = models.CharField(max_length=50)
    do_manager_check = models.CharField(max_length=50)
    ability_manager_check = models.CharField(max_length=50)
    iknowmyjob_manager_check = models.CharField(max_length=50)
    work_love_manager_check = models.CharField(max_length=50)
    type = models.CharField(max_length=100)
    valid_up_to = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'custom_evaluation'


class CustomQuiz(models.Model):
    title = models.TextField()
    barnd_id = models.IntegerField()
    user_id = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'custom_quiz'


class DailyBriefingInviteByEmail(models.Model):
    daily_briefing_id = models.IntegerField()
    email = models.TextField()

    class Meta:
        managed = False
        db_table = 'daily_briefing_invite_by_email'


class DailyBriefingOtherItem(models.Model):
    briefing_id = models.IntegerField()
    name = models.TextField()
    type = models.CharField(max_length=8)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'daily_briefing_other_item'


class DailyBriefingUserStatus(models.Model):
    briefing_id = models.IntegerField()
    user_id = models.IntegerField()
    status = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'daily_briefing_user_status'


class DailyBriefingVips(models.Model):
    vip = models.CharField(max_length=500, blank=True, null=True)
    image = models.CharField(max_length=250, blank=True, null=True)
    t_no = models.CharField(max_length=250, blank=True, null=True)
    pax = models.CharField(max_length=250, blank=True, null=True)
    special_comment = models.CharField(max_length=500, blank=True, null=True)
    briefing_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'daily_briefing_vips'


class DailyBriefying(models.Model):
    bookings = models.IntegerField(blank=True, null=True)
    special_upsell = models.IntegerField(blank=True, null=True)
    special_upsell_check = models.IntegerField(blank=True, null=True)
    star_of_the_day = models.IntegerField(blank=True, null=True)
    star_of_the_day_check = models.IntegerField(blank=True, null=True)
    briefing_point = models.TextField(blank=True, null=True)
    briefing_point_check = models.IntegerField(blank=True, null=True)
    company_info = models.TextField(blank=True, null=True)
    company_info_check = models.IntegerField(blank=True, null=True)
    limited_item_check = models.IntegerField(blank=True, null=True)
    missing_item_check = models.IntegerField(blank=True, null=True)
    vip_check = models.IntegerField(blank=True, null=True)
    booking_check = models.IntegerField(blank=True, null=True)
    pdf_file = models.CharField(max_length=250, blank=True, null=True)
    recording_note = models.CharField(max_length=250, blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    status = models.IntegerField()
    created = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'daily_briefying'


class DepartmentPrograms(models.Model):
    dep_id = models.IntegerField()
    program_name = models.CharField(max_length=64)
    description = models.TextField(blank=True, null=True)
    management = models.IntegerField(blank=True, null=True)
    creator_id = models.IntegerField()
    bootcamp_id = models.IntegerField(blank=True, null=True)
    active = models.IntegerField()
    experience = models.IntegerField()
    deleted = models.IntegerField()
    msg_title = models.TextField(blank=True, null=True)
    msg_desc = models.TextField(blank=True, null=True)
    user_id = models.IntegerField()
    evaluation_id = models.IntegerField(blank=True, null=True)
    exam1 = models.CharField(max_length=1, blank=True, null=True)
    dep_ids = models.CharField(max_length=100, blank=True, null=True)
    step_nb = models.IntegerField(blank=True, null=True)
    image = models.CharField(max_length=250, blank=True, null=True)
    video_link = models.CharField(max_length=250, blank=True, null=True)
    pdf_file = models.CharField(max_length=250, blank=True, null=True)
    exam1_icon = models.CharField(max_length=250, blank=True, null=True)
    exam2_icon = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'department_programs'


class Development(models.Model):
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True, null=True)
    type = models.CharField(max_length=16)
    image = models.CharField(max_length=250, blank=True, null=True)
    video = models.CharField(max_length=250, blank=True, null=True)
    status = models.IntegerField()
    is_published = models.IntegerField()
    user_id = models.IntegerField()
    assigned = models.IntegerField(blank=True, null=True)
    rank = models.IntegerField(blank=True, null=True)
    is_deleted = models.IntegerField(db_comment='0-Active | 1-Deleted')
    created = models.DateTimeField()
    updated = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'development'


class DevelopmentImages(models.Model):
    dev_id = models.IntegerField()
    image = models.TextField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'development_images'


class Disclaimer(models.Model):
    location_id = models.IntegerField(blank=True, null=True)
    brand_id = models.IntegerField(blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    status = models.IntegerField(blank=True, null=True)
    allow = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'disclaimer'


class DocumentCode(models.Model):
    event_id = models.IntegerField()
    doucment_code = models.TextField()
    revision_number = models.TextField(blank=True, null=True)
    revised_by = models.IntegerField()
    revision_at = models.DateTimeField()
    created_by = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'document_code'


class DocumentGallery(models.Model):
    session_id = models.IntegerField()
    title = models.CharField(max_length=500, blank=True, null=True)
    pdf_link = models.CharField(max_length=500, blank=True, null=True)
    pdf_link1 = models.CharField(max_length=500, blank=True, null=True)
    pdf_link2 = models.CharField(max_length=500, blank=True, null=True)
    pdf_link3 = models.CharField(max_length=500, blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    brand_id = models.IntegerField()
    type = models.CharField(max_length=50)

    class Meta:
        managed = False
        db_table = 'document_gallery'


class DocumentPages(models.Model):
    document_id = models.IntegerField(blank=True, null=True)
    type = models.CharField(max_length=11)
    page_no = models.IntegerField(blank=True, null=True)
    image_url = models.TextField(blank=True, null=True)
    created = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'document_pages'


class Dodates(models.Model):
    todoid = models.IntegerField()
    task = models.TextField()
    dates = models.CharField(max_length=20)

    class Meta:
        managed = False
        db_table = 'dodates'


class DoneTasks(models.Model):
    user_id = models.IntegerField()
    subject = models.TextField()
    area = models.TextField()
    message = models.TextField()
    image = models.TextField()
    status = models.IntegerField()
    video_link = models.CharField(max_length=500, blank=True, null=True)
    is_deleted = models.IntegerField(db_comment='0-Active | 1-Deleted')
    created = models.DateTimeField()
    updated = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'done_tasks'


class Donedates(models.Model):
    todoid = models.IntegerField()
    dates = models.DateField()

    class Meta:
        managed = False
        db_table = 'donedates'


class EmailLog(models.Model):
    to_email = models.CharField(max_length=55, blank=True, null=True)
    status = models.CharField(max_length=1, blank=True, null=True, db_comment="'success(1)/failed(0)'")
    views = models.IntegerField(blank=True, null=True)
    ip_address = models.CharField(max_length=555, blank=True, null=True)
    temp_id = models.CharField(max_length=55, blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    funnel_id = models.IntegerField(blank=True, null=True)
    location = models.TextField(blank=True, null=True)
    location_code = models.CharField(max_length=55, blank=True, null=True)
    is_email_sent = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'email_log'


class EmailQueue(models.Model):
    to = models.CharField(max_length=255)
    cc = models.CharField(max_length=255, blank=True, null=True)
    bcc = models.CharField(max_length=255, blank=True, null=True)
    message = models.TextField(db_collation='utf8mb4_unicode_ci')
    status = models.CharField(max_length=7, blank=True, null=True)
    date = models.DateTimeField(blank=True, null=True)
    headers = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'email_queue'


class Ethnic(models.Model):
    ethnic_name = models.CharField(max_length=250)
    status = models.IntegerField(blank=True, null=True)
    user_id = models.IntegerField()
    brand_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'ethnic'


class EvalAnswers(models.Model):
    user_id = models.IntegerField()
    eval_id = models.IntegerField()
    ques_id = models.IntegerField()
    program_id = models.IntegerField()
    answer = models.CharField(max_length=255)
    manager_answer = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'eval_answers'


class EvalCustQuesAssign(models.Model):
    eval_id = models.IntegerField()
    ques_id = models.IntegerField()
    status = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'eval_cust_ques_assign'


class EvalCustomQuestions(models.Model):
    lable = models.TextField()
    description = models.TextField()
    type = models.IntegerField()
    brand = models.IntegerField()
    user_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'eval_custom_questions'


class EvalNotif(models.Model):
    userid = models.IntegerField()
    program = models.IntegerField()
    eo = models.IntegerField()
    et = models.IntegerField()
    times = models.IntegerField()
    ntype = models.IntegerField()
    uid = models.IntegerField()
    counts = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'eval_notif'


class EvalPermissions(models.Model):
    brand_id = models.IntegerField()
    permission = models.CharField(max_length=1, db_comment='"1 for active","0 for deactive"')

    class Meta:
        managed = False
        db_table = 'eval_permissions'


class EvalQuestions(models.Model):
    brand = models.IntegerField()
    users = models.IntegerField()
    desc = models.TextField()
    question = models.CharField(max_length=255)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'eval_questions'


class EvalSettings(models.Model):
    userid = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    gm_email = models.CharField(max_length=255, blank=True, null=True)
    hr_email = models.TextField(blank=True, null=True)
    gm_title = models.CharField(max_length=255, blank=True, null=True)
    gm_name = models.CharField(max_length=255, blank=True, null=True)
    manager_evaluation = models.IntegerField()
    advanced_required = models.IntegerField()
    product_required = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'eval_settings'


class EventAttendance(models.Model):
    event_id = models.IntegerField()
    user_id = models.IntegerField()
    login_time = models.DateTimeField()
    logout_time = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'event_attendance'


class EventAttendanceNonUser(models.Model):
    event_id = models.IntegerField()
    first_name = models.CharField(max_length=500, blank=True, null=True)
    last_name = models.CharField(max_length=500, blank=True, null=True)
    email = models.CharField(max_length=500, blank=True, null=True)
    login_time = models.DateTimeField(blank=True, null=True)
    logout_time = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'event_attendance_non_user'


class EventFeedback(models.Model):
    event_id = models.IntegerField()
    user_id = models.IntegerField()
    rating = models.IntegerField()
    comment = models.TextField(blank=True, null=True)
    type = models.CharField(max_length=100)
    date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'event_feedback'


class EventQuestions(models.Model):
    question_text = models.TextField()
    event_id = models.IntegerField(db_comment='table - shedule')
    qtype = models.IntegerField(db_comment='5-upload video')
    image = models.CharField(max_length=255, blank=True, null=True)
    media_type = models.CharField(max_length=50)
    includes = models.CharField(max_length=255, blank=True, null=True)
    times = models.CharField(max_length=15)
    user_id = models.CharField(max_length=50)
    is_true_false = models.CharField(max_length=11)
    question_type = models.IntegerField(db_comment='1-normal | 2-Pre | 3-Post')

    class Meta:
        managed = False
        db_table = 'event_questions'


class EventQuestionsAnswers(models.Model):
    answer_text = models.TextField()
    answer_validity = models.IntegerField()
    question_id = models.IntegerField()
    user_id = models.IntegerField()
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'event_questions_answers'


class EventQuizAnswers(models.Model):
    user_id = models.IntegerField()
    event_id = models.CharField(max_length=11, blank=True, null=True, db_comment='shedule table')
    answer = models.CharField(max_length=500, blank=True, null=True)
    question = models.CharField(max_length=500, blank=True, null=True)
    point = models.IntegerField(blank=True, null=True)
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'event_quiz_answers'


class InstantQuiz(models.Model):
    title = models.CharField(max_length=255)
    public_token = models.CharField(max_length=32)
    created_by = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "iq_quizzes"


class InstantQuizQuestion(models.Model):
    quiz_id = models.PositiveIntegerField()
    sort_order = models.PositiveIntegerField()
    question_text = models.TextField()
    image_path = models.CharField(max_length=500, blank=True, null=True)
    correct_option = models.PositiveSmallIntegerField()

    class Meta:
        managed = False
        db_table = "iq_questions"


class InstantQuizOption(models.Model):
    question_id = models.PositiveIntegerField()
    sort_order = models.PositiveSmallIntegerField()
    option_text = models.TextField()

    class Meta:
        managed = False
        db_table = "iq_options"


class InstantQuizAttempt(models.Model):
    id = models.BigAutoField(primary_key=True)
    quiz_id = models.PositiveIntegerField()
    employee_id = models.IntegerField(blank=True, null=True)
    score = models.PositiveIntegerField()
    total = models.PositiveIntegerField()
    submitted_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "iq_attempts"


class EventQuizHistory(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    event_id = models.IntegerField(blank=True, null=True, db_comment='shedule table')
    quiz_type = models.CharField(max_length=100, blank=True, null=True)
    status = models.CharField(max_length=100, blank=True, null=True)
    score = models.IntegerField(blank=True, null=True)
    is_guest = models.IntegerField(db_comment='0-No 1-Yes \r\n(is_guest = 1 user_id = event_attendance_non_user->id | is_guest = 0 user_id = users->id)')
    question_type = models.IntegerField(db_comment='1-normal | 2-Pre | 3-Post')
    created = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'event_quiz_history'


class Events(models.Model):
    title = models.TextField()
    location = models.CharField(max_length=250)
    sender = models.IntegerField()
    reciver = models.TextField()
    sid = models.IntegerField()
    stype = models.CharField(max_length=100)
    duration = models.CharField(max_length=50)
    location_id = models.IntegerField()
    brand_id = models.IntegerField()
    deleted = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'events'


class ExamsConfig(models.Model):
    brand_id = models.IntegerField(blank=True, null=True)
    session_min_questions = models.IntegerField(blank=True, null=True)
    exam1_min_questions = models.IntegerField(blank=True, null=True)
    exam2_min_questions = models.IntegerField(blank=True, null=True)
    exam1_min = models.IntegerField(blank=True, null=True)
    exam2_min = models.IntegerField(blank=True, null=True)
    session_min = models.IntegerField(blank=True, null=True)
    exam_retake = models.IntegerField(blank=True, null=True)
    session_retake = models.IntegerField(blank=True, null=True)
    prog_session_min_questions = models.IntegerField(blank=True, null=True)
    prog_exam1_min_questions = models.IntegerField(blank=True, null=True)
    prog_exam2_min_questions = models.IntegerField(blank=True, null=True)
    prog_exam1_min = models.IntegerField(blank=True, null=True)
    prog_exam2_min = models.IntegerField(blank=True, null=True)
    prog_session_min = models.IntegerField(blank=True, null=True)
    prog_exam_retake = models.IntegerField(blank=True, null=True)
    prog_session_retake = models.IntegerField(blank=True, null=True)
    adv_session_min_questions = models.IntegerField(blank=True, null=True)
    adv_session_min = models.IntegerField(blank=True, null=True)
    adv_session_retake = models.IntegerField(blank=True, null=True)
    section_min = models.IntegerField(blank=True, null=True)
    exam1_icon = models.CharField(max_length=250, blank=True, null=True)
    exam2_icon = models.CharField(max_length=250, blank=True, null=True)
    event_min_question = models.IntegerField(blank=True, null=True)
    event_min = models.IntegerField(blank=True, null=True)
    mission_min_question = models.IntegerField()
    mission_min_marks = models.IntegerField()
    accreditation_min_score = models.IntegerField()
    accreditation_min_question = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'exams_config'


class Executivs(models.Model):
    email = models.CharField(max_length=255)
    name = models.CharField(max_length=255)
    password = models.CharField(max_length=255)
    status = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'executivs'


class FeedSettings(models.Model):
    user_type_id = models.IntegerField()
    location_id = models.IntegerField()
    status = models.CharField(max_length=11)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'feed_settings'


class FfmpegCommand(models.Model):
    session_id = models.IntegerField()
    type = models.CharField(max_length=250)
    command = models.TextField()
    file_name = models.CharField(max_length=250, blank=True, null=True)
    status = models.CharField(max_length=9, blank=True, null=True)
    command_type = models.CharField(max_length=8)
    request_response = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'ffmpeg_command'


class Files(models.Model):
    user_id = models.IntegerField(blank=True, null=True, db_comment='users')
    name = models.CharField(max_length=255)
    original_name = models.CharField(max_length=250, blank=True, null=True)
    folder_id = models.IntegerField(blank=True, null=True)
    is_read_accept = models.IntegerField(db_comment='0-No | 1-Yes')
    deleted = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'files'


class FlagReminder(models.Model):
    session_state_id = models.IntegerField()
    user_id = models.IntegerField()
    type = models.CharField(max_length=27)
    status = models.IntegerField()
    note = models.TextField()
    date = models.DateField()

    class Meta:
        managed = False
        db_table = 'flag_reminder'


class FlagRescind(models.Model):
    session_id = models.IntegerField()
    rescind = models.TextField()
    type = models.CharField(max_length=13, blank=True, null=True)
    users_id = models.IntegerField()
    stamp = models.CharField(max_length=255)
    ftype = models.CharField(max_length=25)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'flag_rescind'


class Folders(models.Model):
    name = models.CharField(max_length=255)
    parent_id = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    franchise_id = models.IntegerField(blank=True, null=True)
    users = models.TextField(blank=True, null=True)
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'folders'


class FunnelTemplet(models.Model):
    title = models.CharField(max_length=255)
    onumber = models.IntegerField()
    content = models.TextField()
    emailcontent = models.TextField()
    videourl = models.TextField()
    timedelay = models.IntegerField()
    vid_prev = models.CharField(max_length=255)
    attechment = models.TextField()

    class Meta:
        managed = False
        db_table = 'funnel_templet'


class FunnelTempletSettings(models.Model):
    title = models.CharField(max_length=255)
    content = models.TextField()

    class Meta:
        managed = False
        db_table = 'funnel_templet_settings'


class FunnelTemps(models.Model):
    tempid = models.IntegerField()
    funnelid = models.IntegerField()
    ord = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'funnel_temps'


class FunnelUsers(models.Model):
    users_id = models.IntegerField()
    funnelid = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'funnel_users'


class Funnels(models.Model):
    title = models.CharField(max_length=255)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'funnels'


class Groups(models.Model):
    name = models.CharField(max_length=20)
    description = models.CharField(max_length=100)

    class Meta:
        managed = False
        db_table = 'groups'


class GuestInvitation(models.Model):
    event_id = models.IntegerField()
    email = models.TextField()
    status = models.IntegerField()
    created = models.DateTimeField(blank=True, null=True)
    accepted_date = models.DateTimeField(blank=True, null=True)
    declined_date = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'guest_invitation'


class HadachatAcknowledgements(models.Model):
    conversation = models.ForeignKey('HadachatConversations', models.DB_CASCADE)
    user_id = models.PositiveIntegerField()
    role = models.CharField(max_length=9)
    status = models.CharField(max_length=8)
    read_at = models.DateTimeField(blank=True, null=True)
    accepted_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'hadachat_acknowledgements'
        unique_together = (('conversation', 'user_id'),)


class HadachatConversations(models.Model):
    giver_user_id = models.PositiveIntegerField()
    recipient_user_id = models.PositiveIntegerField()
    topic = models.CharField(max_length=40)
    message = models.TextField()
    conversation_date = models.DateField()
    requires_followup = models.IntegerField()
    followup_due_date = models.DateField(blank=True, null=True)
    status = models.CharField(max_length=17)
    resolution = models.CharField(max_length=17, blank=True, null=True)
    resolved_at = models.DateTimeField(blank=True, null=True)
    escalated_to_hr = models.IntegerField()
    escalated_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'hadachat_conversations'


class HadachatExtensions(models.Model):
    conversation = models.ForeignKey(HadachatConversations, models.DB_CASCADE)
    previous_due_date = models.DateField()
    new_due_date = models.DateField()
    extended_by_user_id = models.PositiveIntegerField()
    note = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'hadachat_extensions'


class HadachatKv(models.Model):
    user_id = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=191)
    storage_value = models.TextField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'hadachat_kv'
        unique_together = (('user_id', 'storage_key'),)


class HadachatNotes(models.Model):
    conversation = models.ForeignKey(HadachatConversations, models.DB_CASCADE)
    author_user_id = models.PositiveIntegerField()
    note = models.TextField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'hadachat_notes'


class HadachatReminders(models.Model):
    conversation = models.ForeignKey(HadachatConversations, models.DB_CASCADE)
    reminder_type = models.CharField(max_length=13)
    recipient_user_id = models.PositiveIntegerField()
    sent_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'hadachat_reminders'


class HandbookAssignments(models.Model):
    type = models.CharField(max_length=8, blank=True, null=True)
    handbook_id = models.IntegerField(blank=True, null=True)
    assign_type = models.CharField(max_length=10, blank=True, null=True)
    type_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'handbook_assignments'


class HandbookReadAcceptStatus(models.Model):
    file_id = models.IntegerField()
    user_id = models.IntegerField()
    understood = models.IntegerField()
    aware = models.IntegerField()
    agree = models.IntegerField()
    question = models.IntegerField()
    property = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'handbook_read_accept_status'


class HelpLink(models.Model):
    prog = models.TextField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'help_link'


class Helptypes(models.Model):
    todoid = models.IntegerField()
    helptypes = models.TextField()

    class Meta:
        managed = False
        db_table = 'helptypes'


class HeygenActivity(models.Model):
    user_id = models.IntegerField()
    type = models.CharField(max_length=50, blank=True, null=True)
    title = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    reference_id = models.IntegerField(blank=True, null=True)
    status = models.CharField(max_length=30, blank=True, null=True)
    metadata = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_activity'


class HeygenApiLogs(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    endpoint = models.CharField(max_length=255, blank=True, null=True)
    method = models.CharField(max_length=20, blank=True, null=True)
    request = models.TextField(blank=True, null=True)
    response = models.TextField(blank=True, null=True)
    http_code = models.IntegerField(blank=True, null=True)
    execution_time = models.FloatField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_api_logs'


class HeygenAssets(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    heygen_asset_id = models.CharField(max_length=120, blank=True, null=True)
    asset_type = models.CharField(max_length=10, blank=True, null=True)
    title = models.CharField(max_length=255, blank=True, null=True)
    file_name = models.CharField(max_length=255, blank=True, null=True)
    file_path = models.TextField(blank=True, null=True)
    thumbnail = models.TextField(blank=True, null=True)
    mime_type = models.CharField(max_length=100, blank=True, null=True)
    file_size = models.BigIntegerField(blank=True, null=True)
    duration = models.FloatField(blank=True, null=True)
    metadata = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_assets'


class HeygenAvatars(models.Model):
    user_id = models.IntegerField()
    heygen_avatar_id = models.CharField(unique=True, max_length=120)
    avatar_group_id = models.TextField(blank=True, null=True)
    avatar_name = models.CharField(max_length=255)
    avatar_type = models.CharField(max_length=7, blank=True, null=True)
    gender = models.CharField(max_length=7, blank=True, null=True)
    preview_image = models.TextField(blank=True, null=True)
    thumbnail = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=10, blank=True, null=True)
    is_default = models.IntegerField(blank=True, null=True)
    metadata = models.TextField(blank=True, null=True)
    heygen_group_id = models.CharField(max_length=100, blank=True, null=True)
    preview_video = models.TextField(blank=True, null=True)
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_avatars'


class HeygenJobs(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    type = models.CharField(max_length=50, blank=True, null=True)
    heygen_job_id = models.CharField(max_length=150, blank=True, null=True)
    reference_id = models.IntegerField(blank=True, null=True)
    status = models.CharField(max_length=10, blank=True, null=True)
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    response = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_jobs'


class HeygenMobileSessions(models.Model):
    token = models.CharField(unique=True, max_length=64, db_comment='random, unguessable, this is what the QR code points at')
    user_id = models.PositiveIntegerField(db_comment='whose desktop session started this, footage from the phone gets attributed here')
    kind = models.CharField(max_length=20, db_comment='avatar or voice')
    status = models.CharField(max_length=20, db_comment='pending, uploaded, expired')
    result_json = models.TextField(blank=True, null=True, db_comment='set once uploaded, so the desktop poll can hand back avatar_id/voice_id/consent_url')
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'heygen_mobile_sessions'


class HeygenSettings(models.Model):
    setting_key = models.CharField(max_length=100, blank=True, null=True)
    setting_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_settings'


class HeygenTemplates(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    template_name = models.CharField(max_length=255, blank=True, null=True)
    category = models.CharField(max_length=100, blank=True, null=True)
    thumbnail = models.TextField(blank=True, null=True)
    data = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_templates'


class HeygenUserAvatars(models.Model):
    user_id = models.PositiveIntegerField()
    avatar_id = models.CharField(max_length=100, db_comment='HeyGen avatar_item.id')
    avatar_group_id = models.CharField(max_length=100, blank=True, null=True, db_comment='HeyGen avatar_group.id, needed for consent calls')
    avatar_name = models.CharField(max_length=255)
    preview_image_url = models.CharField(max_length=500, blank=True, null=True)
    consent_status = models.CharField(max_length=30, blank=True, null=True, db_comment='pending, completed, etc, from avatar_group.consent_status')
    generation_status = models.CharField(max_length=30, blank=True, null=True, db_comment='avatar_item.status: processing, completed, failed')
    response = models.TextField(blank=True, null=True)
    is_active = models.IntegerField(db_comment='the one currently selected for this user')
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'heygen_user_avatars'


class HeygenUserLooks(models.Model):
    user_id = models.PositiveIntegerField()
    look_id = models.CharField(max_length=100, db_comment='HeyGen avatar_group_id / look id')
    look_name = models.CharField(max_length=255, blank=True, null=True)
    preview_image_url = models.CharField(max_length=500, blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'heygen_user_looks'


class HeygenUserVoices(models.Model):
    user_id = models.PositiveIntegerField()
    voice_id = models.CharField(max_length=100, db_comment='HeyGen voice_id')
    voice_name = models.CharField(max_length=255)
    language = models.CharField(max_length=100, blank=True, null=True)
    is_active = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'heygen_user_voices'


class HeygenVideoJobs(models.Model):
    client_id = models.PositiveIntegerField()
    user_id = models.PositiveIntegerField()
    heygen_video_id = models.CharField(max_length=64)
    avatar_id = models.CharField(max_length=64)
    voice_id = models.CharField(max_length=64)
    script = models.TextField()
    status = models.CharField(max_length=10)
    video_url = models.TextField(blank=True, null=True)
    captioned_video_url = models.TextField(blank=True, null=True)
    subtitle_url = models.TextField(blank=True, null=True)
    thumbnail_url = models.TextField(blank=True, null=True)
    duration = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    failure_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_video_jobs'


class HeygenVideoScenes(models.Model):
    video_id = models.IntegerField(blank=True, null=True)
    scene_order = models.IntegerField(blank=True, null=True)
    avatar_id = models.IntegerField(blank=True, null=True)
    voice_id = models.IntegerField(blank=True, null=True)
    asset_id = models.IntegerField(blank=True, null=True)
    script = models.TextField(blank=True, null=True)
    subtitle = models.TextField(blank=True, null=True)
    background_type = models.CharField(max_length=50, blank=True, null=True)
    background_value = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_video_scenes'


class HeygenVideos(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    video_id = models.CharField(max_length=250, blank=True, null=True)
    title = models.CharField(max_length=255, blank=True, null=True)
    video_type = models.CharField(max_length=250, blank=True, null=True)
    avatar_id = models.CharField(max_length=250, blank=True, null=True)
    voice_id = models.CharField(max_length=250, blank=True, null=True)
    template_id = models.IntegerField(blank=True, null=True)
    thumbnail = models.TextField(blank=True, null=True)
    video_url = models.TextField(blank=True, null=True)
    minutes_estimated = models.DecimalField(max_digits=10, decimal_places=0, blank=True, null=True)
    heygen_cost_usd = models.DecimalField(max_digits=10, decimal_places=0, blank=True, null=True)
    client_cost_usd = models.DecimalField(max_digits=10, decimal_places=0, blank=True, null=True)
    script = models.TextField(blank=True, null=True)
    duration = models.FloatField(blank=True, null=True)
    actual_duration_seconds = models.DecimalField(max_digits=10, decimal_places=0, blank=True, null=True)
    actual_credits_used = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    resolution = models.CharField(max_length=20, blank=True, null=True)
    credits_used = models.IntegerField(blank=True, null=True)
    render_time = models.IntegerField(blank=True, null=True)
    status = models.CharField(max_length=10, blank=True, null=True)
    metadata = models.TextField(blank=True, null=True)
    created_by = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_videos'


class HeygenVoices(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    heygen_voice_id = models.CharField(unique=True, max_length=120, blank=True, null=True)
    voice_name = models.CharField(max_length=255, blank=True, null=True)
    language = models.CharField(max_length=50, blank=True, null=True)
    gender = models.CharField(max_length=20, blank=True, null=True)
    accent = models.CharField(max_length=50, blank=True, null=True)
    preview_audio = models.TextField(blank=True, null=True)
    sample_duration = models.FloatField(blank=True, null=True)
    status = models.CharField(max_length=9, blank=True, null=True)
    metadata = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_voices'


class HeygenWebhooks(models.Model):
    event = models.CharField(max_length=100, blank=True, null=True)
    payload = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=30, blank=True, null=True)
    received_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'heygen_webhooks'


class Holidays(models.Model):
    holiday_date = models.DateField(unique=True)
    title = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = 'holidays'


class HomeAdv(models.Model):
    progid = models.IntegerField()
    title = models.CharField(max_length=200)
    shortdesc = models.TextField()
    longdesc = models.TextField()
    price = models.CharField(max_length=10)
    image = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = 'home_adv'


class Homevidlike(models.Model):
    likes = models.IntegerField()
    dlikes = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'homevidlike'


class Hrsettings(models.Model):
    brand_id = models.IntegerField()
    email = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = 'hrsettings'


class Icategory(models.Model):
    name = models.CharField(max_length=255)
    brand_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'icategory'


class IntroOutroVideo(models.Model):
    user_id = models.IntegerField()
    location_id = models.IntegerField()
    intro_video = models.CharField(max_length=250, blank=True, null=True)
    intro_video_portrait = models.CharField(max_length=250, blank=True, null=True)
    outro_video = models.CharField(max_length=250, blank=True, null=True)
    outro_video_portrait = models.CharField(max_length=250, blank=True, null=True)
    status = models.IntegerField()
    re_merge = models.IntegerField()
    is_segmented = models.IntegerField(db_comment='1 - YES & 0 -NO')
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'intro_outro_video'


class ItemAllergens(models.Model):
    name = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'item_allergens'


class ItemIngredients(models.Model):
    item_id = models.IntegerField()
    ingredient_name = models.CharField(max_length=128)
    ingredient_quantity = models.CharField(max_length=64, blank=True, null=True)
    itype = models.IntegerField(blank=True, null=True)
    unit = models.CharField(max_length=255, blank=True, null=True)
    step_nb = models.IntegerField()
    ing_id = models.IntegerField(blank=True, null=True)
    cost = models.CharField(max_length=25, blank=True, null=True)
    ingredient_image = models.CharField(max_length=250, blank=True, null=True)
    video_link = models.CharField(max_length=1000, blank=True, null=True)
    description = models.CharField(max_length=10000, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'item_ingredients'


class ItemSteps(models.Model):
    item_id = models.IntegerField()
    photo = models.CharField(max_length=128, blank=True, null=True)
    description = models.TextField()
    step_nb = models.IntegerField()
    video_link = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'item_steps'


class JobDescriptionHistory(models.Model):
    user_id = models.IntegerField()
    status = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'job_description_history'


class JsonCode(models.Model):
    image = models.CharField(max_length=255, blank=True, null=True)
    json_data = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'json_code'


class Language(models.Model):
    name = models.CharField(max_length=250)
    nickname = models.CharField(max_length=250)
    active = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'language'


class LeaveBalance(models.Model):
    user_id = models.IntegerField()
    year = models.IntegerField()
    total_allowed = models.FloatField(blank=True, null=True)
    used = models.FloatField(blank=True, null=True)
    remaining = models.FloatField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'leave_balance'


class LeaveRequests(models.Model):
    user_id = models.IntegerField()
    leave_type = models.CharField(max_length=6)
    category = models.CharField(max_length=250, blank=True, null=True)
    date = models.DateField(blank=True, null=True)
    from_date = models.DateField(blank=True, null=True)
    to_date = models.DateField(blank=True, null=True)
    total_days = models.FloatField(blank=True, null=True)
    day_mode = models.CharField(max_length=4, blank=True, null=True)
    session = models.CharField(max_length=9, blank=True, null=True)
    reason = models.CharField(max_length=255, blank=True, null=True)
    status = models.CharField(max_length=8, blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'leave_requests'


class LeaveSettings(models.Model):
    user_id = models.IntegerField()
    year = models.IntegerField()
    leave_year_start = models.DateField(blank=True, null=True)
    leave_year_end = models.DateField(blank=True, null=True)
    yearly_quota = models.DecimalField(max_digits=5, decimal_places=2)
    max_carry_forward = models.DecimalField(max_digits=5, decimal_places=2)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'leave_settings'
        unique_together = (('user_id', 'year'),)


class LinkedProgram(models.Model):
    dep_id = models.IntegerField()
    program_id = models.IntegerField()
    assign_evaluation_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'linked_program'


class LinkedSessions(models.Model):
    sess_id = models.IntegerField()
    program_id = models.IntegerField()
    rank = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'linked_sessions'


class LiveVerificationHistory(models.Model):
    user_id = models.IntegerField()
    session_id = models.IntegerField()
    type = models.CharField(max_length=11)
    status = models.CharField(max_length=9)
    score = models.IntegerField()
    date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'live_verification_history'


class LiveVerificationPassGrade(models.Model):
    session_id = models.IntegerField()
    grade = models.IntegerField()
    type = models.CharField(max_length=11)

    class Meta:
        managed = False
        db_table = 'live_verification_pass_grade'


class LiveVerificationQuestion(models.Model):
    session_id = models.IntegerField()
    type = models.CharField(max_length=11)
    question = models.TextField()
    answer = models.TextField(blank=True, null=True)
    rating = models.IntegerField()
    image = models.CharField(max_length=250, blank=True, null=True)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'live_verification_question'


class LiveVerificationUserAnswers(models.Model):
    question_id = models.IntegerField()
    verification_id = models.IntegerField()
    actual = models.TextField(blank=True, null=True)
    rating = models.IntegerField()
    image = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'live_verification_user_answers'


class LocationAssignBrands(models.Model):
    location_id = models.IntegerField()
    brand_id = models.IntegerField()
    country_id = models.IntegerField()
    language_id_1 = models.IntegerField(blank=True, null=True, db_comment='Table-language | 0=English(Default)')
    language_id_2 = models.IntegerField(blank=True, null=True, db_comment='Table-language')
    is_video_subtitle = models.IntegerField(db_comment='0-OFF | 1-ON')

    class Meta:
        managed = False
        db_table = 'location_assign_brands'


class LocationUserProgress(models.Model):
    location_id = models.IntegerField()
    status = models.IntegerField(blank=True, null=True)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'location_user_progress'


class Locations(models.Model):
    name = models.CharField(max_length=250)
    number_of_users = models.IntegerField()
    timezone = models.CharField(max_length=250, blank=True, null=True)
    created_at = models.DateTimeField()
    active = models.IntegerField(blank=True, null=True)
    admin_verification = models.IntegerField()
    edit_admin_verification = models.IntegerField()
    is_admin_in_reports = models.IntegerField()
    renew_date = models.DateTimeField(blank=True, null=True)
    ranking = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'locations'


class LoginAttempts(models.Model):
    ip_address = models.CharField(max_length=15)
    login = models.CharField(max_length=100)
    time = models.PositiveIntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'login_attempts'


class LoginInfo(models.Model):
    user_id = models.IntegerField()
    ip_address = models.CharField(max_length=50)
    country_code = models.CharField(max_length=50)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'login_info'


class LogoHistory(models.Model):
    user_id = models.IntegerField(db_comment='users')
    account_id = models.IntegerField(blank=True, null=True, db_comment='accounts')
    brand_id = models.IntegerField(blank=True, null=True, db_comment='brands_data')
    location_id = models.IntegerField(blank=True, null=True, db_comment='locations')
    logo = models.TextField(blank=True, null=True, db_comment='uploaded logo name ')
    created_at = models.IntegerField(blank=True, null=True)
    status = models.IntegerField(db_comment='0-Inactive 1-Active 2-Delete')

    class Meta:
        managed = False
        db_table = 'logo_history'


class Logs(models.Model):
    users_id = models.IntegerField()
    reftable = models.CharField(max_length=200)
    refid = models.IntegerField()
    action = models.TextField()
    ip = models.CharField(max_length=100, blank=True, null=True)
    date_time = models.DateTimeField()
    status = models.IntegerField()
    atype = models.IntegerField()
    data = models.TextField()
    reason = models.CharField(max_length=250, blank=True, null=True)
    reason_cat = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'logs'


class MailFunnelList(models.Model):
    title = models.CharField(max_length=250)
    content = models.TextField()
    type = models.CharField(max_length=5)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'mail_funnel_list'


class MailingListAction(models.Model):
    mail_id = models.IntegerField()
    date = models.CharField(max_length=25)
    created = models.DateTimeField()
    type = models.IntegerField()
    pdf_link = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'mailing_list_action'


class MainIng(models.Model):
    ing_id = models.IntegerField()
    brand_id = models.IntegerField()
    ing = models.TextField(db_column='Ing')  # Field name made lowercase.
    qty = models.CharField(max_length=25)
    unit = models.CharField(max_length=25)
    price = models.CharField(max_length=10)

    class Meta:
        managed = False
        db_table = 'main_ing'


class MalakUserId(models.Model):
    oddo_id = models.IntegerField()
    user_id = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'malak_user_id'


class ManageMenu(models.Model):
    user_id = models.IntegerField()
    menu_id = models.IntegerField()
    view = models.CharField(max_length=1)
    manage = models.CharField(max_length=1, db_comment="'0' =>can't manage, '1' => manage")

    class Meta:
        managed = False
        db_table = 'manage_menu'


class ManagementTarget(models.Model):
    user_id = models.IntegerField()
    certified = models.IntegerField(blank=True, null=True)
    commendation = models.IntegerField(blank=True, null=True)
    idea = models.IntegerField(blank=True, null=True)
    flag = models.IntegerField(blank=True, null=True)
    had_a_chat = models.IntegerField(blank=True, null=True)
    daily_briefing = models.IntegerField(blank=True, null=True)
    live_training = models.IntegerField(blank=True, null=True)
    new_sessions = models.IntegerField(blank=True, null=True)
    live_training_hours = models.IntegerField(blank=True, null=True)
    live_training_type = models.CharField(max_length=250, blank=True, null=True)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'management_target'


class ManagementUserTypeWeightage(models.Model):
    location_id = models.IntegerField(blank=True, null=True)
    user_type_id = models.IntegerField()
    activity_id = models.IntegerField()
    monthly_target = models.IntegerField()
    weight = models.IntegerField()
    enabled = models.IntegerField()
    locked = models.IntegerField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'management_user_type_weightage'


class ManagementUserWeightage(models.Model):
    location_id = models.IntegerField()
    user_id = models.IntegerField()
    activity_id = models.IntegerField()
    monthly_target = models.IntegerField(blank=True, null=True)
    weight = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    enabled = models.IntegerField(blank=True, null=True)
    locked = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'management_user_weightage'
        unique_together = (('location_id', 'user_id', 'activity_id'),)


class ManagementWeightageMaster(models.Model):
    activity_name = models.CharField(max_length=100, blank=True, null=True)
    description = models.CharField(max_length=255, blank=True, null=True)
    target = models.IntegerField(blank=True, null=True)
    weight = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    locked = models.IntegerField(blank=True, null=True)
    enabled = models.IntegerField(blank=True, null=True)
    sort_order = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'management_weightage_master'


class MapTaskAssignment(models.Model):
    daily_briefing_id = models.IntegerField()
    program_id = models.IntegerField(blank=True, null=True)
    user_ids = models.TextField()
    dep_ids = models.CharField(max_length=250, blank=True, null=True)
    type = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'map_task_assignment'


class MasterIng(models.Model):
    brand_id = models.IntegerField()
    name = models.CharField(max_length=255)
    pu = models.IntegerField()
    uu = models.IntegerField()
    price = models.CharField(max_length=25, db_collation='latin1_swedish_ci')
    westage = models.CharField(max_length=25, db_collation='latin1_swedish_ci')
    callories = models.CharField(max_length=25, db_collation='latin1_swedish_ci')
    cprice = models.CharField(max_length=10, db_collation='latin1_swedish_ci')
    category = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = 'master_ing'


class MasterPrices(models.Model):
    mid = models.IntegerField()
    price = models.CharField(max_length=255)
    user_id = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'master_prices'



class MeetingPoints(models.Model):
    id = models.AutoField(primary_key=True)
    meeting_id = models.IntegerField()
    topic = models.CharField(max_length=500, null=True, blank=True)
    action = models.CharField(max_length=1000, null=True, blank=True)
    user_id = models.IntegerField()
    assign = models.CharField(max_length=500, null=True, blank=True)
    status = models.IntegerField(default=0)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'meeting_points'



class MenuAssign(models.Model):
    menu_id = models.IntegerField()
    depid = models.IntegerField()
    programs_id = models.TextField(blank=True, null=True)
    assigned_no_detail = models.CharField(max_length=250, blank=True, null=True)
    assigned_detail = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'menu_assign'


class MenuImageHistory(models.Model):
    item_id = models.IntegerField(blank=True, null=True)
    image = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'menu_image_history'


class MenuItemAssign(models.Model):
    section_id = models.IntegerField()
    menu_item_id = models.IntegerField()
    rank = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'menu_item_assign'


class MenuItemAssoc(models.Model):
    itm_id = models.IntegerField()
    section_id = models.IntegerField()
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'menu_item_assoc'


class MenuItemKeyDetail(models.Model):
    title = models.CharField(max_length=250, blank=True, null=True)
    status = models.IntegerField(blank=True, null=True)
    info = models.CharField(max_length=250, blank=True, null=True)
    item_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'menu_item_key_detail'


class MenuSections(models.Model):
    menu_id = models.IntegerField()
    section_name = models.CharField(max_length=128)
    section_description = models.TextField(blank=True, null=True)
    video = models.CharField(max_length=250, blank=True, null=True)
    image = models.CharField(max_length=250, blank=True, null=True)
    archived = models.IntegerField()
    step_nb = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'menu_sections'


class MenuSettings(models.Model):
    brand_id = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    currency = models.CharField(max_length=25, blank=True, null=True)
    pic1 = models.TextField(blank=True, null=True)
    pic2 = models.TextField(blank=True, null=True)
    pic3 = models.TextField(blank=True, null=True)
    pic4 = models.TextField(blank=True, null=True)
    pic5 = models.TextField(blank=True, null=True)
    menu_id = models.IntegerField(blank=True, null=True)
    text_color = models.CharField(max_length=7, blank=True, null=True)
    background_color = models.CharField(max_length=7, blank=True, null=True)
    hover_color = models.CharField(max_length=7, blank=True, null=True)
    cost_cal = models.IntegerField(blank=True, null=True)
    slidetype = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'menu_settings'


class MergeVideoHistory(models.Model):
    session_id = models.IntegerField()
    type = models.CharField(max_length=29)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'merge_video_history'


class Messages(models.Model):
    sender_id = models.IntegerField(blank=True, null=True)
    subject = models.TextField(blank=True, null=True)
    content = models.TextField(blank=True, null=True)
    new_arrive = models.IntegerField(blank=True, null=True)
    type = models.IntegerField(blank=True, null=True)
    is_draft = models.IntegerField(blank=True, null=True)
    trash = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'messages'


class Messagess(models.Model):
    sender = models.IntegerField()
    recivers = models.TextField(blank=True, null=True)
    subject = models.CharField(max_length=255)
    content = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    comment = models.CharField(max_length=1000, blank=True, null=True)
    isdraft = models.IntegerField()
    created = models.DateTimeField()
    parent_id = models.IntegerField()
    attech = models.TextField(blank=True, null=True)
    trash = models.IntegerField()
    is_idea = models.IntegerField()
    is_done = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'messagess'


class MissingItems(models.Model):
    daily_briefing_id = models.IntegerField()
    item_id = models.CharField(max_length=250)
    quantity = models.CharField(max_length=100, blank=True, null=True, db_comment='items quantity')
    type = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'missing_items'


class MissionQuizAnswers(models.Model):
    user_id = models.IntegerField()
    location_id = models.CharField(max_length=11, blank=True, null=True)
    answer = models.CharField(max_length=500, blank=True, null=True)
    question = models.CharField(max_length=500, blank=True, null=True)
    point = models.IntegerField(blank=True, null=True)
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'mission_quiz_answers'


class MissionQuizHistory(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True, db_comment='shedule table')
    quiz_type = models.CharField(max_length=100, blank=True, null=True)
    status = models.CharField(max_length=100, blank=True, null=True)
    score = models.IntegerField(blank=True, null=True)
    created = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'mission_quiz_history'


class MissionVisionQuestionAnswers(models.Model):
    answer_text = models.TextField()
    answer_validity = models.IntegerField()
    question_id = models.IntegerField()
    user_id = models.IntegerField()
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'mission_vision_question_answers'


class MissionVisionQuestions(models.Model):
    question_text = models.TextField()
    location_id = models.IntegerField()
    qtype = models.IntegerField()
    image = models.CharField(max_length=255, blank=True, null=True)
    media_type = models.CharField(max_length=50)
    includes = models.CharField(max_length=255)
    times = models.CharField(max_length=15)
    user_id = models.CharField(max_length=50)
    is_true_false = models.CharField(max_length=11)

    class Meta:
        managed = False
        db_table = 'mission_vision_questions'


class Modules(models.Model):
    name = models.CharField(max_length=255)
    account_id = models.IntegerField()
    brand_id = models.IntegerField()
    status = models.IntegerField()
    createdon = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'modules'


class Mreciver(models.Model):
    messageid = models.IntegerField()
    reciver = models.IntegerField(blank=True, null=True)
    isread = models.IntegerField()
    trash = models.IntegerField()
    archive = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'mreciver'


class MspAttachments(models.Model):
    ts = models.IntegerField()
    ticketid = models.CharField(db_column='ticketID', max_length=20)  # Field name made lowercase.
    replyid = models.IntegerField(db_column='replyID')  # Field name made lowercase.
    department = models.IntegerField()
    filename = models.CharField(db_column='fileName', max_length=250)  # Field name made lowercase.
    filesize = models.CharField(db_column='fileSize', max_length=20)  # Field name made lowercase.
    mimetype = models.CharField(db_column='mimeType', max_length=100)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_attachments'


class MspBan(models.Model):
    type = models.CharField(max_length=100)
    ip = models.CharField(max_length=250)
    count = models.IntegerField()
    banstamp = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'msp_ban'


class MspCategories(models.Model):
    name = models.CharField(max_length=100)
    summary = models.CharField(max_length=250)
    encat = models.CharField(db_column='enCat', max_length=3)  # Field name made lowercase.
    orderby = models.IntegerField(db_column='orderBy')  # Field name made lowercase.
    subcat = models.IntegerField()
    private = models.CharField(max_length=3)

    class Meta:
        managed = False
        db_table = 'msp_categories'


class MspCusfields(models.Model):
    fieldinstructions = models.CharField(db_column='fieldInstructions', max_length=250)  # Field name made lowercase.
    fieldtype = models.CharField(db_column='fieldType', max_length=8)  # Field name made lowercase.
    fieldreq = models.CharField(db_column='fieldReq', max_length=3)  # Field name made lowercase.
    fieldoptions = models.TextField(db_column='fieldOptions', blank=True, null=True)  # Field name made lowercase.
    fieldloc = models.CharField(db_column='fieldLoc', max_length=25)  # Field name made lowercase.
    orderby = models.IntegerField(db_column='orderBy')  # Field name made lowercase.
    repeatpref = models.CharField(db_column='repeatPref', max_length=3)  # Field name made lowercase.
    enfield = models.CharField(db_column='enField', max_length=3)  # Field name made lowercase.
    departments = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'msp_cusfields'


class MspDepartments(models.Model):
    name = models.CharField(max_length=100)
    showdept = models.CharField(db_column='showDept', max_length=3)  # Field name made lowercase.
    dept_subject = models.TextField(blank=True, null=True)
    dept_comments = models.TextField(blank=True, null=True)
    orderby = models.IntegerField(db_column='orderBy')  # Field name made lowercase.
    manual_assign = models.CharField(max_length=3)
    days = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'msp_departments'


class MspDisputes(models.Model):
    ticketid = models.IntegerField(db_column='ticketID')  # Field name made lowercase.
    visitorid = models.IntegerField(db_column='visitorID')  # Field name made lowercase.
    postprivileges = models.CharField(db_column='postPrivileges', max_length=3)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_disputes'


class MspFaq(models.Model):
    ts = models.IntegerField()
    question = models.TextField(blank=True, null=True)
    answer = models.TextField(blank=True, null=True)
    kviews = models.IntegerField()
    kuseful = models.IntegerField()
    knotuseful = models.IntegerField()
    enfaq = models.CharField(db_column='enFaq', max_length=3)  # Field name made lowercase.
    featured = models.CharField(max_length=3)
    orderby = models.IntegerField(db_column='orderBy')  # Field name made lowercase.
    private = models.CharField(max_length=3)

    class Meta:
        managed = False
        db_table = 'msp_faq'


class MspFaqassign(models.Model):
    question = models.IntegerField()
    itemid = models.IntegerField(db_column='itemID')  # Field name made lowercase.
    desc = models.CharField(max_length=20)

    class Meta:
        managed = False
        db_table = 'msp_faqassign'


class MspFaqattach(models.Model):
    ts = models.IntegerField()
    name = models.CharField(max_length=250)
    remote = models.CharField(max_length=250)
    path = models.CharField(max_length=250)
    size = models.CharField(max_length=30)
    orderby = models.IntegerField(db_column='orderBy')  # Field name made lowercase.
    enatt = models.CharField(db_column='enAtt', max_length=3)  # Field name made lowercase.
    mimetype = models.CharField(db_column='mimeType', max_length=100)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_faqattach'


class MspImap(models.Model):
    im_piping = models.CharField(max_length=3)
    im_protocol = models.CharField(max_length=4)
    im_host = models.CharField(max_length=100)
    im_user = models.CharField(max_length=250)
    im_pass = models.CharField(max_length=100)
    im_port = models.IntegerField()
    im_name = models.CharField(max_length=50)
    im_flags = models.CharField(max_length=250)
    im_attach = models.CharField(max_length=3)
    im_move = models.CharField(max_length=50)
    im_messages = models.IntegerField()
    im_ssl = models.CharField(max_length=3)
    im_priority = models.CharField(max_length=250)
    im_dept = models.IntegerField()
    im_email = models.CharField(max_length=250)
    im_spam = models.CharField(max_length=3)
    im_spam_purge = models.CharField(max_length=3)
    im_score = models.CharField(max_length=10)

    class Meta:
        managed = False
        db_table = 'msp_imap'


class MspImapB8(models.Model):
    tokens = models.IntegerField()
    min_size = models.IntegerField()
    max_size = models.IntegerField()
    min_dev = models.CharField(max_length=5)
    x_constant = models.CharField(max_length=5)
    s_constant = models.CharField(max_length=5)
    learning = models.CharField(max_length=3)
    num_parse = models.CharField(max_length=3)
    uri_parse = models.CharField(max_length=3)
    html_parse = models.CharField(max_length=3)
    multibyte = models.CharField(max_length=3)
    encoder = models.CharField(max_length=50)
    skipfilters = models.TextField(db_column='skipFilters', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_imap_b8'


class MspImapB8Filter(models.Model):
    token = models.CharField(primary_key=True, max_length=255, db_collation='utf8mb3_bin')
    count_ham = models.PositiveIntegerField()
    count_spam = models.PositiveIntegerField()
    ts = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'msp_imap_b8_filter'


class MspLevels(models.Model):
    name = models.CharField(max_length=100)
    display = models.CharField(max_length=3)
    marker = models.CharField(max_length=100)
    orderby = models.IntegerField(db_column='orderBy')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_levels'


class MspLog(models.Model):
    ts = models.IntegerField()
    userid = models.IntegerField(db_column='userID')  # Field name made lowercase.
    ip = models.CharField(max_length=250)
    type = models.CharField(max_length=4)

    class Meta:
        managed = False
        db_table = 'msp_log'


class MspMailassoc(models.Model):
    staffid = models.IntegerField(db_column='staffID')  # Field name made lowercase.
    mailid = models.IntegerField(db_column='mailID')  # Field name made lowercase.
    folder = models.CharField(max_length=10)
    status = models.CharField(max_length=6)
    lastupdate = models.IntegerField(db_column='lastUpdate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_mailassoc'


class MspMailbox(models.Model):
    ts = models.IntegerField()
    staffid = models.IntegerField(db_column='staffID')  # Field name made lowercase.
    subject = models.CharField(max_length=250)
    message = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'msp_mailbox'


class MspMailfolders(models.Model):
    staffid = models.IntegerField(db_column='staffID')  # Field name made lowercase.
    folder = models.CharField(max_length=50)

    class Meta:
        managed = False
        db_table = 'msp_mailfolders'


class MspMailreplies(models.Model):
    ts = models.IntegerField()
    mailid = models.IntegerField(db_column='mailID')  # Field name made lowercase.
    staffid = models.IntegerField(db_column='staffID')  # Field name made lowercase.
    message = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'msp_mailreplies'


class MspPages(models.Model):
    ts = models.IntegerField()
    title = models.TextField(blank=True, null=True)
    information = models.TextField(blank=True, null=True)
    enpage = models.CharField(db_column='enPage', max_length=3)  # Field name made lowercase.
    orderby = models.IntegerField(db_column='orderBy')  # Field name made lowercase.
    secure = models.CharField(max_length=3)
    accounts = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'msp_pages'


class MspPortal(models.Model):
    name = models.CharField(max_length=200)
    ts = models.IntegerField()
    email = models.CharField(max_length=250)
    userpass = models.CharField(db_column='userPass', max_length=40)  # Field name made lowercase.
    enabled = models.CharField(max_length=3)
    verified = models.CharField(max_length=3)
    timezone = models.CharField(max_length=50)
    ip = models.TextField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    reason = models.TextField(blank=True, null=True)
    system1 = models.CharField(max_length=250)
    system2 = models.CharField(max_length=250)
    language = models.CharField(max_length=100)
    enablelog = models.CharField(db_column='enableLog', max_length=3)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_portal'


class MspReplies(models.Model):
    ts = models.IntegerField()
    ticketid = models.IntegerField(db_column='ticketID')  # Field name made lowercase.
    comments = models.TextField(blank=True, null=True)
    mailbodyfilter = models.CharField(db_column='mailBodyFilter', max_length=30)  # Field name made lowercase.
    replytype = models.CharField(db_column='replyType', max_length=7)  # Field name made lowercase.
    replyuser = models.IntegerField(db_column='replyUser')  # Field name made lowercase.
    ismerged = models.CharField(db_column='isMerged', max_length=3)  # Field name made lowercase.
    ipaddresses = models.TextField(db_column='ipAddresses', blank=True, null=True)  # Field name made lowercase.
    disputeuser = models.IntegerField(db_column='disputeUser')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_replies'


class MspResponses(models.Model):
    ts = models.IntegerField()
    title = models.TextField(blank=True, null=True)
    answer = models.TextField(blank=True, null=True)
    enresponse = models.CharField(db_column='enResponse', max_length=3)  # Field name made lowercase.
    orderby = models.IntegerField(db_column='orderBy')  # Field name made lowercase.
    departments = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'msp_responses'


class MspSettings(models.Model):
    website = models.CharField(max_length=150)
    email = models.CharField(max_length=250)
    replyto = models.CharField(max_length=250)
    scriptpath = models.CharField(max_length=250)
    attachpath = models.CharField(max_length=250)
    attachhref = models.CharField(max_length=250)
    attachpathfaq = models.CharField(max_length=250)
    attachhreffaq = models.CharField(max_length=250)
    language = models.CharField(max_length=250, blank=True, null=True)
    langsets = models.TextField(db_column='langSets', blank=True, null=True)  # Field name made lowercase.
    dateformat = models.CharField(max_length=20)
    timeformat = models.CharField(max_length=15)
    timezone = models.CharField(max_length=50)
    weekstart = models.CharField(db_column='weekStart', max_length=3)  # Field name made lowercase.
    jsdateformat = models.CharField(db_column='jsDateFormat', max_length=15)  # Field name made lowercase.
    kbase = models.CharField(max_length=3)
    enablevotes = models.CharField(db_column='enableVotes', max_length=3)  # Field name made lowercase.
    multiplevotes = models.CharField(max_length=3)
    popquestions = models.IntegerField()
    queperpage = models.IntegerField(db_column='quePerPage')  # Field name made lowercase.
    cookiedays = models.IntegerField()
    renamefaq = models.CharField(max_length=3)
    attachment = models.CharField(max_length=3)
    rename = models.CharField(max_length=3)
    attachboxes = models.IntegerField()
    filetypes = models.TextField(blank=True, null=True)
    maxsize = models.IntegerField()
    enablebbcode = models.CharField(db_column='enableBBCode', max_length=3)  # Field name made lowercase.
    afolder = models.CharField(max_length=50)
    autoclose = models.IntegerField(db_column='autoClose')  # Field name made lowercase.
    autoclosemail = models.CharField(db_column='autoCloseMail', max_length=3)  # Field name made lowercase.
    smtp_host = models.CharField(max_length=100)
    smtp_user = models.CharField(max_length=100)
    smtp_pass = models.CharField(max_length=100)
    smtp_port = models.IntegerField()
    smtp_security = models.CharField(max_length=10)
    smtp_debug = models.CharField(max_length=3)
    prodkey = models.CharField(db_column='prodKey', max_length=60)  # Field name made lowercase.
    publicfooter = models.TextField(db_column='publicFooter', blank=True, null=True)  # Field name made lowercase.
    adminfooter = models.TextField(db_column='adminFooter', blank=True, null=True)  # Field name made lowercase.
    encoderversion = models.CharField(db_column='encoderVersion', max_length=5)  # Field name made lowercase.
    softwareversion = models.CharField(db_column='softwareVersion', max_length=10)  # Field name made lowercase.
    apikey = models.CharField(db_column='apiKey', max_length=100)  # Field name made lowercase.
    apilog = models.CharField(db_column='apiLog', max_length=3)  # Field name made lowercase.
    apihandlers = models.CharField(db_column='apiHandlers', max_length=100)  # Field name made lowercase.
    recaptchapublickey = models.CharField(db_column='recaptchaPublicKey', max_length=250)  # Field name made lowercase.
    recaptchaprivatekey = models.CharField(db_column='recaptchaPrivateKey', max_length=250)  # Field name made lowercase.
    encaplogin = models.CharField(db_column='enCapLogin', max_length=3)  # Field name made lowercase.
    sysstatus = models.CharField(max_length=3)
    autoenable = models.DateField()
    disputes = models.CharField(max_length=3)
    offlinereason = models.TextField(db_column='offlineReason', blank=True, null=True)  # Field name made lowercase.
    createpref = models.CharField(db_column='createPref', max_length=3)  # Field name made lowercase.
    createacc = models.CharField(db_column='createAcc', max_length=3)  # Field name made lowercase.
    loginlimit = models.IntegerField(db_column='loginLimit')  # Field name made lowercase.
    bantime = models.IntegerField(db_column='banTime')  # Field name made lowercase.
    tickethistory = models.CharField(db_column='ticketHistory', max_length=3)  # Field name made lowercase.
    backupemails = models.TextField(db_column='backupEmails', blank=True, null=True)  # Field name made lowercase.
    closenotify = models.CharField(max_length=3)
    minpassvalue = models.IntegerField(db_column='minPassValue')  # Field name made lowercase.
    accprofnotify = models.CharField(db_column='accProfNotify', max_length=3)  # Field name made lowercase.
    newaccnotify = models.CharField(db_column='newAccNotify', max_length=3)  # Field name made lowercase.
    recaptchatheme = models.CharField(db_column='recaptchaTheme', max_length=20)  # Field name made lowercase.
    recaptchalang = models.CharField(db_column='recaptchaLang', max_length=10)  # Field name made lowercase.
    enablelog = models.CharField(db_column='enableLog', max_length=3)  # Field name made lowercase.
    defkeeplogs = models.CharField(db_column='defKeepLogs', max_length=100)  # Field name made lowercase.
    mintickdigits = models.IntegerField(db_column='minTickDigits')  # Field name made lowercase.
    enablemail = models.CharField(db_column='enableMail', max_length=3)  # Field name made lowercase.
    imap_debug = models.CharField(max_length=3)
    imap_param = models.CharField(max_length=10)
    imap_memory = models.CharField(max_length=3)
    imap_timeout = models.CharField(max_length=3)
    imap_attach = models.CharField(max_length=3)
    imap_notify = models.CharField(max_length=3)
    disputeadminstop = models.CharField(db_column='disputeAdminStop', max_length=3)  # Field name made lowercase.
    faqcounts = models.CharField(max_length=3)

    class Meta:
        managed = False
        db_table = 'msp_settings'


class MspTicketfields(models.Model):
    ticketid = models.CharField(db_column='ticketID', max_length=20)  # Field name made lowercase.
    fieldid = models.IntegerField(db_column='fieldID')  # Field name made lowercase.
    replyid = models.IntegerField(db_column='replyID')  # Field name made lowercase.
    fielddata = models.TextField(db_column='fieldData', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_ticketfields'


class MspTickethistory(models.Model):
    ts = models.IntegerField()
    ticketid = models.IntegerField(db_column='ticketID')  # Field name made lowercase.
    action = models.TextField(blank=True, null=True)
    ip = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'msp_tickethistory'


class MspTickets(models.Model):
    ts = models.IntegerField()
    lastrevision = models.IntegerField()
    department = models.IntegerField()
    assignedto = models.CharField(max_length=200)
    visitorid = models.IntegerField(db_column='visitorID')  # Field name made lowercase.
    subject = models.CharField(max_length=250)
    mailbodyfilter = models.CharField(db_column='mailBodyFilter', max_length=30)  # Field name made lowercase.
    comments = models.TextField(blank=True, null=True)
    priority = models.CharField(max_length=250)
    replystatus = models.CharField(db_column='replyStatus', max_length=7)  # Field name made lowercase.
    ticketstatus = models.CharField(db_column='ticketStatus', max_length=6)  # Field name made lowercase.
    ipaddresses = models.CharField(db_column='ipAddresses', max_length=250)  # Field name made lowercase.
    ticketnotes = models.TextField(db_column='ticketNotes', blank=True, null=True)  # Field name made lowercase.
    isdisputed = models.CharField(db_column='isDisputed', max_length=3)  # Field name made lowercase.
    dispostpriv = models.CharField(db_column='disPostPriv', max_length=3)  # Field name made lowercase.
    source = models.CharField(max_length=10)
    spamflag = models.CharField(db_column='spamFlag', max_length=3)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_tickets'


class MspUserdepts(models.Model):
    userid = models.IntegerField(db_column='userID')  # Field name made lowercase.
    deptid = models.IntegerField(db_column='deptID')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'msp_userdepts'


class MspUsers(models.Model):
    ts = models.IntegerField()
    name = models.CharField(max_length=100)
    email = models.CharField(max_length=250)
    email2 = models.TextField(blank=True, null=True)
    accpass = models.CharField(max_length=40)
    signature = models.TextField(blank=True, null=True)
    notify = models.CharField(max_length=3)
    pageaccess = models.TextField(db_column='pageAccess', blank=True, null=True)  # Field name made lowercase.
    emailsigs = models.CharField(db_column='emailSigs', max_length=3)  # Field name made lowercase.
    notepadenable = models.CharField(db_column='notePadEnable', max_length=3)  # Field name made lowercase.
    delpriv = models.CharField(db_column='delPriv', max_length=3)  # Field name made lowercase.
    namefrom = models.CharField(db_column='nameFrom', max_length=250)  # Field name made lowercase.
    emailfrom = models.CharField(db_column='emailFrom', max_length=250)  # Field name made lowercase.
    assigned = models.CharField(max_length=3)
    timezone = models.CharField(max_length=50)
    enabled = models.CharField(max_length=3)
    notes = models.TextField(blank=True, null=True)
    tickethistory = models.CharField(db_column='ticketHistory', max_length=3)  # Field name made lowercase.
    enablelog = models.CharField(db_column='enableLog', max_length=3)  # Field name made lowercase.
    mailbox = models.CharField(max_length=3)
    mailfolders = models.IntegerField(db_column='mailFolders')  # Field name made lowercase.
    maildeletion = models.CharField(db_column='mailDeletion', max_length=3)  # Field name made lowercase.
    mailscreen = models.CharField(db_column='mailScreen', max_length=3)  # Field name made lowercase.
    mailcopy = models.CharField(db_column='mailCopy', max_length=3)  # Field name made lowercase.
    mailpurge = models.IntegerField(db_column='mailPurge')  # Field name made lowercase.
    addpages = models.TextField(blank=True, null=True)
    mergeperms = models.CharField(max_length=3)
    digest = models.CharField(max_length=3)
    digestasg = models.CharField(max_length=3)
    profile = models.CharField(max_length=3)
    helplink = models.CharField(max_length=3)
    defdays = models.IntegerField(db_column='defDays')  # Field name made lowercase.
    editperms = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'msp_users'


class MspUsersaccess(models.Model):
    page = models.CharField(max_length=100)
    userid = models.CharField(db_column='userID', max_length=250)  # Field name made lowercase.
    type = models.CharField(max_length=32)

    class Meta:
        managed = False
        db_table = 'msp_usersaccess'


class MusicTracks(models.Model):
    user_id = models.IntegerField()
    location_id = models.IntegerField()
    audio_link = models.CharField(max_length=500)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'music_tracks'


class MyNotes(models.Model):
    users_id = models.IntegerField()
    session_id = models.IntegerField()
    sesssion_title = models.CharField(max_length=255)
    session_type = models.CharField(max_length=100)
    status = models.IntegerField(blank=True, null=True)
    created = models.DateTimeField()
    description = models.TextField(blank=True, null=True)
    program_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'my_notes'


class MyVideos(models.Model):
    userid = models.IntegerField()
    title = models.CharField(max_length=255)
    startaudio = models.TextField()
    logo = models.TextField()
    allslides = models.TextField()
    credits = models.TextField()
    endslide = models.TextField()
    endaudio = models.TextField()
    datetime = models.IntegerField()
    status = models.IntegerField()
    srno = models.CharField(max_length=25)
    session = models.CharField(max_length=255)
    video_url = models.TextField()
    subtitles = models.TextField()

    class Meta:
        managed = False
        db_table = 'my_videos'


class Newsletter(models.Model):
    location_id = models.IntegerField()
    quote = models.TextField(blank=True, null=True)
    tips = models.TextField(blank=True, null=True)
    step_1 = models.TextField(db_column='step-1', blank=True, null=True)  # Field renamed to remove unsuitable characters.
    step_2 = models.TextField(db_column='step-2', blank=True, null=True)  # Field renamed to remove unsuitable characters.
    step_3 = models.TextField(db_column='step-3', blank=True, null=True)  # Field renamed to remove unsuitable characters.
    know = models.TextField(blank=True, null=True)
    date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'newsletter'


class NotificationContent(models.Model):
    notification_id = models.IntegerField()
    content = models.TextField()

    class Meta:
        managed = False
        db_table = 'notification_content'


class Notifications(models.Model):
    title = models.CharField(max_length=250)
    email = models.IntegerField()
    app = models.IntegerField()
    done_mail = models.IntegerField()
    daily_reminder = models.IntegerField()
    recipients = models.TextField(blank=True, null=True)
    reminder = models.TextField(blank=True, null=True)
    message = models.TextField(blank=True, null=True)
    created = models.DateTimeField()
    rank = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'notifications'


class OnboardingCheck(models.Model):
    user_id = models.IntegerField()
    status = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'onboarding_check'


class OnboardingChecklistSessions(models.Model):
    ref = models.CharField(max_length=250, blank=True, null=True)
    title = models.TextField()
    description = models.TextField()
    days = models.IntegerField(blank=True, null=True)
    learning_objects = models.TextField(blank=True, null=True)
    session_preview = models.CharField(max_length=128, blank=True, null=True)
    pdf_link = models.CharField(max_length=1000, blank=True, null=True)
    video_link = models.TextField(blank=True, null=True)
    deleted = models.IntegerField()
    active = models.IntegerField()
    brand_id = models.IntegerField()
    step_nb = models.IntegerField()
    times = models.CharField(max_length=255)
    pdf_link1 = models.CharField(max_length=1000, blank=True, null=True)
    pdf_link2 = models.CharField(max_length=1000, blank=True, null=True)
    audio_link = models.CharField(max_length=255, blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    quiz = models.IntegerField(blank=True, null=True)
    show_answers_on_fail = models.IntegerField(blank=True, null=True)
    pdf_link3 = models.CharField(max_length=500, blank=True, null=True)
    type = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)
    session_icon = models.CharField(max_length=250, blank=True, null=True)
    force_timer = models.TextField(blank=True, null=True)
    verification_type = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    intro_video_check = models.IntegerField(blank=True, null=True)
    outro_video_check = models.IntegerField(blank=True, null=True)
    questions = models.IntegerField(blank=True, null=True)
    admin_verify = models.IntegerField()
    account_id = models.IntegerField()
    is_corporate = models.IntegerField()
    is_edit = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'onboarding_checklist_sessions'


class OnboardingPrograms(models.Model):
    user_id = models.IntegerField()
    brand_id = models.IntegerField()
    account_id = models.IntegerField(blank=True, null=True)
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True, null=True)
    active = models.IntegerField(blank=True, null=True)
    deleted = models.IntegerField(blank=True, null=True)
    is_corporate = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'onboarding_programs'


class OnboardingQuestions(models.Model):
    question_text = models.TextField()
    session_id = models.IntegerField()
    qtype = models.IntegerField(db_comment='5-upload video')
    image = models.CharField(max_length=255, blank=True, null=True)
    media_type = models.CharField(max_length=50)
    includes = models.CharField(max_length=255)
    times = models.CharField(max_length=15)
    user_id = models.CharField(max_length=50)
    is_true_false = models.CharField(max_length=11)

    class Meta:
        managed = False
        db_table = 'onboarding_questions'


class OnboardingQuestionsAnswers(models.Model):
    answer_text = models.TextField()
    answer_validity = models.IntegerField()
    question_id = models.IntegerField()
    user_id = models.IntegerField()
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'onboarding_questions_answers'


class OnboardingQuizAnwers(models.Model):
    user_id = models.IntegerField()
    session_id = models.CharField(max_length=11, blank=True, null=True)
    program_id = models.IntegerField(blank=True, null=True)
    answer = models.CharField(max_length=500)
    question = models.CharField(max_length=500)
    created = models.DateTimeField()
    point = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'onboarding_quiz_anwers'


class Packages(models.Model):
    name = models.TextField()
    modules = models.TextField()
    users = models.CharField(max_length=10, blank=True, null=True)
    gb = models.CharField(max_length=10, blank=True, null=True)
    price = models.CharField(max_length=10, blank=True, null=True)
    stitle = models.TextField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'packages'


class PartnerFiles(models.Model):
    title = models.CharField(max_length=250, blank=True, null=True)
    file_link = models.CharField(max_length=250, blank=True, null=True)
    partner_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'partner_files'


class PaymentSettings(models.Model):
    user_id = models.IntegerField()
    stripe_details = models.TextField()
    createdon = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'payment_settings'


class Payments(models.Model):
    user = models.CharField(max_length=100)
    pay_for = models.CharField(max_length=50)
    transaction_id = models.CharField(max_length=100)
    amount = models.CharField(max_length=11)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'payments'


class Pdp(models.Model):
    user_id = models.IntegerField()
    location_id = models.IntegerField()
    title = models.CharField(max_length=250)
    message = models.TextField()
    user_type = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'pdp'


class PdpCategory(models.Model):
    pdp_id = models.IntegerField()
    title = models.CharField(max_length=250)
    name_of_response = models.TextField()

    class Meta:
        managed = False
        db_table = 'pdp_category'


class PdpQuestions(models.Model):
    category_id = models.IntegerField()
    question = models.TextField()
    answer = models.TextField(blank=True, null=True)
    comment_check = models.IntegerField(blank=True, null=True)
    weighted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'pdp_questions'


class PermData(models.Model):
    id = models.BigAutoField(primary_key=True)
    permkey = models.CharField(db_column='permKey', unique=True, max_length=64)  # Field name made lowercase.
    permname = models.CharField(db_column='permName', max_length=30)  # Field name made lowercase.
    setting_orders = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'perm_data'


class PilotUsers(models.Model):
    user_id = models.IntegerField()
    user_type = models.IntegerField()
    department_id = models.IntegerField()
    program_id = models.IntegerField()
    bootcamp_id = models.IntegerField()
    status = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'pilot_users'


class PlatformInfo(models.Model):
    type = models.CharField(max_length=22)
    description = models.TextField()
    date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'platform_info'


class PostComments(models.Model):
    post_id = models.IntegerField()
    user_id = models.IntegerField()
    comment = models.TextField(db_collation='utf8mb4_unicode_ci')
    parent_id = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'post_comments'


class PostLikes(models.Model):
    post_id = models.IntegerField()
    user_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'post_likes'


class PostReactions(models.Model):
    comment_id = models.IntegerField()
    user_id = models.IntegerField()
    reaction_type = models.CharField(max_length=20, db_collation='utf8mb4_bin', blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'post_reactions'


class Posts(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    account_id = models.IntegerField(blank=True, null=True)
    content_id = models.IntegerField(blank=True, null=True)
    type = models.CharField(max_length=12)
    meta = models.TextField(db_collation='utf8mb4_bin', blank=True, null=True)
    assign_detail = models.TextField(blank=True, null=True)
    deleted = models.IntegerField()
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'posts'


class ProductBook(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    book_title = models.CharField(max_length=250, blank=True, null=True)
    auth_name = models.CharField(max_length=250, blank=True, null=True)
    copyright = models.TextField(blank=True, null=True)
    disclaimer = models.TextField(blank=True, null=True)
    page_title = models.CharField(max_length=250, blank=True, null=True)
    page_content = models.TextField(blank=True, null=True)
    page_title_2 = models.CharField(max_length=250, blank=True, null=True)
    page_content_2 = models.TextField(blank=True, null=True)
    cheader = models.CharField(max_length=250, blank=True, null=True)
    cfooter = models.CharField(max_length=250, blank=True, null=True)
    page6image = models.CharField(max_length=250, blank=True, null=True)
    pimage = models.CharField(max_length=250, blank=True, null=True)
    ccc = models.CharField(max_length=250, blank=True, null=True)
    menu_print = models.CharField(max_length=250, blank=True, null=True)
    note_color = models.CharField(max_length=250, blank=True, null=True)
    created = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'product_book'


class ProductFlagRescind(models.Model):
    users_id = models.IntegerField(blank=True, null=True)
    menu_id = models.IntegerField(blank=True, null=True)
    section_id = models.IntegerField(blank=True, null=True)
    rescind = models.TextField(blank=True, null=True)
    stamp = models.CharField(max_length=255, blank=True, null=True)
    ftype = models.CharField(max_length=25, db_comment='Completed-Marked-Rescind')
    type = models.IntegerField(db_comment='1-menu(menu_id = users_menu_section_state) | 2-menu detail(menu_id = users_menu_section_detail_state)')
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'product_flag_rescind'


class ProductLocationDetails(models.Model):
    location_id = models.IntegerField(blank=True, null=True)
    product_id = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'product_location_details'


class ProgramExamUserAnswer(models.Model):
    user_id = models.IntegerField()
    question = models.IntegerField()
    answer = models.CharField(max_length=250)
    program_id = models.IntegerField()
    exam_type = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'program_exam_user_answer'


class ProgramSessions(models.Model):
    ref = models.CharField(max_length=250, blank=True, null=True)
    title = models.TextField()
    description = models.TextField()
    learning_objects = models.TextField(blank=True, null=True)
    session_preview = models.CharField(max_length=128, blank=True, null=True)
    pdf_link = models.CharField(max_length=1000, blank=True, null=True)
    video_link = models.TextField(blank=True, null=True)
    deleted = models.IntegerField()
    active = models.IntegerField()
    brand_id = models.IntegerField()
    step_nb = models.IntegerField()
    times = models.CharField(max_length=255)
    pdf_link1 = models.CharField(max_length=1000, blank=True, null=True)
    pdf_link2 = models.CharField(max_length=1000, blank=True, null=True)
    audio_link = models.CharField(max_length=255, blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    quiz = models.IntegerField(blank=True, null=True)
    show_answers_on_fail = models.IntegerField(blank=True, null=True)
    pdf_link3 = models.CharField(max_length=500, blank=True, null=True)
    type = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)
    session_icon = models.CharField(max_length=250, blank=True, null=True)
    force_timer = models.TextField(blank=True, null=True)
    verification_type = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    intro_video_check = models.IntegerField(blank=True, null=True)
    outro_video_check = models.IntegerField(blank=True, null=True)
    questions = models.IntegerField(blank=True, null=True)
    admin_verify = models.IntegerField()
    account_id = models.IntegerField()
    is_corporate = models.IntegerField()
    is_edit = models.IntegerField()
    is_video_subtitle = models.IntegerField(db_comment='0-NO | 1-Yes\t')
    default_language = models.IntegerField(blank=True, null=True)
    second_language = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'program_sessions'


class ProgramSessionsHistoryLog(models.Model):
    program_sess_id = models.IntegerField(db_comment='table - program_sessions')
    user_id = models.IntegerField(db_comment='who change it')
    ref = models.CharField(max_length=250, blank=True, null=True)
    title = models.TextField(blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    verification_type = models.IntegerField(blank=True, null=True)
    video_link = models.TextField(blank=True, null=True)
    times = models.CharField(max_length=255, blank=True, null=True)
    pdf_link1 = models.CharField(max_length=1000, blank=True, null=True)
    pdf_link2 = models.CharField(max_length=1000, blank=True, null=True)
    pdf_link3 = models.CharField(max_length=500, blank=True, null=True)
    audio_link = models.CharField(max_length=255, blank=True, null=True)
    pdf_link = models.CharField(max_length=1000, blank=True, null=True)
    show_answers_on_fail = models.IntegerField(blank=True, null=True)
    intro_video_check = models.IntegerField(blank=True, null=True)
    outro_video_check = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'program_sessions_history_log'


class ProgramStateStatusHistory(models.Model):
    user_by = models.IntegerField()
    user_to = models.IntegerField()
    program_id = models.IntegerField()
    status = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'program_state_status_history'


class ProgramSubHeading(models.Model):
    program_id = models.IntegerField(blank=True, null=True)
    title = models.TextField(blank=True, null=True)
    type = models.CharField(max_length=13, blank=True, null=True)
    rank = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'program_sub_heading'


class Prompts(models.Model):
    title = models.CharField(max_length=255)
    type = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    user_id = models.IntegerField()
    is_active = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'prompts'


class Punits(models.Model):
    name = models.CharField(max_length=255)
    account_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'punits'


class PushNotification(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    token = models.TextField(blank=True, null=True)
    title = models.CharField(max_length=250)
    body = models.CharField(max_length=250)
    image = models.CharField(max_length=50, blank=True, null=True)
    forward_to = models.CharField(max_length=50, blank=True, null=True)
    status = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'push_notification'


class QuizAnwers(models.Model):
    user_id = models.IntegerField()
    session_id = models.CharField(max_length=11, blank=True, null=True)
    program_id = models.IntegerField(blank=True, null=True)
    accreditation_id = models.IntegerField(blank=True, null=True)
    bootcamp_id = models.IntegerField(blank=True, null=True)
    answer = models.CharField(max_length=500)
    question = models.CharField(max_length=500)
    created = models.DateTimeField()
    point = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'quiz_anwers'


class QuizAnwersAdv(models.Model):
    user_id = models.IntegerField()
    session_id = models.IntegerField()
    program_id = models.IntegerField()
    bootcamp_id = models.IntegerField()
    answer = models.CharField(max_length=500)
    question = models.CharField(max_length=500)
    created = models.DateTimeField()
    point = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'quiz_anwers_adv'


class RedFlagSetting(models.Model):
    location_id = models.IntegerField(blank=True, null=True)
    account_id = models.IntegerField(blank=True, null=True)
    status = models.IntegerField()
    created_on = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'red_flag_setting'


class RequestPermissions(models.Model):
    role_id = models.IntegerField()
    name = models.CharField(max_length=250, blank=True, null=True)
    url = models.CharField(max_length=250)
    permission = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'request_permissions'


class RestMenu(models.Model):
    menu_name = models.CharField(max_length=250)
    description = models.TextField(blank=True, null=True)
    video = models.CharField(max_length=250, blank=True, null=True)
    image = models.CharField(max_length=250, blank=True, null=True)
    brand_id = models.IntegerField()
    archived = models.IntegerField()
    step_nb = models.IntegerField()
    program_ids = models.CharField(max_length=255)
    dep_id = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    account_id = models.IntegerField(blank=True, null=True)
    quiz = models.CharField(max_length=3)
    is_created_by_master = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'rest_menu'


class RestMenuItemPrices(models.Model):
    item_id = models.IntegerField()
    title = models.CharField(max_length=250, blank=True, null=True)
    price = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'rest_menu_item_prices'


class RestMenuItems(models.Model):
    section_id = models.IntegerField(blank=True, null=True)
    item_name = models.TextField(blank=True, null=True)
    item_description = models.TextField(blank=True, null=True)
    price_title = models.CharField(max_length=250, blank=True, null=True)
    item_price = models.CharField(max_length=50, blank=True, null=True)
    photo = models.CharField(max_length=128, blank=True, null=True)
    timetop = models.CharField(max_length=255, blank=True, null=True)
    can_add = models.CharField(max_length=255, blank=True, null=True)
    can_remove = models.CharField(max_length=255, blank=True, null=True)
    tableware = models.CharField(max_length=255, blank=True, null=True)
    serverwith = models.CharField(max_length=255, blank=True, null=True)
    allergens = models.TextField(blank=True, null=True)
    archived = models.IntegerField()
    ican_add = models.IntegerField(blank=True, null=True)
    itimetop = models.IntegerField(blank=True, null=True)
    ican_remove = models.IntegerField(blank=True, null=True)
    itableware = models.IntegerField(blank=True, null=True)
    iserverwith = models.IntegerField(blank=True, null=True)
    iallergens = models.IntegerField(blank=True, null=True)
    others = models.TextField(blank=True, null=True)
    iothers = models.IntegerField(blank=True, null=True)
    iitem_price = models.IntegerField(blank=True, null=True)
    step_nb = models.IntegerField(blank=True, null=True)
    servings_with = models.CharField(max_length=255, blank=True, null=True)
    iservings_with = models.IntegerField(blank=True, null=True)
    ising = models.IntegerField(blank=True, null=True)
    yunit = models.CharField(max_length=50, blank=True, null=True)
    yamount = models.CharField(max_length=255, blank=True, null=True)
    video = models.TextField(blank=True, null=True)
    category = models.IntegerField(blank=True, null=True)
    ngcostunit = models.CharField(max_length=20, blank=True, null=True)
    ngcostunitusage = models.CharField(max_length=25, blank=True, null=True)
    ngcostunitprod = models.CharField(max_length=25, blank=True, null=True)
    type = models.IntegerField(blank=True, null=True)
    ioverview = models.IntegerField(blank=True, null=True)
    overview = models.TextField(blank=True, null=True)
    pdf_link = models.TextField(blank=True, null=True)
    is_corporate = models.IntegerField()
    intro_video_check = models.IntegerField(blank=True, null=True)
    outro_video_check = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'rest_menu_items'


class RevenueSegment(models.Model):
    name = models.CharField(max_length=250)
    licence_distribution = models.IntegerField()
    licence_path_1 = models.IntegerField()
    licence_path_2 = models.IntegerField()
    licence_commission = models.IntegerField()
    integration_distribution = models.IntegerField()
    integration_path_1 = models.IntegerField()
    integration_path_2 = models.IntegerField()
    integration_commission = models.IntegerField()
    training_distribution = models.IntegerField()
    training_path_1 = models.IntegerField()
    training_path_2 = models.IntegerField()
    training_commission = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'revenue_segment'


class RoleData(models.Model):
    id = models.BigAutoField(primary_key=True)
    rolename = models.CharField(db_column='roleName', unique=True, max_length=32)  # Field name made lowercase.
    roledescription = models.TextField(db_column='roleDescription', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'role_data'


class RolePerms(models.Model):
    id = models.BigAutoField(primary_key=True)
    roleid = models.BigIntegerField(db_column='roleID')  # Field name made lowercase.
    permid = models.BigIntegerField(db_column='permID')  # Field name made lowercase.
    value = models.IntegerField()
    adddate = models.DateTimeField(db_column='addDate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'role_perms'
        unique_together = (('roleid', 'permid'),)


class SaveUserAnswer(models.Model):
    user_id = models.IntegerField()
    question = models.IntegerField()
    answer = models.CharField(max_length=100)
    session_id = models.IntegerField()
    program_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'save_user_answer'


class SaveUserAnswerAccreditation(models.Model):
    user_id = models.IntegerField()
    question = models.IntegerField()
    answer = models.CharField(max_length=250)
    session_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'save_user_answer_accreditation'


class SaveUserAnswerAdv(models.Model):
    user_id = models.IntegerField()
    question = models.IntegerField()
    answer = models.CharField(max_length=250)
    session_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'save_user_answer_adv'


class SaveUserAnswerMenu(models.Model):
    user_id = models.IntegerField()
    question = models.IntegerField()
    answer = models.IntegerField()
    menu_id = models.IntegerField()
    section_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'save_user_answer_menu'


class SaveUserAnswerOri(models.Model):
    user_id = models.IntegerField()
    question = models.IntegerField()
    answer = models.CharField(max_length=250)
    session_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'save_user_answer_ori'


class ScheduleMailSend(models.Model):
    schedule_id = models.IntegerField(db_comment='shedule table id')
    content = models.TextField()
    attachment = models.TextField()
    createddate = models.IntegerField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.
    status = models.IntegerField(db_comment='1-Active 2-Delete')

    class Meta:
        managed = False
        db_table = 'schedule_mail_send'


class ScheduleStatus(models.Model):
    schedule_id = models.IntegerField()
    user_id = models.IntegerField()
    status = models.IntegerField()
    date = models.DateTimeField(blank=True, null=True)
    accepted_date = models.DateTimeField(blank=True, null=True)
    declined_date = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'schedule_status'


class SectionDetailQuizAnswers(models.Model):
    user_id = models.IntegerField()
    section_id = models.IntegerField()
    program_id = models.IntegerField()
    menu_id = models.IntegerField()
    answer = models.CharField(max_length=500)
    question = models.CharField(max_length=500)
    created = models.DateTimeField(blank=True, null=True)
    point = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'section_detail_quiz_answers'


class SectionQuestions(models.Model):
    question_text = models.TextField(db_collation='utf8mb3_general_ci')
    section_id = models.IntegerField()
    item_id = models.IntegerField(blank=True, null=True)
    qtype = models.IntegerField()
    section_type = models.IntegerField()
    media_type = models.IntegerField()
    image = models.CharField(max_length=255, db_collation='utf8mb3_general_ci', blank=True, null=True)
    includes = models.CharField(max_length=255, db_collation='utf8mb3_general_ci')
    times = models.CharField(max_length=15, db_collation='utf8mb3_general_ci')
    user_id = models.IntegerField()
    is_true_false = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'section_questions'


class SectionQuestionsAnswers(models.Model):
    answer_text = models.TextField(db_collation='utf8mb3_general_ci')
    answer_validity = models.IntegerField()
    question_id = models.IntegerField()
    user_id = models.IntegerField()
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'section_questions_answers'


class SectionQuizAnwers(models.Model):
    user_id = models.IntegerField()
    section_id = models.IntegerField()
    program_id = models.IntegerField()
    menu_id = models.IntegerField()
    answer = models.CharField(max_length=500)
    question = models.CharField(max_length=500)
    created = models.DateTimeField(blank=True, null=True)
    point = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'section_quiz_anwers'


class SessionApprovalHistory(models.Model):
    user_id = models.IntegerField()
    session_id = models.IntegerField()
    type = models.CharField(max_length=11)
    status = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'session_approval_history'


class SessionQuizHistory(models.Model):
    user_id = models.IntegerField()
    quiz_type = models.CharField(max_length=100)
    session_type = models.CharField(max_length=100)
    session_id = models.IntegerField()
    program_id = models.IntegerField(blank=True, null=True)
    status = models.CharField(max_length=100, blank=True, null=True)
    score = models.IntegerField(blank=True, null=True)
    created = models.DateField()

    class Meta:
        managed = False
        db_table = 'session_quiz_history'


class SessionReviewNote(models.Model):
    user_id = models.IntegerField()
    session_id = models.IntegerField()
    type = models.CharField(max_length=11)
    note = models.TextField()
    status = models.IntegerField()
    view_by = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'session_review_note'


class SessionVideoClip(models.Model):
    session_id = models.IntegerField()
    user_id = models.IntegerField()
    session_type = models.CharField(max_length=11)
    video_link = models.CharField(max_length=500)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'session_video_clip'


class SessionVideoViews(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    session_id = models.IntegerField(blank=True, null=True)
    count = models.IntegerField()
    type = models.IntegerField(blank=True, null=True, db_comment='1-orientation 2-program 3-advance program 4-onboarding')
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'session_video_views'


class SessionsQuestions(models.Model):
    question_text = models.TextField()
    session_id = models.IntegerField()
    qtype = models.IntegerField()
    image = models.CharField(max_length=255, blank=True, null=True)
    media_type = models.CharField(max_length=50)
    includes = models.CharField(max_length=255)
    times = models.CharField(max_length=15)
    user_id = models.CharField(max_length=50)
    is_true_false = models.CharField(max_length=11)

    class Meta:
        managed = False
        db_table = 'sessions_questions'


class SessionsQuestionsAnswers(models.Model):
    answer_text = models.TextField()
    answer_validity = models.IntegerField()
    question_id = models.IntegerField()
    user_id = models.IntegerField()
    deleted = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'sessions_questions_answers'


class SessionsVideoActions(models.Model):
    id = models.BigAutoField(primary_key=True)
    session_id = models.IntegerField()
    type = models.CharField(max_length=50)
    user_id = models.IntegerField()
    like = models.IntegerField(db_comment='1=>like,0=>unlike')
    dislike = models.IntegerField(db_comment="1=>dislike,0=>'none'")
    created = models.DateTimeField()
    modified = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'sessions_video_actions'


class SharedNotesMapped(models.Model):
    note_id = models.IntegerField()
    sender_id = models.IntegerField()
    receiver_id = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'shared_notes_mapped'


class Shedule(models.Model):
    sub_event_id = models.IntegerField()
    title = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    happen = models.DateTimeField()
    sender = models.IntegerField()
    reciver = models.TextField(blank=True, null=True)
    created = models.DateTimeField()
    sid = models.IntegerField()
    stype = models.CharField(max_length=25)
    duration = models.CharField(max_length=50, blank=True, null=True)
    guests = models.TextField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    brand_id = models.IntegerField(blank=True, null=True)
    deleted = models.IntegerField()
    active = models.IntegerField()
    reminder_check = models.IntegerField()
    show_answers_on_fail = models.IntegerField()
    start_code = models.CharField(max_length=50)
    end_code = models.CharField(max_length=50)
    other_info = models.TextField(blank=True, null=True)
    qr_color_code = models.CharField(max_length=8, blank=True, null=True, db_comment='user selected color code for qr ')
    event_qrcode_color = models.CharField(max_length=8, blank=True, null=True)
    quiz_qrcode_color = models.CharField(max_length=8, blank=True, null=True)
    feedback_check = models.TextField()
    passing_grade = models.IntegerField()
    re_use = models.IntegerField()
    group_name = models.CharField(max_length=250, blank=True, null=True)
    ai_quiz_instructor = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'shedule'


class SpaceUrl(models.Model):
    title = models.TextField()
    url = models.TextField()
    updated_at = models.DateTimeField(blank=True, null=True)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'space_url'


class SubtitlesFiles(models.Model):
    job_id = models.IntegerField()
    file_type = models.CharField(max_length=3)
    file_path = models.CharField(max_length=255)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'subtitles_files'


class SubtitlesJobs(models.Model):
    user_id = models.IntegerField()
    video_path = models.CharField(max_length=255)
    status = models.CharField(max_length=10, blank=True, null=True)
    output_path = models.CharField(max_length=255, blank=True, null=True)
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'subtitles_jobs'


class SupportMessage(models.Model):
    msg = models.TextField()
    details = models.TextField()
    datetime = models.DateTimeField()
    hash = models.TextField()
    user_id = models.IntegerField()
    parent_id = models.IntegerField()
    support = models.IntegerField()
    isread = models.IntegerField()
    status = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'support_message'


class SupportReply(models.Model):
    msg_id = models.IntegerField()
    support = models.IntegerField()
    message = models.TextField()
    datetime = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'support_reply'


class TaskDuration(models.Model):
    task_id = models.IntegerField()
    start = models.DateTimeField()
    duration = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'task_duration'


class TaskStatusHistory(models.Model):
    task_id = models.IntegerField()
    user_id = models.IntegerField(blank=True, null=True)
    status = models.IntegerField()
    created = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'task_status_history'


class TblLicense(models.Model):
    user_id = models.IntegerField(db_comment='users(id)')
    brand = models.IntegerField()
    country = models.IntegerField()
    location = models.IntegerField()
    users = models.IntegerField()
    subscription_id = models.CharField(max_length=255)
    plantype = models.IntegerField(db_column='planType')  # Field name made lowercase.
    subscription_start = models.IntegerField()
    subscription_end = models.IntegerField()
    secondpayout = models.IntegerField(db_column='secondPayout')  # Field name made lowercase.
    status = models.IntegerField(db_comment='1: Active 2: Delete')

    class Meta:
        managed = False
        db_table = 'tbl_license'


class TblUserFeature(models.Model):
    userid = models.IntegerField(db_column='userId', db_comment='users(id)')  # Field name made lowercase.
    transaictionid = models.IntegerField(db_column='transaIctionId', db_comment='tbl_user_transaction(id)')  # Field name made lowercase.
    featurename = models.CharField(db_column='featureName', max_length=250)  # Field name made lowercase.
    featurekey = models.CharField(db_column='featureKey', max_length=250)  # Field name made lowercase.
    quantity = models.IntegerField()
    type = models.IntegerField()
    status = models.IntegerField(db_comment='1: Active | 2: delete')

    class Meta:
        managed = False
        db_table = 'tbl_user_feature'


class TblUserTransaction(models.Model):
    userid = models.IntegerField(db_column='userId', blank=True, null=True, db_comment='users(id)')  # Field name made lowercase.
    program_id = models.IntegerField(blank=True, null=True)
    subscription_id = models.CharField(max_length=250, blank=True, null=True)
    payment_method_id = models.CharField(max_length=250, blank=True, null=True)
    customer_id = models.CharField(max_length=250, blank=True, null=True)
    plantype = models.IntegerField(db_column='planType', blank=True, null=True)  # Field name made lowercase.
    subscription_start = models.IntegerField(blank=True, null=True)
    subscription_end = models.IntegerField(blank=True, null=True)
    secondpayout = models.IntegerField(db_column='secondPayout', blank=True, null=True)  # Field name made lowercase.
    renewamount = models.IntegerField(db_column='renewAmount', blank=True, null=True)  # Field name made lowercase.
    renewpaymentstatus = models.IntegerField(db_column='renewPaymentStatus')  # Field name made lowercase.
    paymentcount = models.IntegerField(db_column='paymentCount')  # Field name made lowercase.
    status = models.IntegerField(db_comment='1: Active 2: Delete')
    error_log = models.TextField(blank=True, null=True)
    receipt_url = models.CharField(max_length=250, blank=True, null=True)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tbl_user_transaction'


class TemplateSettings(models.Model):
    location_id = models.IntegerField()
    brand_id = models.IntegerField()
    logo = models.CharField(max_length=250, blank=True, null=True)
    background_img = models.CharField(max_length=250, blank=True, null=True)
    cover_image = models.CharField(max_length=250, blank=True, null=True)
    orientation_description = models.TextField(db_collation='utf8mb3_general_ci', blank=True, null=True)
    program_description = models.TextField(db_collation='utf8mb3_general_ci', blank=True, null=True)
    advance_description = models.TextField(db_collation='utf8mb3_general_ci', blank=True, null=True)
    product_description = models.TextField(db_collation='utf8mb3_general_ci', blank=True, null=True)
    mvv_description = models.TextField(db_collation='utf8mb3_general_ci', blank=True, null=True)
    orientation_title = models.CharField(max_length=250, blank=True, null=True)
    program_title = models.CharField(max_length=250, blank=True, null=True)
    product_title = models.CharField(max_length=250, blank=True, null=True)
    advance_title = models.CharField(max_length=250, blank=True, null=True)
    job_title = models.TextField(db_collation='utf8mb3_general_ci', blank=True, null=True)
    handbook_title = models.TextField(db_collation='utf8mb3_general_ci', blank=True, null=True)
    mvv_title = models.TextField(blank=True, null=True)
    onboarding_title = models.CharField(max_length=250, blank=True, null=True)
    onboarding_description = models.CharField(max_length=250, blank=True, null=True)
    franchise_manuals_title = models.CharField(max_length=255, blank=True, null=True)
    franchise_manuals_description = models.TextField(blank=True, null=True)
    accreditation_title = models.TextField(blank=True, null=True)
    accreditation_description = models.TextField(blank=True, null=True)
    font_color = models.CharField(max_length=250, blank=True, null=True)
    icon_color = models.CharField(max_length=250, blank=True, null=True)
    box_image = models.CharField(max_length=250, blank=True, null=True)
    chat_box_color = models.CharField(max_length=250, blank=True, null=True)
    chat_image = models.CharField(max_length=250, blank=True, null=True)
    image_mask = models.CharField(max_length=250, blank=True, null=True)
    rating = models.CharField(max_length=250, blank=True, null=True)
    image_type = models.CharField(max_length=250)
    email_image = models.CharField(max_length=250, blank=True, null=True)
    email_image_check = models.CharField(max_length=250, blank=True, null=True)
    font_familiy = models.TextField(blank=True, null=True)
    is_master = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'template_settings'


class Testnewtbl(models.Model):
    dep_id = models.IntegerField()
    program_name = models.CharField(max_length=64)
    description = models.TextField(blank=True, null=True)
    management = models.IntegerField(blank=True, null=True)
    creator_id = models.IntegerField()
    bootcamp_id = models.IntegerField(blank=True, null=True)
    active = models.IntegerField()
    experience = models.IntegerField()
    deleted = models.IntegerField()
    msg_title = models.TextField()
    msg_desc = models.TextField()
    user_id = models.IntegerField()
    evaluation_id = models.IntegerField(blank=True, null=True)
    exam1 = models.CharField(max_length=1)

    class Meta:
        managed = False
        db_table = 'testnewtbl'


class TodoSahed(models.Model):
    todoid = models.IntegerField()
    user_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'todo_sahed'


class TodoSandbox(models.Model):
    todoid = models.IntegerField()
    sandbox = models.TextField()

    class Meta:
        managed = False
        db_table = 'todo_sandbox'


class Todos(models.Model):
    user_id = models.IntegerField()
    title = models.TextField()
    mywhy = models.TextField()
    resources = models.TextField()
    helper = models.TextField()
    happydancing = models.TextField()
    totw = models.IntegerField()
    totpd = models.IntegerField()
    reminder = models.CharField(max_length=255)
    aemial = models.CharField(max_length=255)
    status = models.IntegerField(blank=True, null=True)
    create = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'todos'


class TraceContentHistory(models.Model):
    user_id = models.IntegerField()
    content_id = models.IntegerField()
    type = models.CharField(max_length=29, db_comment='table name')
    action = models.CharField(max_length=6, db_comment='create/update')
    video = models.TextField(blank=True, null=True)
    attachment = models.TextField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'trace_content_history'


class TrainingContact(models.Model):
    name = models.CharField(max_length=255)
    email = models.CharField(max_length=255)
    step = models.IntegerField()
    createdon = models.DateTimeField()
    lastime = models.BigIntegerField()
    byuesr = models.IntegerField(blank=True, null=True)
    company = models.CharField(max_length=255)
    lname = models.CharField(max_length=255)
    unsub = models.IntegerField()
    position = models.CharField(max_length=255, blank=True, null=True)
    another_list = models.IntegerField(blank=True, null=True)
    sob = models.CharField(db_column='SOB', max_length=255)  # Field name made lowercase.
    phone = models.CharField(max_length=255)
    brandtarget = models.CharField(max_length=255)
    clientvalue = models.CharField(max_length=255)
    dam = models.CharField(max_length=255)
    country = models.CharField(max_length=50)

    class Meta:
        managed = False
        db_table = 'training_contact'


class TrainingDeliveredMail(models.Model):
    contact_id = models.IntegerField()
    training_prog = models.CharField(max_length=255)
    dates = models.DateField()
    amount = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = 'training_delivered_mail'


class TranslatedContent(models.Model):
    user_id = models.IntegerField()
    name = models.TextField()
    chinese = models.TextField(blank=True, null=True)
    japanese = models.TextField(blank=True, null=True)
    arabic = models.TextField(blank=True, null=True)
    german = models.TextField(blank=True, null=True)
    french = models.TextField(blank=True, null=True)
    hindi = models.TextField(blank=True, null=True)
    turkish = models.TextField(blank=True, null=True)
    created_on = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'translated_content'


class Units(models.Model):
    name = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = 'units'


class UserAiCredits(models.Model):
    user_id = models.IntegerField()
    total_credits = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    used_credits = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    remaining_credits = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'user_ai_credits'


class UserCookbooks(models.Model):
    title = models.CharField(max_length=255, blank=True, null=True)
    menu_print = models.CharField(max_length=250, blank=True, null=True)
    section = models.CharField(max_length=10, blank=True, null=True)
    logo = models.CharField(max_length=10, blank=True, null=True)
    idate = models.CharField(max_length=10, blank=True, null=True)
    userfile = models.CharField(max_length=255, blank=True, null=True)
    cheader = models.CharField(max_length=255, blank=True, null=True)
    cfooter = models.CharField(max_length=255, blank=True, null=True)
    auth = models.TextField(blank=True, null=True)
    picauth = models.CharField(max_length=255, blank=True, null=True)
    aphead = models.CharField(max_length=255, blank=True, null=True)
    apfooter = models.CharField(max_length=255, blank=True, null=True)
    inc_sechead = models.CharField(max_length=10, blank=True, null=True)
    fitto1 = models.CharField(max_length=10, blank=True, null=True)
    inccost = models.CharField(max_length=10, blank=True, null=True)
    inccal = models.CharField(max_length=10, blank=True, null=True)
    paginghead = models.CharField(max_length=255, blank=True, null=True)
    pagingfoot = models.CharField(max_length=255, blank=True, null=True)
    ccc = models.TextField(blank=True, null=True)
    thxmsg = models.TextField(blank=True, null=True)
    tpheader = models.CharField(max_length=255, blank=True, null=True)
    tpfooter = models.CharField(max_length=255, blank=True, null=True)
    user_id = models.IntegerField()
    created = models.DateTimeField()
    modified = models.DateTimeField()
    step = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'user_cookbooks'


class UserData(models.Model):
    username = models.CharField(max_length=20)
    password = models.TextField()
    name = models.TextField()
    address = models.TextField(blank=True, null=True)
    address2 = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    state = models.TextField(blank=True, null=True)
    zip = models.TextField(blank=True, null=True)
    cellphone = models.TextField(blank=True, null=True)
    telephone = models.TextField(blank=True, null=True)
    email = models.TextField(blank=True, null=True)
    aim = models.TextField(blank=True, null=True)
    yahoo = models.TextField(blank=True, null=True)
    icq = models.TextField(blank=True, null=True)
    other = models.TextField(blank=True, null=True)
    dateadded = models.DateTimeField(db_column='dateAdded')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'user_data'


class UserEvaluation(models.Model):
    user_id = models.IntegerField()
    program_id = models.IntegerField()
    date = models.IntegerField()
    knowledge = models.IntegerField()
    ability = models.IntegerField()
    doability = models.IntegerField()
    trust = models.IntegerField()
    speciality = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    love = models.IntegerField()
    fun = models.IntegerField()
    to_buy = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    great_idea = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    ambition = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    working = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    evalid = models.IntegerField(blank=True, null=True)
    mcomment = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    mknowledge = models.IntegerField()
    mability = models.IntegerField()
    mdoability = models.IntegerField()
    mtrust = models.IntegerField()
    mlove = models.IntegerField()
    mfun = models.IntegerField()
    mspeciality = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    mto_buy = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    mgreatidea = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    evakley = models.CharField(max_length=255)
    evaldatem = models.IntegerField()
    certdate = models.IntegerField()
    custom_answes = models.TextField(db_collation='utf8mb4_unicode_ci', blank=True, null=True)
    stage = models.IntegerField()
    print_by = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'user_evaluation'


class UserEvaluationOnDemand(models.Model):
    user_id = models.IntegerField()
    evaluation_id = models.IntegerField()
    date = models.IntegerField()
    knowledge = models.IntegerField()
    ability = models.IntegerField()
    doability = models.IntegerField()
    trust = models.IntegerField()
    speciality = models.TextField(blank=True, null=True)
    love = models.IntegerField()
    fun = models.IntegerField()
    to_buy = models.TextField(blank=True, null=True)
    great_idea = models.TextField(blank=True, null=True)
    ambition = models.TextField(blank=True, null=True)
    working = models.TextField(blank=True, null=True)
    mcomment = models.TextField(blank=True, null=True)
    mknowledge = models.IntegerField(blank=True, null=True)
    mability = models.IntegerField(blank=True, null=True)
    mdoability = models.IntegerField(blank=True, null=True)
    mtrust = models.IntegerField(blank=True, null=True)
    mspeciality = models.TextField(blank=True, null=True)
    mto_buy = models.TextField(blank=True, null=True)
    mgreatidea = models.TextField(blank=True, null=True)
    manager_status = models.IntegerField()
    manager_eval_date = models.DateTimeField(blank=True, null=True)
    evalid = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'user_evaluation_on_demand'


class UserFcmToken(models.Model):
    user_id = models.IntegerField()
    token = models.TextField(blank=True, null=True)
    onesignal_player_id = models.TextField(blank=True, null=True, db_comment='onesignal player id for notification')
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'user_fcm_token'


class UserFiles(models.Model):
    user_id = models.IntegerField()
    pdf_link = models.CharField(max_length=250)
    type = models.CharField(max_length=250, blank=True, null=True)
    name = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'user_files'


class UserFranchiseFileStatus(models.Model):
    file_id = models.IntegerField()
    user_id = models.IntegerField()
    status = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'user_franchise_file_status'


class UserLocations(models.Model):
    user_id = models.IntegerField()
    location_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'user_locations'


class UserLoginDuration(models.Model):
    user_id = models.IntegerField()
    createdon = models.DateTimeField()
    logoutdate = models.DateTimeField(blank=True, null=True)
    ip_address = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'user_login_duration'


class UserPerms(models.Model):
    id = models.BigAutoField(primary_key=True)
    userid = models.BigIntegerField(db_column='userID')  # Field name made lowercase.
    permid = models.BigIntegerField(db_column='permID')  # Field name made lowercase.
    value = models.IntegerField()
    adddate = models.DateTimeField(db_column='addDate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'user_perms'
        unique_together = (('userid', 'permid'),)


class UserProductDetail(models.Model):
    user_id = models.IntegerField()
    product_id = models.IntegerField()
    status = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'user_product_detail'


class UserRoles(models.Model):
    userid = models.BigIntegerField(db_column='userID')  # Field name made lowercase.
    roleid = models.BigIntegerField(db_column='roleID')  # Field name made lowercase.
    adddate = models.DateTimeField(db_column='addDate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'user_roles'


class UserSeenUnseenIndicator(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    last_model_id = models.IntegerField(blank=True, null=True, db_comment='type=1 - users_query(id)')
    type = models.IntegerField(blank=True, null=True, db_comment='1-users_query')
    status = models.IntegerField(blank=True, null=True, db_comment='0-Inactive 1-Active 2-Delete')
    created_at = models.IntegerField(blank=True, null=True)
    updated_at = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'user_seen_unseen_indicator'


class UserVideoSubtitleSetting(models.Model):
    session_id = models.IntegerField()
    type = models.CharField(max_length=11)
    user_id = models.IntegerField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'user_video_subtitle_setting'


class Users(models.Model):
    ip_address = models.CharField(max_length=15)
    timezone = models.CharField(max_length=250, blank=True, null=True)
    username = models.CharField(unique=True, max_length=100, blank=True, null=True)
    password = models.CharField(max_length=255, blank=True, null=True)
    salt = models.CharField(max_length=255, blank=True, null=True)
    email = models.CharField(unique=True, max_length=100, blank=True, null=True)
    activation_code = models.CharField(max_length=40, blank=True, null=True)
    forgotten_password_code = models.CharField(max_length=40, blank=True, null=True)
    forgotten_password_time = models.PositiveIntegerField(blank=True, null=True)
    remember_code = models.CharField(max_length=40, blank=True, null=True)
    last_login = models.PositiveIntegerField(blank=True, null=True)
    active = models.PositiveIntegerField(blank=True, null=True)
    deactive_on = models.DateTimeField(blank=True, null=True)
    first_name = models.CharField(max_length=500, blank=True, null=True)
    last_name = models.CharField(max_length=50, blank=True, null=True)
    phone = models.CharField(max_length=250, blank=True, null=True)
    user_img = models.CharField(max_length=100, blank=True, null=True)
    user_status = models.CharField(max_length=64, blank=True, null=True)
    user_type = models.IntegerField()
    account_id = models.IntegerField(blank=True, null=True)
    dep_id = models.IntegerField(blank=True, null=True)
    ckey = models.CharField(max_length=255)
    user_cv = models.CharField(max_length=500)
    rdone = models.IntegerField()
    mdone = models.IntegerField()
    resettoken = models.CharField(max_length=255)
    mypdf = models.TextField()
    start_date = models.DateTimeField(blank=True, null=True)
    lastquiz = models.IntegerField()
    rdoned = models.CharField(max_length=25)
    mdoned = models.DateTimeField(blank=True, null=True)
    pass_date = models.IntegerField()
    pass_update = models.IntegerField()
    isupport = models.IntegerField()
    dob = models.DateField(blank=True, null=True)
    profloc = models.IntegerField(blank=True, null=True)
    permission = models.TextField()
    trial_expire = models.DateField(blank=True, null=True)
    is_trial = models.IntegerField()
    trial_extended = models.DateField(blank=True, null=True)
    adv_lastquiz = models.IntegerField()
    ethnicity = models.IntegerField(blank=True, null=True)
    nationality = models.CharField(max_length=250, blank=True, null=True)
    gender = models.CharField(max_length=250, blank=True, null=True)
    employee_id = models.CharField(max_length=250, blank=True, null=True)
    notify_jd = models.IntegerField(blank=True, null=True)
    last_activity_timestamp = models.DateTimeField(blank=True, null=True)
    both_access = models.CharField(max_length=50, blank=True, null=True)
    mail_check = models.IntegerField()
    notification = models.IntegerField()
    stripe_customer_id = models.TextField(blank=True, null=True)
    payment_method_id = models.TextField(blank=True, null=True)
    stripe_subscription_id = models.TextField(blank=True, null=True)
    plantype = models.TextField(db_column='planType', blank=True, null=True)  # Field name made lowercase.
    subscription_start = models.TextField(blank=True, null=True)
    subscription_end = models.TextField(blank=True, null=True)
    secondpayout = models.TextField(db_column='secondPayout', blank=True, null=True)  # Field name made lowercase.
    renewamount = models.TextField(db_column='renewAmount', blank=True, null=True)  # Field name made lowercase.
    renewdate = models.IntegerField(db_column='renewDate', blank=True, null=True)  # Field name made lowercase.
    dev_password = models.CharField(max_length=250)
    ori_prog_session = models.IntegerField(db_comment='0-No | 1-Yes (session show setting only for online users )')
    created_on = models.PositiveIntegerField()
    created_by = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users'


class UsersAccreditationSessionsState(models.Model):
    user_id = models.IntegerField()
    accreditation_id = models.IntegerField()
    success = models.IntegerField()
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)
    attempts = models.IntegerField()
    session_id = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField()
    flagit = models.IntegerField(blank=True, null=True)
    retake = models.IntegerField(blank=True, null=True)
    userstamp = models.CharField(max_length=255, blank=True, null=True)
    userstampr = models.CharField(max_length=255, blank=True, null=True)
    flagtime = models.IntegerField(blank=True, null=True)
    verify_by = models.IntegerField(blank=True, null=True)
    verification_date = models.IntegerField(blank=True, null=True)
    by_app = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_accreditation_sessions_state'


class UsersBootcamps(models.Model):
    bootcamp_id = models.IntegerField()
    user_id = models.IntegerField()
    success = models.IntegerField()
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_bootcamps'


class UsersBootcampsEx1(models.Model):
    bootcamp_id = models.IntegerField()
    success = models.IntegerField()
    date = models.IntegerField(blank=True, null=True)
    user_id = models.IntegerField()
    attempts = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_bootcamps_ex1'


class UsersBootcampsEx2(models.Model):
    bootcamp_id = models.IntegerField()
    success = models.IntegerField()
    date = models.IntegerField(blank=True, null=True)
    user_id = models.IntegerField()
    attempts = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_bootcamps_ex2'


class UsersBootcampsSessionsState(models.Model):
    user_id = models.IntegerField()
    bootcamp_id = models.IntegerField()
    success = models.IntegerField()
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)
    attempts = models.IntegerField()
    session_id = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField()
    flagit = models.IntegerField(blank=True, null=True)
    retake = models.IntegerField(blank=True, null=True)
    userstamp = models.CharField(max_length=255)
    userstampr = models.CharField(max_length=255)
    flagtime = models.IntegerField()
    verify_by = models.IntegerField(blank=True, null=True)
    verification_date = models.IntegerField(blank=True, null=True)
    by_app = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_bootcamps_sessions_state'


class UsersBrands(models.Model):
    user_id = models.IntegerField()
    brand_id = models.IntegerField()
    add_date = models.IntegerField()
    active = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_brands'


class UsersDisclaimerStatus(models.Model):
    user_id = models.IntegerField()
    status = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_disclaimer_status'


class UsersEventQuestionAnswers(models.Model):
    event_quiz_history_id = models.IntegerField(blank=True, null=True, db_comment='event_quiz_history')
    question_id = models.IntegerField(blank=True, null=True)
    answer_id = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_event_question_answers'


class UsersEventQuizState(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    event_id = models.IntegerField(blank=True, null=True, db_comment='shedule tale')
    success = models.IntegerField()
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)
    attempts = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField(blank=True, null=True)
    flagit = models.IntegerField(blank=True, null=True)
    retake = models.IntegerField(blank=True, null=True)
    userstamp = models.CharField(max_length=255, blank=True, null=True)
    userstampr = models.CharField(max_length=255, blank=True, null=True)
    flagtime = models.IntegerField(blank=True, null=True)
    verify_by = models.IntegerField(blank=True, null=True)
    verification_date = models.IntegerField(blank=True, null=True)
    is_guest = models.IntegerField(db_comment='0-No 1-Yes (is_guest = 1 user_id = event_attendance_non_user->id | is_guest = 0 user_id = users->id)\t')
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'users_event_quiz_state'


class UsersGroups(models.Model):
    user = models.ForeignKey(Users, models.DB_CASCADE)
    group = models.ForeignKey(Groups, models.DB_CASCADE)

    class Meta:
        managed = False
        db_table = 'users_groups'
        unique_together = (('user', 'group'),)


class UsersHandbookStatus(models.Model):
    user_id = models.IntegerField()
    handbook_file_id = models.IntegerField()
    status = models.IntegerField()
    accepted_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_handbook_status'


class UsersLog(models.Model):
    user_id = models.IntegerField()
    data = models.TextField()
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'users_log'


class UsersLogs(models.Model):
    user_id = models.IntegerField()
    createdon = models.DateTimeField()
    logoutdate = models.DateTimeField(blank=True, null=True)
    ip_address = models.CharField(max_length=250, blank=True, null=True)
    last_activity_timestamp = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_logs'


class UsersMenuSectionDetailState(models.Model):
    user_id = models.IntegerField()
    menu_id = models.IntegerField()
    success = models.IntegerField()
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)
    attempts = models.IntegerField()
    section_id = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField()
    flagit = models.IntegerField(blank=True, null=True)
    retake = models.IntegerField(blank=True, null=True)
    userstamp = models.CharField(max_length=255, blank=True, null=True)
    userstampr = models.CharField(max_length=255, blank=True, null=True)
    flagtime = models.IntegerField(blank=True, null=True)
    by_app = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_menu_section_detail_state'


class UsersMenuSectionState(models.Model):
    user_id = models.IntegerField()
    menu_id = models.IntegerField()
    success = models.IntegerField()
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)
    attempts = models.IntegerField()
    section_id = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField()
    flagit = models.IntegerField(blank=True, null=True)
    retake = models.IntegerField(blank=True, null=True)
    userstamp = models.CharField(max_length=255, blank=True, null=True)
    userstampr = models.CharField(max_length=255, blank=True, null=True)
    flagtime = models.IntegerField(blank=True, null=True)
    by_app = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_menu_section_state'


class UsersMessageMapped(models.Model):
    message_id = models.IntegerField(blank=True, null=True)
    user_id = models.IntegerField(blank=True, null=True)
    is_read = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_message_mapped'


class UsersMissionAcceptHisotry(models.Model):
    mission_vision_id = models.IntegerField(blank=True, null=True, db_comment='table :- visions')
    user_id = models.IntegerField(blank=True, null=True, db_comment='table :- users')
    location_id = models.IntegerField(blank=True, null=True, db_comment='table :- locations')
    createddate = models.IntegerField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'users_mission_accept_hisotry'


class UsersMissionQuestionAnswers(models.Model):
    mission_quiz_history_id = models.IntegerField(blank=True, null=True, db_comment='mission_quiz_history')
    question_id = models.IntegerField(blank=True, null=True)
    answer_id = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_mission_question_answers'


class UsersMissionQuizState(models.Model):
    user_id = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    success = models.IntegerField()
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)
    attempts = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField(blank=True, null=True)
    flagit = models.IntegerField(blank=True, null=True)
    retake = models.IntegerField(blank=True, null=True)
    userstamp = models.CharField(max_length=255, blank=True, null=True)
    userstampr = models.CharField(max_length=255, blank=True, null=True)
    flagtime = models.IntegerField(blank=True, null=True)
    verify_by = models.IntegerField(blank=True, null=True)
    verification_date = models.IntegerField(blank=True, null=True)
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'users_mission_quiz_state'


class UsersOnboardingSessionsState(models.Model):
    user_id = models.IntegerField()
    program_id = models.IntegerField(blank=True, null=True)
    success = models.IntegerField()
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)
    attempts = models.IntegerField()
    session_id = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField()
    flagit = models.IntegerField(blank=True, null=True)
    retake = models.IntegerField(blank=True, null=True)
    userstamp = models.CharField(max_length=255, blank=True, null=True)
    userstampr = models.CharField(max_length=255, blank=True, null=True)
    flagtime = models.IntegerField(blank=True, null=True)
    review_note = models.TextField(blank=True, null=True)
    verify_by = models.IntegerField(blank=True, null=True)
    verification_date = models.IntegerField(blank=True, null=True)
    by_app = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_onboarding_sessions_state'


class UsersProgramHistory(models.Model):
    user_id = models.IntegerField()
    program_id = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'users_program_history'


class UsersProgramsEx1(models.Model):
    program_id = models.IntegerField()
    success = models.IntegerField()
    date = models.IntegerField(blank=True, null=True)
    user_id = models.IntegerField()
    attempts = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_programs_ex1'


class UsersProgramsEx2(models.Model):
    program_id = models.IntegerField()
    success = models.IntegerField()
    date = models.IntegerField(blank=True, null=True)
    user_id = models.IntegerField()
    attempts = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_programs_ex2'




class UsersProgramsSessionsState(models.Model):
    user_id = models.IntegerField()
    program_id = models.IntegerField()
    success = models.IntegerField()
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)
    attempts = models.IntegerField()
    session_id = models.IntegerField()
    score = models.IntegerField()
    pending = models.IntegerField()
    reviewd = models.IntegerField(blank=True, null=True)
    flagit = models.IntegerField(blank=True, null=True)
    retake = models.IntegerField(blank=True, null=True)
    userstamp = models.CharField(max_length=255, blank=True, null=True)
    userstampr = models.CharField(max_length=255, blank=True, null=True)
    flagtime = models.IntegerField(blank=True, null=True)
    trainer_id = models.IntegerField(blank=True, null=True)
    verify_by = models.IntegerField(blank=True, null=True)
    verification_date = models.IntegerField(blank=True, null=True)
    by_app = models.IntegerField()
    is_from_post = models.IntegerField(default=0, db_comment='0- Normal | 1- From Post')

    class Meta:
        managed = False
        db_table = 'users_programs_sessions_state'




class UsersProgramsState(models.Model):
    program_id = models.IntegerField()
    success = models.IntegerField()
    user_id = models.IntegerField()
    status = models.IntegerField(db_comment='1 - required | 0 - not required')
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_programs_state'


class UsersProgramsStateLogs(models.Model):
    id = models.IntegerField(primary_key=True)
    program_id = models.IntegerField()
    success = models.IntegerField()
    status = models.IntegerField()
    user_id = models.IntegerField()
    by_user = models.IntegerField(blank=True, null=True)
    start_date = models.IntegerField(blank=True, null=True)
    end_date = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_programs_state_logs'


class UsersProgress(models.Model):
    user_id = models.IntegerField()
    progress_detail = models.TextField(blank=True, null=True)
    program_id = models.IntegerField(blank=True, null=True)
    bootcamp_id = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_progress'


class UsersProgressCron(models.Model):
    user_id = models.IntegerField()
    program_id = models.IntegerField(blank=True, null=True)
    bootcamp_id = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField()
    accreditation_id = models.IntegerField(blank=True, null=True)
    status = models.IntegerField()
    type = models.CharField(max_length=13)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'users_progress_cron'


class UsersQuery(models.Model):
    name = models.CharField(max_length=250)
    email = models.CharField(max_length=250)
    subject = models.CharField(max_length=250)
    message = models.TextField()
    reply = models.TextField(blank=True, null=True)
    reply_by = models.IntegerField(blank=True, null=True, db_comment='users')
    reply_date = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=7, blank=True, null=True)
    deleted = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'users_query'


class UsersQuestionAnswers(models.Model):
    session_quiz_id = models.IntegerField()
    question_id = models.IntegerField()
    answer_id = models.CharField(max_length=250, blank=True, null=True)
    answer_video = models.TextField(blank=True, null=True, db_comment='when qtype-5')

    class Meta:
        managed = False
        db_table = 'users_question_answers'


class UsersTypes(models.Model):
    type_name = models.CharField(max_length=32)
    is_admin = models.IntegerField()
    is_god = models.IntegerField()
    ord = models.IntegerField()
    mail_check = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'users_types'


class UsersTypesRoles(models.Model):
    type_id = models.IntegerField()
    role_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'users_types_roles'


class Uunit(models.Model):
    puid = models.IntegerField()
    conversions = models.IntegerField()
    name = models.CharField(max_length=225)
    account_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'uunit'


class VideoCallHistory(models.Model):
    channel_link = models.CharField(max_length=250)
    app_id = models.CharField(max_length=250, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'video_call_history'


class VideoCallMapUsers(models.Model):
    call_id = models.IntegerField()
    type = models.IntegerField()
    sender_user_id = models.IntegerField()
    receiver_user_id = models.IntegerField()
    status = models.IntegerField()
    created_at = models.DateTimeField()
    update_at = models.DateTimeField(blank=True, null=True)
    call_duration = models.CharField(max_length=50, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'video_call_map_users'


class VideoChat(models.Model):
    msg = models.TextField()
    sender = models.IntegerField()
    reciver = models.IntegerField()
    datetime = models.DateTimeField()
    videoid = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'video_chat'


class VideoCronJob(models.Model):
    session_id = models.IntegerField()
    video_link = models.TextField()
    type = models.CharField(max_length=250)
    created = models.DateTimeField()
    status = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'video_cron_job'


class VideoGallery(models.Model):
    title = models.TextField()
    video_link = models.CharField(max_length=250, blank=True, null=True)
    type = models.CharField(max_length=250)
    session_id = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    brand_id = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'video_gallery'


class VideoPackage(models.Model):
    accountid = models.IntegerField()
    srno = models.CharField(max_length=255)
    type = models.IntegerField()
    status = models.IntegerField()
    txnid = models.CharField(max_length=50)

    class Meta:
        managed = False
        db_table = 'video_package'


class VideoSubtitlesFiles(models.Model):
    model_id = models.IntegerField(blank=True, null=True, db_comment='id as per model field')
    video_subtitle_id = models.TextField(blank=True, null=True, db_comment='get from third party\r\n')
    video_name = models.TextField(blank=True, null=True)
    subtitle_file_name = models.TextField(blank=True, null=True)
    subtitle_file_url = models.TextField(blank=True, null=True)
    translated_video_name = models.TextField(blank=True, null=True, db_comment='name of added video in system')
    translated_video_url = models.TextField(blank=True, null=True)
    language = models.CharField(max_length=20, blank=True, null=True)
    model = models.IntegerField(db_comment='1-bootcamp session | 2 - Program session')
    location_id = models.IntegerField(blank=True, null=True)
    is_default = models.IntegerField(db_comment='0-No | 1-Yes')
    status = models.IntegerField(db_comment='0-video post pending 1- file downloaded 2-Delete 3- video sent but file not downloaded ')
    subtitle_create_time = models.IntegerField()
    createddate = models.IntegerField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.IntegerField(db_column='updatedDate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'video_subtitles_files'


class VisionContent(models.Model):
    vision_id = models.IntegerField()
    title = models.CharField(max_length=250)
    description = models.TextField()

    class Meta:
        managed = False
        db_table = 'vision_content'


class Visions(models.Model):
    brand_id = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    image = models.CharField(max_length=250, blank=True, null=True)
    font_color = models.CharField(max_length=250, blank=True, null=True)
    background_color = models.CharField(max_length=250, blank=True, null=True)
    heading = models.TextField()
    show_answers_on_fail = models.IntegerField(db_comment='0-No 1-Yes')

    class Meta:
        managed = False
        db_table = 'visions'


class Warnings(models.Model):
    user_id = models.IntegerField()
    jobtitle = models.CharField(max_length=500)
    department = models.CharField(max_length=500)
    infence = models.TextField()
    path = models.TextField()
    status = models.IntegerField()
    archived = models.IntegerField()
    idate = models.DateField()
    createdon = models.DateTimeField()
    sender = models.IntegerField()
    otypes = models.TextField()
    tdate = models.DateField()
    rescind = models.IntegerField()
    rescind_desc = models.TextField()
    rsender = models.IntegerField()
    rdone = models.IntegerField()
    image = models.CharField(max_length=255)
    trash = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'warnings'


class WeeklyMeeting(models.Model):
    id = models.AutoField(primary_key=True)
    user_id = models.IntegerField()
    title = models.CharField(max_length=255, null=True, blank=True)
    invited_users = models.CharField(max_length=250, null=True, blank=True)
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    duration = models.BigIntegerField(null=True, blank=True)
    is_completed = models.IntegerField(default=0)
    start_time = models.DateTimeField(null=True, blank=True)
    created = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'weekly_meeting'


class Wiki(models.Model):
    user_id = models.IntegerField()
    title = models.CharField(max_length=250)
    description = models.TextField()
    pdf_file = models.CharField(max_length=250, blank=True, null=True)
    video = models.CharField(max_length=250, blank=True, null=True)
    type = models.IntegerField()
    status = models.IntegerField()
    approval = models.CharField(max_length=8)
    created_by = models.CharField(max_length=250, blank=True, null=True)
    is_logo = models.IntegerField(blank=True, null=True)
    logo = models.TextField(blank=True, null=True)
    rank = models.IntegerField(blank=True, null=True)
    active = models.IntegerField(blank=True, null=True)
    image = models.TextField(blank=True, null=True)
    brand_id = models.IntegerField(blank=True, null=True)
    location_id = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wiki'


class WikiComment(models.Model):
    user_id = models.IntegerField()
    location_id = models.IntegerField(blank=True, null=True)
    wiki_id = models.IntegerField(blank=True, null=True)
    parent_id = models.IntegerField(blank=True, null=True)
    message = models.TextField()
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wiki_comment'


class WikiDescription(models.Model):
    wiki_id = models.IntegerField()
    description = models.TextField()
    audio = models.CharField(max_length=250, blank=True, null=True)
    video = models.CharField(max_length=250, blank=True, null=True)
    rank = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wiki_description'


class WikiLikesdislikes(models.Model):
    user_id = models.IntegerField()
    wiki_id = models.IntegerField()
    is_like = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wiki_likesdislikes'


class WikiRejectHistory(models.Model):
    wiki_id = models.IntegerField()
    reason = models.TextField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wiki_reject_history'


class WikiType(models.Model):
    title = models.CharField(max_length=250)
    rank = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wiki_type'

# The operational checklist runner in CI uses ck_* tables.
class CkTemplate(models.Model):
    name = models.CharField(max_length=255)
    department = models.CharField(max_length=255)
    type = models.CharField(max_length=20)
    program_id = models.IntegerField()
    role_name = models.CharField(max_length=255)
    location_id = models.IntegerField()
    due_time = models.TimeField()
    days_json = models.TextField()
    remind_mins = models.IntegerField()
    active = models.BooleanField()
    created_by = models.IntegerField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "ck_templates"


class CkItem(models.Model):
    template = models.ForeignKey(CkTemplate, models.DO_NOTHING)
    position = models.IntegerField()
    label = models.CharField(max_length=500)
    type = models.CharField(max_length=20)
    required = models.BooleanField()
    critical = models.BooleanField()
    helper = models.TextField()
    config_json = models.TextField()
    attachments_json = models.TextField()

    class Meta:
        managed = False
        db_table = "ck_items"


class CkInstance(models.Model):
    template = models.ForeignKey(CkTemplate, models.DO_NOTHING)
    assigned_user_id = models.IntegerField()
    assigned_name = models.CharField(max_length=255)
    business_date = models.DateField()
    status = models.CharField(max_length=20)
    due_at = models.DateTimeField()
    started_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    completed_by = models.IntegerField(null=True)
    completed_by_name = models.CharField(max_length=255, null=True)
    flag_count = models.IntegerField(default=0)
    manager_comment = models.TextField(null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "ck_instances"


class CkResponse(models.Model):
    instance = models.ForeignKey(CkInstance, models.DO_NOTHING)
    item = models.ForeignKey(CkItem, models.DO_NOTHING)
    value_json = models.TextField()
    comment = models.TextField()
    media_json = models.TextField()
    flagged = models.BooleanField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "ck_responses"


class CkAlert(models.Model):
    instance = models.ForeignKey(CkInstance, models.DO_NOTHING)
    item = models.ForeignKey(CkItem, models.DO_NOTHING)
    kind = models.CharField(max_length=20)
    message = models.TextField()
    created_at = models.DateTimeField()
    read_at = models.DateTimeField(null=True)

    class Meta:
        managed = False
        db_table = "ck_alerts"
