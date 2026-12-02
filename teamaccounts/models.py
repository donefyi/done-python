from django.db import models


class MasterAdminTeamRole(models.Model):

    ROLE_CHOICES = [
        ('SUPER_ADMIN', 'Super Admin'),
        ('ADMIN', 'Admin'),
        ('DEVELOPER', 'Developer'),
    ]

    user_id = models.IntegerField(unique=True)

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES
    )

    reports_to = models.IntegerField(
        null=True,
        blank=True
    )

    display_name = models.CharField(
        max_length=150,
        null=True,
        blank=True
    )

    is_active = models.BooleanField(default=True)

    created_by = models.IntegerField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField()
    updated_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        managed = False
        db_table = 'master_admin_team_roles'

    def __str__(self):
        return f'{self.user_id} - {self.role}'

    

class MasterAdminPermission(models.Model):
    permission_key = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=100)
    label = models.CharField(max_length=200)

    super_admin = models.BooleanField(default=True)
    admin = models.BooleanField(default=False)
    developer = models.BooleanField(default=False)

    sort_order = models.IntegerField(default=0)

    updated_by = models.IntegerField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'master_admin_permissions'
        ordering = ['sort_order']

    def __str__(self):
        return self.label       
