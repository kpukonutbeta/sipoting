from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, CandidateProfile, VoterProfile, ElectionSession, VoteToken, AnonymousVote, VoterMaster

@admin.register(VoterMaster)
class VoterMasterAdmin(admin.ModelAdmin):
    list_display = ('nomor_identitas', 'nama_lengkap', 'email')
    search_fields = ('nomor_identitas', 'nama_lengkap', 'email')
    ordering = ('nama_lengkap',)

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'nama_lengkap', 'role', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('Informasi Tambahan KPU', {'fields': ('role', 'nama_lengkap', 'photo')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Informasi Tambahan KPU', {'fields': ('role', 'nama_lengkap', 'photo', 'email')}),
    )

import re
import urllib.request
import csv
import io
from django.urls import path
from django.shortcuts import render, redirect
from django.contrib import messages
from django.urls import reverse
from django.db import transaction, models
from django.core.files.base import ContentFile

import gdown
import tempfile
import os

def download_image(url):
    match = re.search(r'[?&]id=([a-zA-Z0-9-_]+)', url)
    if not match:
        match = re.search(r'/d/([a-zA-Z0-9-_]+)', url)
    file_id = match.group(1) if match else 'photo'
    
    try:
        temp_dir = tempfile.gettempdir()
        temp_path = os.path.join(temp_dir, f"imported_{file_id}")
        
        # Download using gdown (it handles drive urls automatically)
        output_path = gdown.download(url, temp_path, quiet=True)
        if output_path and os.path.exists(output_path):
            with open(output_path, 'rb') as f:
                content = f.read()
            
            ext = 'jpg'
            if content.startswith(b'\x89PNG\r\n\x1a\n'):
                ext = 'png'
            elif content.startswith(b'GIF89a') or content.startswith(b'GIF87a'):
                ext = 'gif'
            elif b'WEBP' in content[:12]:
                ext = 'webp'
                
            filename = f"imported_{file_id}.{ext}"
            
            try:
                os.remove(output_path)
            except:
                pass
                
            return filename, content
    except Exception as e:
        print(f"Error downloading image with gdown: {e}")
        
    return None, None

def get_csv_export_url(url):
    match = re.search(r'/d/([a-zA-Z0-9-_]+)', url)
    if match:
        return f"https://docs.google.com/spreadsheets/d/{match.group(1)}/export?format=csv"
    return url

@admin.register(CandidateProfile)
class CandidateProfileAdmin(admin.ModelAdmin):
    list_display = ('election_session', 'nomor_urut', 'nama_lengkap', 'email')
    list_filter = ('election_session',)
    search_fields = ('nomor_urut', 'nama_lengkap', 'email')
    ordering = ('election_session', 'nomor_urut')

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('import-gspread/', self.admin_site.admin_view(self.import_gspread), name='voting_candidateprofile_import_gspread'),
        ]
        return custom_urls + urls

    def import_gspread(self, request):
        if request.method == 'POST':
            spreadsheet_url = request.POST.get('spreadsheet_url')
            session_id = request.POST.get('election_session')
            clear_existing = request.POST.get('clear_existing') == '1'

            try:
                election_session = ElectionSession.objects.get(id=session_id)
            except ElectionSession.DoesNotExist:
                messages.error(request, "Sesi pemilihan tidak ditemukan.")
                return redirect(request.path)

            csv_url = get_csv_export_url(spreadsheet_url)

            try:
                req = urllib.request.Request(
                    csv_url, 
                    headers={'User-Agent': 'Mozilla/5.0'}
                )
                with urllib.request.urlopen(req) as response:
                    csv_data = response.read().decode('utf-8')
            except Exception as e:
                messages.error(request, f"Gagal mengambil data dari Google Sheets. Pastikan link dibagikan ke publik. Error: {e}")
                return redirect(request.path)

            f = io.StringIO(csv_data)
            reader = csv.reader(f)
            
            try:
                headers = next(reader)
            except StopIteration:
                messages.error(request, "Spreadsheet kosong.")
                return redirect(request.path)

            header_map = {}
            for idx, h in enumerate(headers):
                h_lower = h.lower().strip()
                if 'nama' in h_lower:
                    header_map['nama'] = idx
                elif 'visi' in h_lower:
                    header_map['visi'] = idx
                elif 'misi' in h_lower:
                    header_map['misi'] = idx
                elif 'deskripsi' in h_lower or 'profil' in h_lower or 'prestasi' in h_lower or 'pencapaian' in h_lower:
                    header_map['deskripsi'] = idx
                elif 'foto' in h_lower:
                    header_map['foto'] = idx

            required_cols = ['nama', 'visi', 'misi', 'deskripsi']
            missing = [c for c in required_cols if c not in header_map]
            if missing:
                messages.error(request, f"Kolom wajib tidak ditemukan di spreadsheet: {', '.join(missing)}")
                return redirect(request.path)

            imported_count = 0
            
            try:
                with transaction.atomic():
                    if clear_existing:
                        CandidateProfile.objects.filter(election_session=election_session).delete()

                    if not clear_existing:
                        max_urut = CandidateProfile.objects.filter(election_session=election_session).aggregate(models.Max('nomor_urut'))['nomor_urut__max']
                        next_nomor = (max_urut or 0) + 1
                    else:
                        next_nomor = 1

                    for row in reader:
                        if not row or not row[header_map['nama']].strip():
                            continue

                        nama = row[header_map['nama']].strip()
                        visi = row[header_map['visi']].strip()
                        misi = row[header_map['misi']].strip()
                        deskripsi = row[header_map['deskripsi']].strip()
                        foto_url = row[header_map['foto']].strip() if 'foto' in header_map else ''

                        candidate = CandidateProfile(
                            election_session=election_session,
                            nomor_urut=next_nomor,
                            nama_lengkap=nama,
                            visi=visi,
                            misi=misi,
                            deskripsi=deskripsi
                        )

                        if foto_url:
                            filename, content = download_image(foto_url)
                            if filename and content:
                                candidate.photo.save(filename, ContentFile(content), save=False)
                            else:
                                messages.warning(request, f"Foto untuk kandidat '{nama}' gagal diunduh. Pastikan link foto Google Drive diatur ke publik ('Siapa saja yang memiliki link').")

                        candidate.save()
                        next_nomor += 1
                        imported_count += 1
            except Exception as e:
                messages.error(request, f"Gagal menyimpan data kandidat. Error: {e}")
                return redirect(request.path)

            messages.success(request, f"Berhasil mengimpor {imported_count} kandidat ke sesi '{election_session.nama}'.")
            return redirect(reverse('admin:voting_candidateprofile_changelist'))

        sessions = ElectionSession.objects.all().order_by('-created_at')
        active_session = ElectionSession.get_active_session()
        context = {
            **self.admin_site.each_context(request),
            'opts': self.model._meta,
            'sessions': sessions,
            'active_session': active_session,
            'title': "Import Google Sheets"
        }
        return render(request, 'admin/voting/candidateprofile/import_gspread.html', context)

@admin.register(VoterProfile)
class VoterProfileAdmin(admin.ModelAdmin):
    list_display = ('election_session', 'get_nomor_identitas', 'get_nama_lengkap', 'deskripsi', 'status_pemilih', 'is_excluded')
    list_filter = ('election_session', 'status_pemilih', 'is_excluded')
    search_fields = ('voter__nomor_identitas', 'voter__nama_lengkap', 'voter__email', 'deskripsi')
    ordering = ('election_session', 'voter__nama_lengkap')

    def get_nomor_identitas(self, obj):
        return obj.voter.nomor_identitas if obj.voter else '-'
    get_nomor_identitas.short_description = 'Nomor Identitas'
    get_nomor_identitas.admin_order_field = 'voter__nomor_identitas'

    def get_nama_lengkap(self, obj):
        return obj.voter.nama_lengkap if obj.voter else 'Belum Terasosiasi'
    get_nama_lengkap.short_description = 'Nama Lengkap'
    get_nama_lengkap.admin_order_field = 'voter__nama_lengkap'

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('import-gspread/', self.admin_site.admin_view(self.import_gspread), name='voting_voterprofile_import_gspread'),
        ]
        return custom_urls + urls

    def import_gspread(self, request):
        if request.method == 'POST':
            action_type = request.POST.get('action_type', 'import_gspread')

            if action_type == 'import_gspread':
                spreadsheet_url = request.POST.get('spreadsheet_url')
                session_id = request.POST.get('election_session')
                clear_existing = request.POST.get('clear_existing') == '1'

                try:
                    election_session = ElectionSession.objects.get(id=session_id)
                except ElectionSession.DoesNotExist:
                    messages.error(request, "Sesi pemilihan tidak ditemukan.")
                    return redirect(request.path)

                csv_url = get_csv_export_url(spreadsheet_url)

                try:
                    req = urllib.request.Request(
                        csv_url, 
                        headers={'User-Agent': 'Mozilla/5.0'}
                    )
                    with urllib.request.urlopen(req) as response:
                        csv_data = response.read().decode('utf-8')
                except Exception as e:
                    messages.error(request, f"Gagal mengambil data dari Google Sheets. Pastikan link dibagikan ke publik. Error: {e}")
                    return redirect(request.path)

                f = io.StringIO(csv_data)
                reader = csv.reader(f)
                
                try:
                    headers = next(reader)
                except StopIteration:
                    messages.error(request, "Spreadsheet kosong.")
                    return redirect(request.path)

                header_map = {}
                for idx, h in enumerate(headers):
                    h_lower = h.lower().strip()
                    if 'nomor' in h_lower or 'identitas' in h_lower or 'nisn' in h_lower or 'nik' in h_lower or 'nip' in h_lower:
                        header_map['nomor_identitas'] = idx
                    elif 'nama' in h_lower:
                        header_map['nama_lengkap'] = idx
                    elif 'deskripsi' in h_lower or 'alamat' in h_lower or 'unit' in h_lower or 'kerja' in h_lower or 'kelas' in h_lower:
                        header_map['deskripsi'] = idx

                required_cols = ['nomor_identitas', 'nama_lengkap']
                missing = [c for c in required_cols if c not in header_map]
                if missing:
                    messages.error(request, f"Kolom wajib tidak ditemukan di spreadsheet: {', '.join(missing)}")
                    return redirect(request.path)

                imported_count = 0
                
                try:
                    with transaction.atomic():
                        if clear_existing:
                            VoterProfile.objects.filter(election_session=election_session).delete()

                        for row in reader:
                            if not row or not row[header_map['nomor_identitas']].strip():
                                continue

                            nomor_identitas = row[header_map['nomor_identitas']].strip()
                            nama_lengkap = row[header_map['nama_lengkap']].strip()
                            deskripsi = row[header_map['deskripsi']].strip() if 'deskripsi' in header_map else ''

                            voter, created = VoterMaster.objects.update_or_create(
                                nomor_identitas=nomor_identitas,
                                defaults={
                                    'nama_lengkap': nama_lengkap,
                                }
                            )

                            VoterProfile.objects.update_or_create(
                                election_session=election_session,
                                voter=voter,
                                defaults={
                                    'deskripsi': deskripsi,
                                }
                            )
                            imported_count += 1
                except Exception as e:
                    messages.error(request, f"Gagal menyimpan data DPT. Error: {e}")
                    return redirect(request.path)

                messages.success(request, f"Berhasil mengimpor {imported_count} DPT ke sesi '{election_session.nama}'.")
                return redirect(reverse('admin:voting_voterprofile_changelist'))

            elif action_type == 'copy_session':
                source_session_id = request.POST.get('source_session')
                target_session_id = request.POST.get('target_session')
                clear_existing = request.POST.get('clear_existing') == '1'

                if not source_session_id or not target_session_id:
                    messages.error(request, "Pilih sesi asal dan sesi tujuan.")
                    return redirect(request.path)

                if source_session_id == target_session_id:
                    messages.error(request, "Sesi asal dan sesi tujuan tidak boleh sama.")
                    return redirect(request.path)

                try:
                    source_session = ElectionSession.objects.get(id=source_session_id)
                    target_session = ElectionSession.objects.get(id=target_session_id)
                except ElectionSession.DoesNotExist:
                    messages.error(request, "Sesi pemilihan tidak ditemukan.")
                    return redirect(request.path)

                try:
                    with transaction.atomic():
                        if clear_existing:
                            VoterProfile.objects.filter(election_session=target_session).delete()

                        source_voters = VoterProfile.objects.filter(election_session=source_session)
                        copied_count = 0
                        
                        for sv in source_voters:
                            VoterProfile.objects.update_or_create(
                                election_session=target_session,
                                voter=sv.voter,
                                defaults={
                                    'deskripsi': sv.deskripsi,
                                    'status_pemilih': 'registered',
                                    'is_excluded': False,
                                }
                            )
                            copied_count += 1
                            
                    messages.success(request, f"Berhasil menyalin {copied_count} DPT dari sesi '{source_session.nama}' ke sesi '{target_session.nama}'.")
                    return redirect(reverse('admin:voting_voterprofile_changelist'))
                except Exception as e:
                    messages.error(request, f"Gagal menyalin DPT. Error: {e}")
                    return redirect(request.path)

        sessions = ElectionSession.objects.all().order_by('-created_at')
        active_session = ElectionSession.get_active_session()
        context = {
            **self.admin_site.each_context(request),
            'opts': self.model._meta,
            'sessions': sessions,
            'active_session': active_session,
            'title': "Import & Salin DPT"
        }
        return render(request, 'admin/voting/voterprofile/import_gspread.html', context)

@admin.register(ElectionSession)
class ElectionSessionAdmin(admin.ModelAdmin):
    list_display = ('nama', 'status', 'candidate_reg_start', 'candidate_reg_end', 'voter_reg_start', 'voter_reg_end', 'voting_start', 'voting_end', 'token_expiry_minutes')
    list_filter = ('status',)
    search_fields = ('nama',)

@admin.register(VoteToken)
class VoteTokenAdmin(admin.ModelAdmin):
    list_display = ('code', 'election_session', 'created_at', 'is_distributed', 'is_used', 'is_valid')
    list_filter = ('is_used', 'is_distributed')
    search_fields = ('code', 'election_session__nama')
    readonly_fields = ('code', 'election_session', 'created_at')

@admin.register(AnonymousVote)
class AnonymousVoteAdmin(admin.ModelAdmin):
    list_display = ('election_session', 'candidate', 'created_at')
    readonly_fields = ('election_session', 'candidate', 'created_at')

    # Read-only model to prevent tampering with votes
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
