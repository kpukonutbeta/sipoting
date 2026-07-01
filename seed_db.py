import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sipoting.settings')
django.setup()

from django.contrib.auth import get_user_model
from voting.models import CustomUser, CandidateProfile, VoterProfile, SystemConfig
from django.utils import timezone
from datetime import timedelta

User = get_user_model()

def seed():
    print("Mulai seeding data...")

    # 1. Buat Config Sistem Default
    config = SystemConfig.get_config()
    config.candidate_reg_start = timezone.now() - timedelta(days=2)
    config.candidate_reg_end = timezone.now() + timedelta(days=7)
    config.voter_reg_start = timezone.now() - timedelta(days=2)
    config.voter_reg_end = timezone.now() + timedelta(days=7)
    config.token_expiry_minutes = 20
    config.is_published = False
    config.save()
    print("-> SystemConfig default berhasil dibuat/diperbarui.")

    # 2. Buat Super Admin
    admin_user, created = User.objects.get_or_create(
        username='admin',
        defaults={
            'email': 'admin@kpu.go.id',
            'role': 'admin',
            'nama_lengkap': 'Super Admin KPU',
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
        ('panitia1', 'panitia1@kpu.go.id', 'Budi Santoso'),
        ('panitia2', 'panitia2@kpu.go.id', 'Siti Rahma')
    ]
    for username, email, nama in committee_users:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'role': 'committee',
                'nama_lengkap': nama,
                'is_staff': True  # Boleh akses django admin jika perlu
            }
        )
        if created:
            user.set_password('panitia123')
            user.save()
            print(f"-> Panitia '{username}' / 'panitia123' berhasil dibuat.")
        else:
            print(f"-> Panitia '{username}' sudah ada.")

    # 4. Buat Kandidat (Candidates)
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
        user, user_created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'role': 'candidate',
                'nama_lengkap': nama
            }
        )
        if user_created:
            user.set_password('kandidat123')
            user.save()
        
        profile, profile_created = CandidateProfile.objects.get_or_create(
            user=user,
            defaults={
                'nomor_urut': no_urut,
                'deskripsi': deskripsi,
                'visi': visi,
                'misi': misi
            }
        )
        if user_created or profile_created:
            print(f"-> Kandidat No. {no_urut} '{nama}' ({username}) / 'kandidat123' berhasil dibuat.")
        else:
            print(f"-> Kandidat No. {no_urut} '{nama}' sudah ada.")

    # 5. Buat Pemilih (Voters)
    voters_data = [
        ('pemilih1', 'pemilih1@gmail.com', 'Dewi Lestari', '12345678901'),
        ('pemilih2', 'pemilih2@gmail.com', 'Eko Prasetyo', '12345678902'),
        ('pemilih3', 'pemilih3@gmail.com', 'Farhan Kurnia', '12345678903')
    ]
    
    for username, email, nama, nik in voters_data:
        user, user_created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'role': 'voter',
                'nama_lengkap': nama
            }
        )
        if user_created:
            user.set_password('pemilih123')
            user.save()
            
        profile, profile_created = VoterProfile.objects.get_or_create(
            user=user,
            defaults={
                'nomor_identitas': nik,
                'status_pemilih': 'registered'
            }
        )
        if user_created or profile_created:
            print(f"-> Pemilih '{nama}' NIK: {nik} ({username}) / 'pemilih123' berhasil dibuat.")
        else:
            print(f"-> Pemilih '{nama}' sudah ada.")

    print("Seeding selesai dengan sukses!")

if __name__ == '__main__':
    seed()
