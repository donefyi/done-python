from django.db import models


class DevelopmentTaskTracking(models.Model):

    STATUS_CHOICES = [
        ('RUNNING', 'Running'),
        ('PAUSED', 'Paused'),
        ('STOPPED', 'Stopped'),
    ]

    user_id = models.IntegerField()
    dev_id = models.IntegerField()

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='RUNNING'
    )

    accumulated_seconds = models.PositiveIntegerField(default=0)

    current_started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    ended_at = models.DateTimeField(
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
        db_table = 'development_task_tracking'


class DevelopmentComment(models.Model):
    dev_id = models.IntegerField()
    user_id = models.IntegerField()
    comment = models.TextField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'development_comments'
        ordering = ['-created_at']


class DevelopmentActivityLog(models.Model):
    dev_id = models.IntegerField()
    user_id = models.IntegerField()
    action = models.CharField(max_length=50)
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'development_activity_logs'
        ordering = ['-created_at']
