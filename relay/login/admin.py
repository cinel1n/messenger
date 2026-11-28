from django.contrib import admin
from .models import User, FriendRequestModel
# Register your models here.

class UserAdmin(admin.ModelAdmin):
    list_displat = ["username", "first_name", "id"]

class FriendsAdmin(admin.ModelAdmin):
    list_displat = ["user1", "user2"]

admin.site.register(User, UserAdmin)
admin.site.register(FriendRequestModel, FriendsAdmin)