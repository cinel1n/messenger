from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.contrib.auth.base_user import BaseUserManager, AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.contrib.auth.models import User
import uuid
from django_ratelimit.decorators import ratelimit
from .validators import validate_avatar_size
from relay.settings import DEFAULT_AVATAR
from django.templatetags.static import static


class UserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra_fields):
        # для сохранения записей через rest API. ModelSerializer не шифровал пароль
        if not username:
            raise ValueError("Username is required")
        
        user = self.model(username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self.db)

        return user

    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        return self.create_user(
            username=username, 
            password=password, 
            **extra_fields, 
        )


class FriendRequestModel(models.Model):
    from_user = models.ForeignKey("User", blank=True, null=True, 
                              on_delete=models.CASCADE, related_name="user_from")
    to_user = models.ForeignKey("User", blank=True, null=True, 
                              on_delete=models.CASCADE, related_name="user_to")
    data = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["from_user", "to_user"], 
                name="unique_request_friend"
            )
        ]


class UserBlockModel(models.Model):
    block_creater = models.ForeignKey("User", blank=True, null=True, 
                              on_delete=models.CASCADE, related_name="block_creater")
    block_receiver = models.ForeignKey("User", blank=True, null=True, 
                              on_delete=models.CASCADE, related_name="block_receiver")
    data = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["block_creater", "block_receiver"], 
                name="unique_block"
            )
        ]


class User(AbstractBaseUser, PermissionsMixin):
    username = models.CharField(max_length=30, unique=True)
    email = models.EmailField(blank=True, default="")
    first_name = models.CharField(max_length=30)
    last_name = models.CharField(max_length=30, blank=True, default="")
    avatar = models.ImageField(upload_to="avatars/",
        blank=True,
        null=True, 
        validators=[validate_avatar_size]
        )

    friends = models.ManyToManyField("self", blank=True)
    is_email = models.BooleanField(default=False)
    verification_uuid = models.UUIDField(default=uuid.uuid4)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    def __str__(self):
        return f"{self.first_name}"

    def get_avatar_url(self):
        if self.avatar:
            return self.avatar.url
        return static(DEFAULT_AVATAR)

    class Meta:
        constraints = [  #list of database constraint objects
            models.UniqueConstraint(
                fields=['email',],
                condition=models.Q(is_email=True),
                name="unique_confirmed_email",
            )
        ]