from legacydb.models import Accounts


def check_account_status(account_id):

    if not account_id:
        return False

    account = Accounts.objects.filter(
        id=account_id
    ).only('status').first()

    if not account:
        return False

    return account.status == 1