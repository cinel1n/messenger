from django.urls import path
from . import views
from .views import *
from .api import UserAPIView
from django.contrib.auth import views as auth_views


urlpatterns = [
    path('login', LoginUserView.as_view(), name='log'),
    path('register', RegisterUserView.as_view(), name='reg'),
    path('logout', logout_, name='logout'), 
    path('edit', ProfileEditView.as_view(), name="edit"),
    path("verify/<uuid:uuid>", verify, name="verify"),
    path("confirm-email", confirm_email, name="confirm-email"),
    path("profile/<str:username>", ProfileView.as_view(), name="profile"),

    path("block/<int:pk>", block_user, name="block"),
    path("unblock/<int:pk>", unblock_user, name="unblock"),


    path("cancel-friend-request/<int:pk>", cancel_friend_request, name="cancel-friend-request"),
    path("accept-friend-request/<int:pk>", accept_friend_request, name="accept-friend-request"), 
    path("decline-friend-request/<int:pk>", decline_friend_request, name="decline-friend-request"), 
    path("friend-request/<int:pk>", friend_request, name="friend-request"),
    path("delete-friend/<int:pk>", delete_friend, name="delete-friend"),
    path("friends", FriendsView.as_view(), name="my_friends"),
    # API
    path("api/users", UserAPIView.as_view(), name="api_user"), 
    path("api/users/<int:pk>", UserAPIView.as_view(), name="api_user_detail"), 

    path(
        "password-reset/",
        MyPasswordResetView.as_view(
                template_name="password_reset.html",
                email_template_name="password_reset_email.html",
            ),
            name="password_reset",
    ),

    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="password_reset_done.html",
        ),
        name="password_reset_done",
    ),

    path(
        "password-reset-confirm/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="password_reset_confirm.html",
        ),
        name="password_reset_confirm",
    ),

    path(
        "password-reset-complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),

    path(
        "password-change/", auth_views.PasswordChangeView.as_view(
            template_name="password_change.html"
        ), 
        name="password_change"
    ),
    path(
        "password-change/done", 
        auth_views.PasswordChangeDoneView.as_view(
            template_name="password_change_done.html"
        ), 
        name="password_change_done"
    )
    
]
