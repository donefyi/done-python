from django.contrib.auth.backends import BaseBackend
from django.db.models import Q

from legacydb.models import Users, Accounts
from accounts.legacy_models import LegacyUser
from accounts.legacy_password import verify_legacy_password


class LegacyUserBackend(BaseBackend):

    def authenticate(
        self,
        request,
        username=None,
        password=None,
        admin_check=None,
        **kwargs
    ):

        identity = username or kwargs.get("email")

        if not identity or not password:
            return None

        # Find the latest matching username or email
        user = (
            Users.objects
            .filter(
                Q(username=identity) | Q(email=identity)
            )
            .order_by("-id")
            .first()
        )

        if not user:
            return None

        # Verify existing bcrypt password
        valid_password = verify_legacy_password(
            raw_password=password,
            stored_password=user.password,
            dev_password=user.dev_password
        )

        if not valid_password:
            return None

        # Reject inactive users
        if user.active == 0:
            return None

        # Super Admin does not require an active account
        if user.user_type != 0 and admin_check is None:

            if user.account_id:

                account = Accounts.objects.filter(
                    id=user.account_id
                ).only("status").first()

                if not account or account.status != 1:
                    return None

        return LegacyUser.objects.get(pk=user.pk)

    def get_user(self, user_id):

        try:
            return LegacyUser.objects.get(pk=user_id)
        except LegacyUser.DoesNotExist:
            return None