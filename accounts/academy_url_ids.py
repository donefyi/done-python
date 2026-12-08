from django.core import signing
from django.http import Http404


def encode_id(kind, value, scope="advanced"):
    return signing.Signer(salt=f"academy-{scope}.{kind}").sign_object(int(value))


def decode_id(kind, value, scope="advanced"):
    if value is None or (value.isascii() and value.isdecimal()):
        return value
    try:
        decoded = signing.Signer(salt=f"academy-{scope}.{kind}").unsign_object(value)
    except signing.BadSignature as error:
        raise Http404 from error
    if type(decoded) is not int or decoded < 1:
        raise Http404
    return str(decoded)
