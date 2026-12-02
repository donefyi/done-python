from django.utils.crypto import salted_hmac
from legacydb.models import Users


class LegacyUser(Users):

    class Meta:
        proxy = True

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    @property
    def is_active(self):
        return self.active != 0

    @property
    def is_staff(self):
        return self.user_type == 0

    @property
    def is_superuser(self):
        return self.user_type == 0

    def get_username(self):
        return self.username

    def get_session_auth_hash(self):
        return salted_hmac(
            "django.contrib.auth.models.AbstractBaseUser.get_session_auth_hash",
            self.password,
            algorithm="sha256",
        ).hexdigest()