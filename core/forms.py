from django import forms
from django.contrib.auth import authenticate
from .models import User, Event, Gallery


class LoginForm(forms.Form):
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
            'placeholder': 'curator@afterframes.studio',
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
            'placeholder': '••••••••',
        })
    )

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get('email')
        password = cleaned_data.get('password')

        if email and password:
            user = authenticate(username=email, password=password)
            if not user:
                raise forms.ValidationError("Invalid email or password. Please try again.")
            cleaned_data['user'] = user
        return cleaned_data


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['title', 'description', 'event_date', 'location']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
                'placeholder': "e.g. Spring Rose Gala / Studio Archive 04",
            }),
            'description': forms.Textarea(attrs={
                'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
                'rows': 3,
                'placeholder': 'Creative brief, shot list, or curation notes...',
            }),
            'event_date': forms.DateInput(attrs={
                'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink font-mono text-xs focus:outline-none focus:border-af-plum transition duration-200',
                'type': 'date',
            }),
            'location': forms.TextInput(attrs={
                'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
                'placeholder': 'Location / Venue',
            }),
        }


class GalleryForm(forms.ModelForm):
    pin = forms.CharField(
        max_length=6,
        min_length=4,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted focus:outline-none focus:border-af-plum transition duration-200 font-mono tracking-wider',
            'placeholder': '123456',
        }),
        help_text="Set or update the 6-digit access PIN for customer access."
    )

    class Meta:
        model = Gallery
        fields = ['title', 'description', 'is_published']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted focus:outline-none focus:border-af-plum transition duration-200',
            }),
            'description': forms.Textarea(attrs={
                'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted focus:outline-none focus:border-af-plum transition duration-200',
                'rows': 2,
            }),
            'is_published': forms.CheckboxInput(attrs={
                'class': 'w-4 h-4 rounded-sm border-af-border-strong bg-af-surface text-af-plum focus:ring-0',
            }),
        }


class CrewCreateForm(forms.Form):
    name = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
            'placeholder': 'Enter Full Name',
        })
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
            'placeholder': 'Enter Email Address',
        })
    )
    role = forms.ChoiceField(
        choices=User.Role.choices,
        initial=User.Role.TEAM_MEMBER,
        widget=forms.Select(attrs={
            'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
        })
    )
    password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
            'placeholder': 'Minimum 8 characters',
        })
    )
    password_confirm = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-3.5 py-2.5 bg-af-surface border border-af-border-strong rounded-md text-af-ink placeholder-af-muted font-sans text-sm focus:outline-none focus:border-af-plum transition duration-200',
            'placeholder': 'Repeat initial password',
        })
    )

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("A crew account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        pw = cleaned.get('password')
        pw2 = cleaned.get('password_confirm')
        if pw and pw2 and pw != pw2:
            self.add_error('password_confirm', "Passwords do not match.")
        return cleaned

    def create_crew_user(self):
        email = self.cleaned_data['email']
        base_username = email.split('@')[0][:24] or 'crew'
        username = base_username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}_{counter}"
            counter += 1
        return User.objects.create_user(
            username=username,
            email=email,
            password=self.cleaned_data['password'],
            name=self.cleaned_data['name'].strip(),
            role=self.cleaned_data['role'],
        )
