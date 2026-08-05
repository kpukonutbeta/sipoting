from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ('admin', 'Super Admin'),
        ('committee', 'Ketua Panitia Penyelenggara'),
        ('registration_officer', 'Petugas Registrasi'),
        ('token_officer', 'Petugas Token'),
        ('booth_user', 'User Bilik Suara'),
        ('candidate', 'Kandidat Pemilihan'),
        ('voter', 'Pemilih'),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='voter')
    nama_lengkap = models.CharField(max_length=150, blank=True)
    photo = models.ImageField(upload_to='photos/', blank=True, null=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class ElectionSession(models.Model):
    STATUS_CHOICES = (
        ('setup', 'Pembukaan (Setting Timeline)'),
        ('candidate_reg', 'Pendaftaran Kandidat'),
        ('voter_reg', 'Pendaftaran DPT & Verifikasi Wajah'),
        ('preparation', 'Persiapan Pemungutan'),
        ('voting', 'Pemungutan Suara'),
        ('published', 'Hasil Dipublikasikan'),
        ('closed', 'Ditutup (Arsip)'),
    )
    nama = models.CharField(max_length=200, verbose_name="Nama Pemilihan")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='setup')
    created_at = models.DateTimeField(auto_now_add=True)
    
    candidate_reg_start = models.DateTimeField(null=True, blank=True, verbose_name="Mulai Pendaftaran Kandidat")
    candidate_reg_end = models.DateTimeField(null=True, blank=True, verbose_name="Selesai Pendaftaran Kandidat")
    voter_reg_start = models.DateTimeField(null=True, blank=True, verbose_name="Mulai Pendaftaran Pemilih")
    voter_reg_end = models.DateTimeField(null=True, blank=True, verbose_name="Selesai Pendaftaran Pemilih")
    voting_start = models.DateTimeField(null=True, blank=True, verbose_name="Mulai Pemungutan Suara")
    voting_end = models.DateTimeField(null=True, blank=True, verbose_name="Selesai Pemungutan Suara")
    
    token_expiry_minutes = models.PositiveIntegerField(default=20, verbose_name="Masa Berlaku Token (Menit)")
    face_match_threshold = models.FloatField(
        default=0.55, 
        verbose_name="Batas Toleransi Pencocokan Wajah (Threshold)",
        help_text="Batas Euclidean Distance (rentang 0.1 - 1.0). Nilai lebih kecil berarti lebih ketat (misal 0.45), nilai lebih besar berarti lebih longgar (misal 0.6)."
    )

    def __str__(self):
        return f"{self.nama} ({self.get_status_display()})"

    @classmethod
    def get_active_session(cls):
        return cls.objects.exclude(status='closed').order_by('-created_at').first()


class CandidateProfile(models.Model):
    election_session = models.ForeignKey(ElectionSession, on_delete=models.CASCADE, related_name='candidates')
    nomor_urut = models.PositiveIntegerField(null=True, blank=True, verbose_name="Nomor Urut")
    nama_lengkap = models.CharField(max_length=150, verbose_name="Nama Lengkap")
    email = models.EmailField(blank=True, null=True, verbose_name="Email")
    photo = models.ImageField(upload_to='photos/', blank=True, null=True, verbose_name="Foto Resmi")
    deskripsi = models.TextField(blank=True, verbose_name="Deskripsi Singkat")
    visi = models.TextField(blank=True, verbose_name="Visi")
    misi = models.TextField(blank=True, verbose_name="Misi")

    def __str__(self):
        nomor = f"No. {self.nomor_urut} - " if self.nomor_urut is not None else ""
        return f"{nomor}{self.nama_lengkap}"

    class Meta:
        ordering = ['nomor_urut']
        unique_together = ('election_session', 'nomor_urut')


class VoterMaster(models.Model):
    GENDER_CHOICES = (
        ('L', 'Laki-Laki'),
        ('P', 'Perempuan'),
    )
    nomor_identitas = models.CharField(max_length=50, unique=True, verbose_name="NIK/NIP/NISN")
    nama_lengkap = models.CharField(max_length=150, verbose_name="Nama Lengkap")
    jenis_kelamin = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True, null=True, verbose_name="Jenis Kelamin")
    email = models.EmailField(blank=True, null=True, verbose_name="Email")
    photo = models.ImageField(upload_to='photos/', blank=True, null=True, verbose_name="Foto Resmi")
    face_descriptor = models.TextField(blank=True, null=True, verbose_name="Deskriptor Wajah (JSON)")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nama_lengkap} ({self.nomor_identitas})"


class VoterProfile(models.Model):
    STATUS_CHOICES = (
        ('registered', 'Terdaftar'),
        ('present', 'Hadir di TPS (Menunggu)'),
        ('token_given', 'Sudah Diberi Token'),
        ('voted', 'Selesai Memilih'),
    )
    election_session = models.ForeignKey(ElectionSession, on_delete=models.CASCADE, related_name='voters')
    voter = models.ForeignKey(VoterMaster, on_delete=models.CASCADE, related_name='profiles', null=True, blank=True)
    deskripsi = models.TextField(blank=True, null=True, verbose_name="Deskripsi/Kelas")
    status_pemilih = models.CharField(max_length=20, choices=STATUS_CHOICES, default='registered')
    is_excluded = models.BooleanField(default=False, verbose_name="Dikecualikan")
    presence_registered_at = models.DateTimeField(null=True, blank=True, verbose_name="Waktu Registrasi Kehadiran")

    def __str__(self):
        desc = f" ({self.deskripsi})" if self.deskripsi else ""
        if self.voter:
            return f"{self.voter.nama_lengkap} ({self.voter.nomor_identitas}){desc}"
        return f"DPT Belum Terasosiasi (ID: {self.id}){desc}"

    class Meta:
        unique_together = ('election_session', 'voter')


class VoteToken(models.Model):
    election_session = models.ForeignKey(ElectionSession, on_delete=models.CASCADE, related_name='tokens')
    code = models.CharField(max_length=50, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_distributed = models.BooleanField(default=False, verbose_name="Sudah Diserahkan")
    distributed_at = models.DateTimeField(null=True, blank=True, verbose_name="Waktu Diserahkan")
    is_used = models.BooleanField(default=False)

    def __str__(self):
        status_str = 'Terpakai' if self.is_used else ('Diserahkan' if self.is_distributed else 'Aktif')
        return f"Token: {self.code} ({status_str})"

    def is_valid(self):
        if self.is_used or self.election_session.status != 'voting':
            return False
        if not self.distributed_at:
            return False
        if self.election_session.token_expiry_minutes == 0:
            return True
        from datetime import timedelta
        expiry_limit = self.distributed_at + timedelta(minutes=self.election_session.token_expiry_minutes)
        return timezone.now() <= expiry_limit


class AnonymousVote(models.Model):
    election_session = models.ForeignKey(ElectionSession, on_delete=models.CASCADE, related_name='votes')
    candidate = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name='votes')
    vote_token = models.OneToOneField(VoteToken, on_delete=models.CASCADE, related_name='vote', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Suara Masuk untuk Kandidat No. {self.candidate.nomor_urut} ({self.election_session.nama})"
