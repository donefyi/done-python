from django.db import models


class SupportConversation(models.Model):
    requester_id = models.PositiveBigIntegerField(db_index=True)
    subject = models.CharField(max_length=150)
    resolved = models.BooleanField(default=False)
    awaiting_staff = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ['-updated_at', '-pk']


class SupportMessage(models.Model):
    conversation = models.ForeignKey(
        SupportConversation, on_delete=models.CASCADE, related_name='messages'
    )
    from_support = models.BooleanField(default=False)
    from_ai = models.BooleanField(default=False)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['pk']


class SupportImage(models.Model):
    message = models.OneToOneField(
        SupportMessage, on_delete=models.CASCADE, related_name='image'
    )
    content = models.BinaryField()


class AccountPricing(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    primary = models.DecimalField(max_digits=10, decimal_places=2, default=159)
    other = models.DecimalField(max_digits=10, decimal_places=2, default=39)
    custom_app = models.DecimalField(max_digits=10, decimal_places=2, default=59)
    annual_discount = models.DecimalField(max_digits=5, decimal_places=2, default=18)
