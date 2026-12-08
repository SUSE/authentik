"""authentik core tasks"""

from datetime import datetime, timedelta

from django.utils.timezone import now
from django.utils.translation import gettext_lazy as _
from django_channels_postgres.models import GroupChannel, Message
from django_postgres_cache.tasks import clear_expired_cache
from dramatiq.actor import actor
from structlog.stdlib import get_logger

from authentik.core.models import (
    USER_ATTRIBUTE_EXPIRES,
    USER_ATTRIBUTE_GENERATED,
    ExpiringModel,
    User,
)
from authentik.lib.utils.db import chunked_queryset
from authentik.tasks.middleware import CurrentTask

LOGGER = get_logger()


@actor(description=_("Remove expired objects."))
def clean_expired_models():
    self = CurrentTask.get_task()
    for cls in ExpiringModel.__subclasses__():
        cls: ExpiringModel
        objects = (
            cls.objects.all().exclude(expiring=False).exclude(expiring=True, expires__gt=now())
        )

        if not cls.has_expire_action():
            num_deleted, num_deleted_per_model = objects.delete()
            LOGGER.debug("Expired models", model=cls, amount=num_deleted)
            continue

        amount = objects.count()
        LOGGER.debug("About to delete", model=cls, amount=amount)
        for obj in chunked_queryset(objects):
            obj.expire_action()
        LOGGER.debug("Expired models", model=cls, amount=amount)
        self.info(f"Expired {amount} {cls._meta.verbose_name_plural}")


@actor(description=_("Remove expired cache objects."))
def cleanup_expired_cache():
    self = CurrentTask.get_task()
    self.info("Starting to clean expired cache")
    clear_expired_cache()


@actor(description=_("Remove expired channel messages."))
def clean_expired_django_messages():
    self = CurrentTask.get_task()
    for cls in [Message, GroupChannel]:
        objects = cls.objects.all().filter(expires__lt=now())
        amount = objects.count()
        LOGGER.debug("About to delete", model=cls, amount=amount)
        for obj in chunked_queryset(objects):
            obj.delete()
        LOGGER.debug("Expired models", model=cls, amount=amount)
        self.info(f"Expired {amount} {cls._meta.verbose_name_plural}")


@actor(description=_("Remove temporary users created by SAML Sources."))
def clean_temporary_users():
    self = CurrentTask.get_task()
    _now = datetime.now()
    deleted_users = 0
    for user in User.objects.filter(**{f"attributes__{USER_ATTRIBUTE_GENERATED}": True}):
        if not user.attributes.get(USER_ATTRIBUTE_EXPIRES):
            continue
        delta: timedelta = _now - datetime.fromtimestamp(
            user.attributes.get(USER_ATTRIBUTE_EXPIRES)
        )
        if delta.total_seconds() > 0:
            LOGGER.debug("User is expired and will be deleted.", user=user, delta=delta)
            user.delete()
            deleted_users += 1
    self.info(f"Successfully deleted {deleted_users} users.")
