from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import CustomUser, CandidateProfile, VoterProfile, SystemConfig

User = get_user_model()

class VoterRegistrationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-input'}), label="Password")
    nomor_identitas = forms.CharField(max_length=50, label="Nomor Identitas (NIK)", widget=forms.TextInput(attrs={'class': 'form-input'}))

    class Meta:
        model = User
        fields = ['username', 'email', 'nama_lengkap', 'photo']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-input'}),
            'email': forms.EmailInput(attrs={'class': 'form-input'}),
            'nama_lengkap': forms.TextInput(attrs={'class': 'form-input'}),
            'photo': forms.FileInput(attrs={'class': 'form-file'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        config = SystemConfig.get_config()
        if not config.is_voter_reg_open():
            raise forms.ValidationError("Pendaftaran pemilih saat ini sedang ditutup.")
        return cleaned_data

    def clean_nomor_identitas(self):
        nik = self.cleaned_data.get('nomor_identitas')
        if VoterProfile.objects.filter(nomor_identitas=nik).exists():
            raise forms.ValidationError("Nomor Identitas (NIK) ini sudah terdaftar.")
        return nik

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'voter'
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            VoterProfile.objects.create(
                user=user,
                nomor_identitas=self.cleaned_data['nomor_identitas']
            )
        return user


class CandidateRegistrationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-input'}), label="Password")
    nomor_urut = forms.IntegerField(label="Nomor Urut", min_value=1, widget=forms.NumberInput(attrs={'class': 'form-input'}))
    deskripsi = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-input', 'rows': 3}), label="Deskripsi Singkat", required=False)
    visi = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-input', 'rows': 3}), label="Visi")
    misi = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-input', 'rows': 4}), label="Misi")

    class Meta:
        model = User
        fields = ['username', 'email', 'nama_lengkap', 'photo']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-input'}),
            'email': forms.EmailInput(attrs={'class': 'form-input'}),
            'nama_lengkap': forms.TextInput(attrs={'class': 'form-input'}),
            'photo': forms.FileInput(attrs={'class': 'form-file'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        config = SystemConfig.get_config()
        if not config.is_candidate_reg_open():
            raise forms.ValidationError("Pendaftaran kandidat saat ini sedang ditutup.")
        return cleaned_data

    def clean_nomor_urut(self):
        no = self.cleaned_data.get('nomor_urut')
        if CandidateProfile.objects.filter(nomor_urut=no).exists():
            raise forms.ValidationError("Nomor urut ini sudah digunakan oleh kandidat lain.")
        return no

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'candidate'
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            CandidateProfile.objects.create(
                user=user,
                nomor_urut=self.cleaned_data['nomor_urut'],
                deskripsi=self.cleaned_data.get('deskripsi', ''),
                visi=self.cleaned_data.get('visi', ''),
                misi=self.cleaned_data.get('misi', '')
            )
        return user


# Profile forms for completion post-login
class VoterProfileForm(forms.ModelForm):
    nomor_identitas = forms.CharField(max_length=50, label="Nomor Identitas (NIK)", widget=forms.TextInput(attrs={'class': 'form-input'}))
    nama_lengkap = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-input'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-input'}))
    photo = forms.ImageField(widget=forms.FileInput(attrs={'class': 'form-file'}), required=False)

    class Meta:
        model = VoterProfile
        fields = ['nomor_identitas']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['nama_lengkap'].initial = self.instance.user.nama_lengkap
            self.fields['email'].initial = self.instance.user.email
            self.fields['photo'].initial = self.instance.user.photo

    def clean_nomor_identitas(self):
        nik = self.cleaned_data.get('nomor_identitas')
        if VoterProfile.objects.filter(nomor_identitas=nik).exclude(id=self.instance.id).exists():
            raise forms.ValidationError("Nomor Identitas (NIK) ini sudah digunakan.")
        return nik

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.nama_lengkap = self.cleaned_data['nama_lengkap']
        user.email = self.cleaned_data['email']
        if self.cleaned_data.get('photo'):
            user.photo = self.cleaned_data['photo']
        user.save()
        if commit:
            profile.save()
        return profile


class CandidateProfileForm(forms.ModelForm):
    nama_lengkap = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-input'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-input'}))
    photo = forms.ImageField(widget=forms.FileInput(attrs={'class': 'form-file'}), required=False)

    class Meta:
        model = CandidateProfile
        fields = ['nomor_urut', 'deskripsi', 'visi', 'misi']
        widgets = {
            'nomor_urut': forms.NumberInput(attrs={'class': 'form-input'}),
            'deskripsi': forms.Textarea(attrs={'class': 'form-input', 'rows': 3}),
            'visi': forms.Textarea(attrs={'class': 'form-input', 'rows': 3}),
            'misi': forms.Textarea(attrs={'class': 'form-input', 'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['nama_lengkap'].initial = self.instance.user.nama_lengkap
            self.fields['email'].initial = self.instance.user.email
            self.fields['photo'].initial = self.instance.user.photo

    def clean_nomor_urut(self):
        no = self.cleaned_data.get('nomor_urut')
        if CandidateProfile.objects.filter(nomor_urut=no).exclude(id=self.instance.id).exists():
            raise forms.ValidationError("Nomor urut ini sudah digunakan oleh kandidat lain.")
        return no

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.nama_lengkap = self.cleaned_data['nama_lengkap']
        user.email = self.cleaned_data['email']
        if self.cleaned_data.get('photo'):
            user.photo = self.cleaned_data['photo']
        user.save()
        if commit:
            profile.save()
        return profile


# Committee panel forms to register voters & candidates
class CommitteeVoterRegisterForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-input'}), label="Password Default")
    nomor_identitas = forms.CharField(max_length=50, label="Nomor Identitas (NIK)", widget=forms.TextInput(attrs={'class': 'form-input'}))

    class Meta:
        model = User
        fields = ['username', 'email', 'nama_lengkap', 'photo']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-input'}),
            'email': forms.EmailInput(attrs={'class': 'form-input'}),
            'nama_lengkap': forms.TextInput(attrs={'class': 'form-input'}),
            'photo': forms.FileInput(attrs={'class': 'form-file'}),
        }

    def clean_nomor_identitas(self):
        nik = self.cleaned_data.get('nomor_identitas')
        if VoterProfile.objects.filter(nomor_identitas=nik).exists():
            raise forms.ValidationError("Nomor Identitas (NIK) ini sudah terdaftar.")
        return nik

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'voter'
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            VoterProfile.objects.create(
                user=user,
                nomor_identitas=self.cleaned_data['nomor_identitas'],
                status_pemilih='registered'
            )
        return user


class CommitteeCandidateRegisterForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-input'}), label="Password Default")
    nomor_urut = forms.IntegerField(label="Nomor Urut", min_value=1, widget=forms.NumberInput(attrs={'class': 'form-input'}))
    deskripsi = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-input', 'rows': 3}), label="Deskripsi Singkat", required=False)
    visi = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-input', 'rows': 3}), label="Visi")
    misi = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-input', 'rows': 4}), label="Misi")

    class Meta:
        model = User
        fields = ['username', 'email', 'nama_lengkap', 'photo']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-input'}),
            'email': forms.EmailInput(attrs={'class': 'form-input'}),
            'nama_lengkap': forms.TextInput(attrs={'class': 'form-input'}),
            'photo': forms.FileInput(attrs={'class': 'form-file'}),
        }

    def clean_nomor_urut(self):
        no = self.cleaned_data.get('nomor_urut')
        if CandidateProfile.objects.filter(nomor_urut=no).exists():
            raise forms.ValidationError("Nomor urut ini sudah digunakan.")
        return no

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'candidate'
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            CandidateProfile.objects.create(
                user=user,
                nomor_urut=self.cleaned_data['nomor_urut'],
                deskripsi=self.cleaned_data.get('deskripsi', ''),
                visi=self.cleaned_data.get('visi', ''),
                misi=self.cleaned_data.get('misi', '')
            )
        return user
