from django import forms
from django.contrib.auth import get_user_model
from .models import CandidateProfile, VoterProfile, ElectionSession

User = get_user_model()

class CommitteeVoterRegisterForm(forms.ModelForm):
    nomor_identitas = forms.CharField(
        max_length=50, 
        label="Nomor Identitas (NIK / NIP / NISN)", 
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Masukkan NIK / NIP / NISN Pemilih'})
    )
    nama_lengkap = forms.CharField(
        max_length=150,
        label="Nama Lengkap",
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Nama lengkap pemilih'})
    )
    jenis_kelamin = forms.ChoiceField(
        choices=(('', '-- Pilih Jenis Kelamin --'), ('L', 'Laki-Laki'), ('P', 'Perempuan')),
        required=False,
        widget=forms.Select(attrs={'class': 'form-input'}),
        label="Jenis Kelamin"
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
        fields = ['deskripsi']

    def clean_nomor_identitas(self):
        nik = self.cleaned_data.get('nomor_identitas').strip()
        active_session = ElectionSession.get_active_session()
        if VoterProfile.objects.filter(election_session=active_session, voter__nomor_identitas=nik).exists():
            raise forms.ValidationError("Nomor identitas ini sudah terdaftar di pemilihan saat ini.")
        return nik

    def clean_face_descriptor(self):
        return self.cleaned_data.get('face_descriptor', '').strip()

    def save(self, commit=True):
        from .models import VoterMaster
        nik = self.cleaned_data.get('nomor_identitas')
        nama = self.cleaned_data.get('nama_lengkap')
        jk = self.cleaned_data.get('jenis_kelamin')
        face = self.cleaned_data.get('face_descriptor')
        
        voter, created = VoterMaster.objects.update_or_create(
            nomor_identitas=nik,
            defaults={
                'nama_lengkap': nama,
                'jenis_kelamin': jk,
            }
        )
        if face:
            voter.face_descriptor = face
            voter.save()

        profile = super().save(commit=False)
        profile.voter = voter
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
