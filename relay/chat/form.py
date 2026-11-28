from django import forms
from .models import Group
from login.models import User

class UserCheckboxSelect(forms.CheckboxSelectMultiple):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        instance = getattr(value, "instance", None)

        if instance is not None:
            option["attrs"]["data-avatar"] = instance.get_avatar_url()

        return option

class GroupForm(forms.ModelForm):
    name = forms.CharField(max_length=50, label="Name group", widget=forms.TextInput(attrs={"class":"form-control"}))
    members = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(), 
        widget=UserCheckboxSelect,
        required=True, 
        label="Add members"
    )

    class Meta:
        model = Group
        fields = ["name",'avatar'] 

    def __init__(self, *args, members_queryset=None, edit=False, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["members"]
        if members_queryset:
            field = self.fields["members"]
            field.queryset = members_queryset
            field.label_from_instance = lambda user: f"{user.first_name} {user.last_name} ({user.username})"
        if edit:
            field.required = False
            
            
        