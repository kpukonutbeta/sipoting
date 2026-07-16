from django import forms
from django.contrib.auth import get_user_model
from .models import CandidateProfile, VoterProfile, ElectionSession

User = get_user_model()

class CommitteeVoterRegisterForm(forms.ModelForm):
    nomor_identitas = forms.CharField(
        max_length=50, 
        label="Nomor Identitas (NISN)", 
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Masukkan NISN Pemilih'})
    )
    nama_lengkap = forms.CharField(
        max_length=150,
        label="Nama Lengkap",
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Nama lengkap pemilih'})
    )
    deskripsi = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-input', 'rows': 2, 'placeholder': 'Kelas XII-IPA-1, dll.'}),
        label="Deskripsi (Bebas/Kelas)"
    )
    face_descriptor = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'id_face_descriptor'}),
        label="Data Biometrik Wajah"
    )

    class Meta:
        model = VoterProfile
        fields = ['nomor_identitas', 'nama_lengkap', 'deskripsi', 'face_descriptor']

    def clean_nomor_identitas(self):
        nisn = self.cleaned_data.get('nomor_identitas').strip()
        active_session = ElectionSession.get_active_session()
        if VoterProfile.objects.filter(election_session=active_session, nomor_identitas=nisn).exists():
            raise forms.ValidationError("NISN ini sudah terdaftar di pemilihan saat ini.")
        return nisn

    def clean_face_descriptor(self):
        return self.cleaned_data.get('face_descriptor', '').strip()

    def save(self, commit=True):
        profile = super().save(commit=False)
        profile.status_pemilih = 'registered'
        profile.election_session = ElectionSession.get_active_session()
        if commit:
            profile.save()
        return profile


class CommitteeCandidateRegisterForm(forms.ModelForm):
    nama_lengkap = forms.CharField(
        max_length=150,
        label="Nama Lengkap",
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Nama lengkap kandidat'})
    )
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={'class': 'form-input', 'placeholder': 'Email (opsional)'})
    )
    photo = forms.ImageField(
        label="Foto Resmi",
        widget=forms.FileInput(attrs={'class': 'form-file'}),
        required=False
    )

    class Meta:
        model = CandidateProfile
        fields = ['nomor_urut', 'nama_lengkap', 'email', 'photo', 'deskripsi', 'visi', 'misi']
        widgets = {
            'nomor_urut': forms.NumberInput(attrs={'class': 'form-input', 'placeholder': 'Nomor Urut'}),
            'deskripsi': forms.Textarea(attrs={'class': 'form-input', 'rows': 3, 'placeholder': 'Deskripsi singkat...'}),
            'visi': forms.Textarea(attrs={'class': 'form-input', 'rows': 3, 'placeholder': 'Visi...'}),
            'misi': forms.Textarea(attrs={'class': 'form-input', 'rows': 4, 'placeholder': 'Misi...'}),
        }

    def clean_nomor_urut(self):
        no = self.cleaned_data.get('nomor_urut')
        active_session = ElectionSession.get_active_session()
        if CandidateProfile.objects.filter(election_session=active_session, nomor_urut=no).exists():
            raise forms.ValidationError("Nomor urut ini sudah digunakan pada pemilihan saat ini.")
        return no

    def save(self, commit=True):
        profile = super().save(commit=False)
        profile.election_session = ElectionSession.get_active_session()
        if commit:
            profile.save()
        return profile
