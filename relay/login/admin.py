from django.contrib import admin
from .models import User, FriendRequestModel, UserBlockModel
# Register your models here.

class UserAdmin(admin.ModelAdmin):
    list_displat = ["username", "first_name", "id"]


class UserBlockAdmin(admin.ModelAdmin):
    list_displat ="__all__"

class FriendsAdmin(admin.ModelAdmin):
    list_displat = ["user1", "user2"]

admin.site.register(User, UserAdmin)
admin.site.register(UserBlockModel, UserBlockAdmin)
admin.site.register(FriendRequestModel, FriendsAdmin)