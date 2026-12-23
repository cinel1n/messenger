from django.contrib.auth.views import LoginView
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404
from django.views.generic import ListView, DetailView, UpdateView
from django.urls import reverse_lazy, reverse
from django.views.generic import FormView
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login, authenticate
from .form import LoginUserForm, CreateUserForm, ProfileForm
from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from .tasks import *
from django.db import models
from django.http import HttpResponse, HttpResponseRedirect
from django.views.decorators.http import require_http_methods
from .validators import compress_image
from django.db import transaction
from django.utils.decorators import method_decorator
from django.contrib.auth.views import PasswordResetView
from .form import RedefinedPasswordResetForm
from .models import *
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models import Q
from django_ratelimit.decorators import ratelimit
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST

User = get_user_model()


@method_decorator(
    ratelimit(
        key="ip", 
        rate="5/h",
        method="POST", 
        block=True
    ), 
    name="post"
)
class MyPasswordResetView(PasswordResetView):
    form_class = RedefinedPasswordResetForm


def verify(request, uuid):
    user = get_object_or_404(User, verification_uuid=uuid)
    user.is_email = True
    user.save()
    return render(request, "activate.html")


@method_decorator(
    ratelimit(key="post:username", rate="5/m",block="POST", ), 
    name="post"
)
@method_decorator(
    ratelimit(key="ip", rate="5/m",block="POST", ), 
    name="post"
)
class LoginUserView(LoginView):
    form_class = LoginUserForm
    template_name = 'login.html'

    def get_success_url(self):
        return reverse_lazy('home')


class RegisterUserView(FormView):
    form_class = CreateUserForm
    template_name = "register.html"
    success_url = reverse_lazy("log")

    def form_valid(self, form):
        avatar = form.cleaned_data["avatar"]
        if avatar:
            image = compress_image(avatar)
            form.instance.avatar = image

        user = form.save()
        login(self.request, user)
        return super().form_valid(form)


def logout_(request):
    logout(request)
    return redirect('log')


class ProfileEditView(UpdateView):
    form_class = ProfileForm
    model = User
    template_name = "edit.html"

    slug_field = "username"
    slug_url_kwarg = "username"

    def get_object(self, queryset=None):  # user from request
        return self.request.user

    def form_valid(self, form):
        user = self.request.user
        new_email = form.cleaned_data["email"] 
        # form.instanse и self.request.user refer to the same object, form.initial stores the old value of the form 
        old_email = form.initial.get("email")
        new_avatar = form.cleaned_data["avatar"]

        if new_avatar:
            form.instance.avatar = compress_image(new_avatar)

        if old_email != new_email: 
            
            users_email = User.objects.filter(email__iexact=new_email, is_email=True)
            if users_email.exists(): 
                form.add_error("email", "This email is already in use.")
                return super().form_invalid(form)

            form.instance.is_email = False

        return super().form_valid(form)

    def get_success_url(self):
        return reverse("profile", 
            kwargs={"username":self.request.user.username}
        )

@login_required
@require_POST
def delete_friend(request, pk):
    request.user.friends.remove(pk)
    FriendRequestModel.objects.create(from_user_id=pk, to_user_id=request.user.id)
    return HttpResponse("The user has been unfriended")

@login_required
@require_POST
def friend_request(request, pk):
    FriendRequestModel.objects.create(from_user_id=request.user.pk, to_user_id=pk)
    return HttpResponse("request was sended")

#принять заявку в др
@login_required
@require_POST
def accept_friend_request(request, pk):
    request_friend = get_object_or_404(FriendRequestModel, from_user_id=pk, to_user_id=request.user.id)

    request.user.friends.add(pk)
    request_friend.delete()
    return HttpResponse("")
    
# отклонить заявку в др
@login_required
@require_POST
def decline_friend_request(request, pk):
    # сделать запрет на отправку заявок на какое-то время

    FriendRequestModel.objects.filter(from_user_id=pk, to_user_id=request.user.id).delete
    return HttpResponse("")
    

# отозвать свою заявку в др
@login_required
@require_POST
def cancel_friend_request(request, pk):
    FriendRequestModel.objects.filter(from_user_id=request.user.id, to_user_id=pk).delete
    return HttpResponse("")
    
from chat.models import Group

@transaction.atomic
@require_POST
def block_user(request, pk):
    if request.user.id == pk:
        return HttpResponse("you cannot block youself", status=403)

    UserBlockModel.objects.create(block_creater_id=request.user.id, block_receiver_id=pk)
    request.user.friends.remove(pk)

    group = Group.objects.filter(
        members=pk, 
        type=Group.GroupType.PRIVATE
    ).filter(
        members=request.user
    )
    

    if group.exists():
        channel_layer = get_channel_layer()
        for id_user in [request.user.id, pk]:

            async_to_sync(channel_layer.group_send)(
                f'user_{id_user}', 
                {
                    "type":"force_block", 
                    "payload":{
                        "type":"force_block", 
                        "group_uuid":str(group[0].uuid), 
                    }
                    
                }
            )

    referer = request.META.get("HTTP_REFERER")
    return redirect(referer or "/")


@transaction.atomic
@require_POST
def unblock_user(request, pk):
    UserBlockModel.objects.filter(block_creater_id=request.user.id, block_receiver_id=pk).delete()

    referer = request.META.get("HTTP_REFERER")
    return redirect(referer or "/")


class FriendsView(ListView):
    model = FriendRequestModel
    template_name = "friends.html"

    def get_queryset(self):
        friends = self.request.user.friends.all()

        return friends

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        requests = FriendRequestModel.objects.filter(
            Q(from_user=user)| Q(to_user=user)
        ).select_related("from_user", "to_user")

        context["send_request"] = [req for req in requests if req.from_user_id == user.id]
        context["get_request"] = [req for req in requests if req.to_user_id == user.id]

        context["block_users"] = UserBlockModel.objects.filter(block_creater=user)

        return context

class ProfileView(DetailView):
    model = User
    template_name = "profile.html"
    success_url = "/"
    
    slug_field = "username"
    slug_url_kwarg = 'username'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        obj = self.object

        context["block_creator"] = UserBlockModel.objects.filter(
            block_creater=user,
            block_receiver=obj
        ).exists()

        context["block_receiver"] = UserBlockModel.objects.filter(
            block_creater=obj,
            block_receiver=user
        ).exists()


        if user.friends.filter(pk=obj.pk).exists():
            context["friend"] = True

        elif FriendRequestModel.objects.filter(
            from_user=user, to_user=obj
        ):
            context["sent"] = True

        elif FriendRequestModel.objects.filter(
            to_user=user, from_user=obj
        ):
            context["request"] = True
        
        return context
        

@require_http_methods("POST")
@ratelimit(key="user", rate="5/h", block=True)
def confirm_email(request):
    user = request.user

    users_email = User.objects.filter(email=user.email, is_email=True)  # There are no users with this verified email.

    if user.email and not user.is_email and users_email.exists():
        send_verification_email.delay(user.id)
        return HttpResponse(
        '<div id="notification" class="notification success">'
        'The message has been sent. check your email'
        '</div>'
        )
    return HttpResponse(
        '<div id="notification" class="notification error">'
        'You dont have email or you confirmed email'
        '</div>'
        )



