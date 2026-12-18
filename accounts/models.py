
from django.db import models


class LocationCertificateSettings(models.Model):
    location_id = models.PositiveBigIntegerField()
    brand_id = models.PositiveBigIntegerField()
    show_location = models.BooleanField(default=True)
    show_department = models.BooleanField(default=True)
    show_signatures = models.BooleanField(default=True)
    signatories = models.JSONField(default=list, blank=True)
    auto_learning = models.BooleanField(default=True)
    auto_advanced = models.BooleanField(default=True)
    auto_accreditation = models.BooleanField(default=True)
    auto_live_training = models.BooleanField(default=True)
    expiry_months = models.PositiveSmallIntegerField(default=0)
    renewal_reminder = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("location_id", "brand_id"), name="certificate_location_brand_unique")]


class LocationBirthdayCard(models.Model):
    location_id = models.PositiveBigIntegerField()
    brand_id = models.PositiveBigIntegerField()
    message = models.TextField(default="Happy Birthday, {name}! Thank you for everything you bring to the team.")
    media = models.CharField(max_length=2000, blank=True)
    background = models.CharField(max_length=7, default="#0A1F3A")
    text_color = models.CharField(max_length=7, default="#FFFFFF")
    font = models.CharField(max_length=16, default="fraunces")
    enabled = models.BooleanField(default=False)
    schedule = models.CharField(max_length=12, default="day_0800")
    updated_by = models.PositiveBigIntegerField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("location_id", "brand_id"), name="birthday_card_location_brand")]


class BirthdayCardDelivery(models.Model):
    card = models.ForeignKey(LocationBirthdayCard, on_delete=models.CASCADE)
    user_id = models.PositiveBigIntegerField()
    birthday = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=("card", "user_id", "birthday"), name="birthday_card_delivery_unique")]


class LocationNotificationSetting(models.Model):
    location_id = models.PositiveBigIntegerField()
    event = models.CharField(max_length=48)
    enabled = models.BooleanField(default=True)
    updated_by = models.PositiveBigIntegerField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "location_notification_settings"
        constraints = [
            models.UniqueConstraint(fields=["location_id", "event"], name="location_notification_event_unique"),
        ]


class LocationTemplateSettings(models.Model):
    location_id = models.PositiveBigIntegerField(primary_key=True)
    brand_name = models.CharField(max_length=150, blank=True)
    brand_description = models.TextField(blank=True)
    primary = models.CharField(max_length=7, default="#0A1F3A")
    accent = models.CharField(max_length=7, default="#C6A15B")
    background = models.CharField(max_length=7, default="#FAF7F1")
    font = models.CharField(max_length=10, default="fraunces")
    logo = models.FileField(blank=True, max_length=255)
    updated_by = models.PositiveBigIntegerField(null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "location_template_settings"


class UserLoginLog(models.Model):

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('logged_out', 'Logged Out'),
        ('expired', 'Expired'),
    ]

    user_id = models.IntegerField()
    login_at = models.DateTimeField()
    logout_at = models.DateTimeField(null=True, blank=True)
    last_activity_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.CharField(max_length=45, null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    session_key = models.CharField(max_length=128, null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='active'
    )
    created_at = models.DateTimeField()

    class Meta:
        db_table = 'user_login_logs'
        managed = False
        ordering = ['-login_at']

    def __str__(self):
        return f"User {self.user_id} - {self.login_at}"


class Attendance(models.Model):

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('completed', 'Completed'),
    ]

    user_id = models.IntegerField()
    clock_in = models.DateTimeField()
    clock_out = models.DateTimeField(null=True, blank=True)
    total_seconds = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='active'
    )

    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        db_table = 'user_attendance'
        managed = False
        ordering = ['-clock_in']

    def __str__(self):
        return f"Attendance #{self.id} - User {self.user_id}"


    
class AttendanceBreak(models.Model):

    attendance_id = models.IntegerField()
    user_id = models.IntegerField()

    break_start = models.DateTimeField()
    break_end = models.DateTimeField(null=True, blank=True)

    total_seconds = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=20,
        default='active'
    )

    created_at = models.DateTimeField()
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'user_attendance_breaks'
        ordering = ['break_start']
 


class AccountContact(models.Model):
    account_id = models.PositiveBigIntegerField(primary_key=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    role = models.CharField(max_length=150, blank=True)


class AccountRegionDefaults(models.Model):
    region_id = models.PositiveIntegerField(primary_key=True)
    license_share = models.PositiveSmallIntegerField()


class AccountPartnerTerms(models.Model):
    partner_id = models.PositiveIntegerField(primary_key=True)
    region_id = models.PositiveIntegerField(db_index=True, null=True)
    entity_type = models.CharField(max_length=12, default='individual')
    revenue_path = models.CharField(max_length=12)
    license_year_one = models.PositiveSmallIntegerField(null=True)
    license_year_two = models.PositiveSmallIntegerField(null=True)
    license_year_three = models.PositiveSmallIntegerField(null=True)
    integration_share = models.PositiveSmallIntegerField(null=True)
    training_share = models.PositiveSmallIntegerField(null=True)
    commission_share = models.PositiveSmallIntegerField(null=True)


class AccountPartnerAgreement(models.Model):
    partner_id = models.PositiveIntegerField(primary_key=True)
    filename = models.CharField(max_length=250)
    content = models.BinaryField()
