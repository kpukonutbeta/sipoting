from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta

class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ('admin', 'Super Admin'),
        ('committee', 'Panitia Penyelenggara'),
        ('candidate', 'Kandidat Pemilihan'),
        ('voter', 'Pemilih'),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='voter')
    nama_lengkap = models.CharField(max_length=150, blank=True)
    photo = models.ImageField(upload_to='photos/', blank=True, null=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class CandidateProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='candidate_profile')
    nomor_urut = models.PositiveIntegerField(unique=True, null=True, blank=True)
    deskripsi = models.TextField(blank=True)
    visi = models.TextField(blank=True)
    misi = models.TextField(blank=True)

    def __str__(self):
        nomor = f"No. {self.nomor_urut} - " if self.nomor_urut is not None else ""
        return f"{nomor}{self.user.nama_lengkap or self.user.username}"

    class Meta:
        ordering = ['nomor_urut']


class VoterProfile(models.Model):
    STATUS_CHOICES = (
        ('registered', 'Terdaftar'),
        ('present', 'Hadir di TPS (Menunggu)'),
        ('token_given', 'Sudah Diberi Token'),
        ('voted', 'Selesai Memilih'),
    )
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='voter_profile')
    nomor_identitas = models.CharField(max_length=50, unique=True, null=True, blank=True) # NIK
    status_pemilih = models.CharField(max_length=20, choices=STATUS_CHOICES, default='registered')

    def __str__(self):
        return f"{self.user.nama_lengkap or self.user.username} - NIK: {self.nomor_identitas or '-'}"


class SystemConfig(models.Model):
    candidate_reg_start = models.DateTimeField(null=True, blank=True, verbose_name="Mulai Pendaftaran Kandidat")
    candidate_reg_end = models.DateTimeField(null=True, blank=True, verbose_name="Selesai Pendaftaran Kandidat")
    voter_reg_start = models.DateTimeField(null=True, blank=True, verbose_name="Mulai Pendaftaran Pemilih")
    voter_reg_end = models.DateTimeField(null=True, blank=True, verbose_name="Selesai Pendaftaran Pemilih")
    token_expiry_minutes = models.PositiveIntegerField(default=20, verbose_name="Masa Berlaku Token (Menit)")
    is_published = models.BooleanField(default=False, verbose_name="Hasil Dipublikasikan")

    def __str__(self):
        return "Pengaturan Sistem Pemilu"

    @classmethod
    def get_config(cls):
        config, created = cls.objects.get_or_create(id=1)
        return config

    def is_candidate_reg_open(self):
        now = timezone.now()
        if self.candidate_reg_start and self.candidate_reg_end:
            return self.candidate_reg_start <= now <= self.candidate_reg_end
        return True # Default to open if not configured

    def is_voter_reg_open(self):
        now = timezone.now()
        if self.voter_reg_start and self.voter_reg_end:
            return self.voter_reg_start <= now <= self.voter_reg_end
        return True # Default to open if not configured


class VoteToken(models.Model):
    code = models.CharField(max_length=50, unique=True)
    voter = models.ForeignKey(VoterProfile, on_delete=models.CASCADE, related_name='tokens')
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)

    def __str__(self):
        return f"Token: {self.code} ({'Terpakai' if self.is_used else 'Aktif'})"

    def is_valid(self):
        return not self.is_used and timezone.now() < self.expires_at

    @property
    def time_remaining_seconds(self):
        if self.is_used:
            return 0
        rem = (self.expires_at - timezone.now()).total_seconds()
        return max(0, int(rem))


class AnonymousVote(models.Model):
    candidate = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name='votes')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Suara Masuk untuk Kandidat No. {self.candidate.nomor_urut}"
