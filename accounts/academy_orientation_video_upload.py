"""Stage orientation video uploads in requests below the proxy body limit."""

from contextlib import contextmanager
from tempfile import TemporaryFile
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError
from django.core import signing
from django.core.files import File
from django.core.files.storage import default_storage


CHUNK_SIZE = 2 * 1024 * 1024
MAX_SIZE = 40 * 1024 * 1024
SALT = "academy-orientation-video-upload"


def start(user_id, selection, value):
    if not value.isascii() or not value.isdecimal() or len(value) > 8 or not 1 <= int(value) <= MAX_SIZE:
        raise ValueError("Choose a video under 40 MB.")
    return signing.dumps([user_id, selection, uuid4().hex, int(value)], salt=SALT)


def details(token, user_id, selection):
    try:
        owner, location, key, size = signing.loads(token, salt=SALT, max_age=1800)
    except (signing.BadSignature, ValueError) as error:
        raise ValueError("This video upload expired. Save again to restart it.") from error
    if (owner, location) != (user_id, selection):
        raise ValueError("This video upload belongs to another session or location.")
    return key, size


def part_key(key, index):
    return f"orientation-staging/{key}/{index}"


def write_part(token, user_id, selection, value, part):
    key, size = details(token, user_id, selection)
    if not value.isascii() or not value.isdecimal() or len(value) > 2:
        raise ValueError("Invalid video upload part.")
    index = int(value)
    expected_size = min(CHUNK_SIZE, size - index * CHUNK_SIZE)
    if expected_size <= 0 or part is None or part.size != expected_size:
        raise ValueError("The video upload part is incomplete. Save again to retry.")
    name = part_key(key, index)
    if default_storage.exists(name):
        return
    saved = default_storage.save(name, part)
    if saved != name:
        default_storage.delete(saved)
        if not default_storage.exists(name):
            raise ValueError("The video upload part could not be stored. Save again to retry.")


def clear(key, size):
    for index in range((size + CHUNK_SIZE - 1) // CHUNK_SIZE):
        try:
            default_storage.delete(part_key(key, index))
        except (BotoCoreError, ClientError, OSError):
            pass


@contextmanager
def assemble(token, user_id, selection):
    key, size = details(token, user_id, selection)
    with TemporaryFile() as target:
        try:
            for index in range((size + CHUNK_SIZE - 1) // CHUNK_SIZE):
                expected_size = min(CHUNK_SIZE, size - index * CHUNK_SIZE)
                try:
                    with default_storage.open(part_key(key, index), "rb") as part:
                        data = part.read(expected_size + 1)
                except FileNotFoundError as error:
                    raise ValueError("The video upload is incomplete. Save again to retry.") from error
                if len(data) != expected_size:
                    raise ValueError("The video upload is incomplete. Save again to retry.")
                target.write(data)
            target.seek(0)
            yield File(target, name="session-video")
        finally:
            clear(key, size)
