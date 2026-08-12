import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sipoting.settings')
django.setup()

from django.contrib.auth import get_user_model
from voting.models import CustomUser, CandidateProfile, VoterProfile, ElectionSession, VoterMaster
from django.utils import timezone
from datetime import timedelta

User = get_user_model()

def seed():
    print("Mulai seeding data...")

    # 1. Buat Masa Pemilihan Aktif (ElectionSession)
    session, session_created = ElectionSession.objects.get_or_create(
        nama="Pemilihan Raya Konawe Utara 2026",
        defaults={
            'status': 'voting',
            'candidate_reg_start': timezone.now() - timedelta(days=2),
            'candidate_reg_end': timezone.now() + timedelta(days=7),
            'voter_reg_start': timezone.now() - timedelta(days=2),
            'voter_reg_end': timezone.now() + timedelta(days=7),
            'voting_start': timezone.now() - timedelta(days=1),
            'voting_end': timezone.now() + timedelta(days=1),
            'token_expiry_minutes': 20,
        }
    )
    if session_created:
        print(f"-> Masa Pemilihan '{session.nama}' berhasil dibuat.")
    else:
        print(f"-> Masa Pemilihan '{session.nama}' sudah ada.")

    # 2. Buat Super Admin
    admin_user, created = User.objects.get_or_create(
        username='admin',
        defaults={
            'email': 'admin@sipoting.local',
            'role': 'admin',
            'nama_lengkap': 'Super Admin',
            'is_staff': True,
            'is_superuser': True
        }
    )
    if created:
        admin_user.set_password('admin123')
        admin_user.save()
        print("-> Super Admin 'admin' / 'admin123' berhasil dibuat.")
    else:
        print("-> Super Admin 'admin' sudah ada.")
    # 3. Buat Panitia (Committee)
    committee_users = [
        ('panitia1', 'panitia1@sipoting.local', 'Budi Santoso (Ketua Panitia)'),
        ('panitia2', 'panitia2@sipoting.local', 'Siti Rahma (Ketua Panitia)')
    ]
    for username, email, nama in committee_users:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'role': 'committee',
                'nama_lengkap': nama,
                'is_staff': True
            }
        )
        if created:
            user.set_password('panitia123')
            user.save()
            print(f"-> Ketua Panitia '{username}' / 'panitia123' berhasil dibuat.")
        else:
            print(f"-> Ketua Panitia '{username}' sudah ada.")

    # 3b. Buat Petugas Registrasi (Registration Officer)
    reg_users = [
        ('registrator1', 'registrator1@sipoting.local', 'Ahmad Dani (Petugas Registrasi)'),
        ('registrator2', 'registrator2@sipoting.local', 'Dewi Sartika (Petugas Registrasi)')
    ]
    for username, email, nama in reg_users:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'role': 'registration_officer',
                'nama_lengkap': nama,
                'is_staff': True
            }
        )
        if created:
            user.set_password('panitia123')
            user.save()
            print(f"-> Petugas Registrasi '{username}' / 'panitia123' berhasil dibuat.")
        else:
            print(f"-> Petugas Registrasi '{username}' sudah ada.")

    # 3c. Buat Petugas Token (Token Officer)
    token_users = [
        ('token1', 'token1@sipoting.local', 'Rian Hidayat (Petugas Token)'),
        ('token2', 'token2@sipoting.local', 'Lani Amelia (Petugas Token)')
    ]
    for username, email, nama in token_users:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'role': 'token_officer',
                'nama_lengkap': nama,
                'is_staff': True
            }
        )
        if created:
            user.set_password('panitia123')
            user.save()
            print(f"-> Petugas Token '{username}' / 'panitia123' berhasil dibuat.")
        else:
            print(f"-> Petugas Token '{username}' sudah ada.")

    # 3d. Buat User Bilik (Booth User)
    booth_users = [
        ('bilik1', 'bilik1@sipoting.local', 'Bilik TPS 01 (User Bilik)'),
        ('bilik2', 'bilik2@sipoting.local', 'Bilik TPS 02 (User Bilik)')
    ]
    for username, email, nama in booth_users:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'role': 'booth_user',
                'nama_lengkap': nama,
                'is_staff': True
            }
        )
        if created:
            user.set_password('panitia123')
            user.save()
            print(f"-> User Bilik '{username}' / 'panitia123' berhasil dibuat.")
        else:
            print(f"-> User Bilik '{username}' sudah ada.")

    candidates_data = [
        ('kandidat1', 'kandidat1@gmail.com', 'Andi Wijaya', 1, 
         'Mewujudkan masyarakat digital yang cerdas dan mandiri.',
         'Membangun ekosistem teknologi berkualitas untuk pendidikan dan ekonomi.',
         '1. Meningkatkan literasi teknologi masyarakat.\n2. Mendukung UMKM Go Digital.\n3. Menyediakan akses internet gratis di ruang publik.'),
        
        ('kandidat2', 'kandidat2@gmail.com', 'Citra Lestari', 2,
         'Menghadirkan pemilu dan kepemimpinan yang transparan, jujur, serta adil.',
         'Mendorong tata kelola organisasi yang bersih dan berbasis kerakyatan.',
         '1. Transparansi anggaran 100% secara real-time.\n2. Layanan pengaduan masyarakat cepat respon 24 jam.\n3. Kolaborasi lintas sektor.')
    ]
    
    for username, email, nama, no_urut, deskripsi, visi, misi in candidates_data:
        profile, profile_created = CandidateProfile.objects.get_or_create(
            election_session=session,
            nomor_urut=no_urut,
            defaults={
                'nama_lengkap': nama,
                'email': email,
                'deskripsi': deskripsi,
                'visi': visi,
                'misi': misi
            }
        )
        if profile_created:
            print(f"-> Kandidat No. {no_urut} '{nama}' berhasil dibuat.")
        else:
            print(f"-> Kandidat No. {no_urut} '{nama}' sudah ada.")

    # 5. Buat Pemilih (Voters)
    voters_data = [
        ('pemilih1', 'pemilih1@gmail.com', 'Dewi Lestari', '12345678901'),
        ('pemilih2', 'pemilih2@gmail.com', 'Eko Prasetyo', '12345678902'),
        ('pemilih3', 'pemilih3@gmail.com', 'Farhan Kurnia', '12345678903')
    ]
    
    for username, email, nama, nik in voters_data:
        voter, voter_created = VoterMaster.objects.get_or_create(
            nomor_identitas=nik,
            defaults={
                'nama_lengkap': nama,
                'email': email,
            }
        )
        
        profile, profile_created = VoterProfile.objects.get_or_create(
            election_session=session,
            voter=voter,
            defaults={
                'status_pemilih': 'registered'
            }
        )
        if profile_created:
            print(f"-> Pemilih '{nama}' NIK: {nik} berhasil dibuat.")
        else:
            print(f"-> Pemilih '{nama}' sudah ada.")

    print("Seeding selesai dengan sukses!")

if __name__ == '__main__':
    seed()
