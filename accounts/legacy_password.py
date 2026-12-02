import bcrypt


def verify_legacy_password(raw_password, stored_password, dev_password=None):

    if not raw_password or not stored_password:
        return False

    # Verify the existing CodeIgniter bcrypt password
    try:
        if bcrypt.checkpw(
            raw_password.encode("utf-8"),
            stored_password.encode("utf-8")
        ):
            return True

    except (ValueError, TypeError):
        pass

    # Preserve the existing development-password fallback
    if dev_password and raw_password == dev_password:
        return True

    return False