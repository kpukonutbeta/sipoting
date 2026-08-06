import secrets, json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from datetime import timedelta
from django.db import transaction
from django.db.models import Count, Case, When, Value, BooleanField, IntegerField
from django.contrib import messages
from django.http import JsonResponse

from .models import CustomUser, CandidateProfile, VoterProfile, ElectionSession, VoteToken, AnonymousVote
from .forms import (
    CommitteeVoterRegisterForm, CommitteeCandidateRegisterForm
)

# Helper decorator for role restrictions
def role_required(roles):
    def decorator(view_func):
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            if request.user.role in roles or request.user.is_superuser:
                return view_func(request, *args, **kwargs)
            raise PermissionDenied
        return _wrapped_view
    return decorator


def home(request):
    session = ElectionSession.get_active_session()
    
    # Calculate stats for home page
    if session:
        candidates = CandidateProfile.objects.filter(election_session=session)
        voters_count = VoterProfile.objects.filter(election_session=session).count()
        is_candidate_reg_open = (session.status == 'candidate_reg')
        is_voter_reg_open = (session.status == 'voter_reg')
        candidates_count = candidates.count()
    else:
        candidates = CandidateProfile.objects.none()
        voters_count = 0
        is_candidate_reg_open = False
        is_voter_reg_open = False
        candidates_count = 0

    context = {
        'session': session,
        'candidates_count': candidates_count,
        'voters_count': voters_count,
        'is_candidate_reg_open': is_candidate_reg_open,
        'is_voter_reg_open': is_voter_reg_open,
    }
    return render(request, 'voting/home.html', context)


def login_view(request):
    if request.user.is_authenticated:
        return redirect_by_role(request.user)

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                return redirect_by_role(user)
        else:
            messages.error(request, "Username atau password salah.")
    else:
        form = AuthenticationForm()
    
    return render(request, 'voting/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, "Anda telah keluar dari sistem.")
    return redirect('home')


def redirect_by_role(user):
    if user.is_superuser or user.role in ['admin', 'committee', 'registration_officer', 'token_officer']:
        return redirect('committee_dashboard')
    elif user.role == 'booth_user':
        return redirect('voting_booth')
    return redirect('home')


# SELF-REGISTRATION VIEWS (DISABLED)

def register_voter(request):
    messages.error(request, "Pendaftaran mandiri dinonaktifkan. Pendaftaran pemilih hanya dapat dilakukan oleh Panitia.")
    return redirect('home')


def register_candidate(request):
    messages.error(request, "Pendaftaran mandiri dinonaktifkan. Pendaftaran kandidat hanya dapat dilakukan oleh Panitia.")
    return redirect('home')


# PROFILE VIEWS (DISABLED)

@login_required
@role_required(['admin'])
def profile_voter(request):
    raise PermissionDenied


@login_required
@role_required(['admin'])
def profile_candidate(request):
    raise PermissionDenied


# COMMITTEE LIFECYCLE ACTIONS

@login_required
@role_required(['committee', 'admin'])
def create_session(request):
    if request.method == 'POST':
        nama = request.POST.get('nama', '').strip()
        if nama:
            # Close active session
            ElectionSession.objects.exclude(status='closed').update(status='closed')
            
            # Create new
            session = ElectionSession.objects.create(
                nama=nama,
                status='setup'
            )
            messages.success(request, f"Masa pemilihan baru '{session.nama}' berhasil dibuat!")
        else:
            messages.error(request, "Nama pemilihan wajib diisi.")
    return redirect('committee_dashboard')


REPLAY_TRIGGER_TOKENS = {}


@login_required
@role_required(['committee', 'admin'])
def change_session_status(request):
    if request.method == 'POST':
        session = ElectionSession.get_active_session()
        if session:
            new_status = request.POST.get('status')
            if new_status in dict(ElectionSession.STATUS_CHOICES):
                if new_status == 'preparation':
                    unverified_voters = VoterProfile.objects.filter(
                        election_session=session,
                        is_excluded=False,
                        voter__face_descriptor__isnull=True
                    ) | VoterProfile.objects.filter(
                        election_session=session,
                        is_excluded=False,
                        voter__face_descriptor=''
                    )
                    
                    if unverified_voters.exists():
                        messages.error(
                            request, 
                            "Gagal beralih ke tahap Persiapan Pemungutan. Terdapat pemilih yang belum melakukan verifikasi wajah dan belum dikecualikan."
                        )
                        return redirect('/committee/?tab=presence')

                session.status = new_status
                session.save()
                
                if new_status == 'published':
                    import time
                    REPLAY_TRIGGER_TOKENS[session.id] = str(int(time.time() * 1000))
                    
                messages.success(request, f"Status pemilihan berhasil diubah menjadi: {session.get_status_display()}")
        else:
            messages.error(request, "Tidak ada masa pemilihan aktif.")
    return redirect('committee_dashboard')

@login_required
@role_required(['committee', 'admin'])
def trigger_replay(request):
    import time
    session = ElectionSession.get_active_session()
    if session and session.status == 'published':
        REPLAY_TRIGGER_TOKENS[session.id] = str(int(time.time() * 1000))
        messages.success(request, "Animasi hasil pemilu berhasil dipicu untuk putar ulang!")
    else:
        messages.error(request, "Sesi pemilihan tidak aktif atau belum dipublikasikan.")
    return redirect('committee_dashboard')


@login_required
@role_required(['committee', 'admin', 'token_officer'])
def generate_mass_tokens(request):
    session = ElectionSession.get_active_session()
    if not session or session.status != 'preparation':
        messages.error(request, "Aksi ini hanya dapat dilakukan pada tahap Persiapan Pemungutan.")
        return redirect('committee_dashboard')

    # Count voters with face_descriptor registered (DPT aktif)
    active_voters_count = VoterProfile.objects.filter(
        election_session=session,
        voter__face_descriptor__isnull=False
    ).exclude(voter__face_descriptor='').count()

    if active_voters_count == 0:
        messages.error(request, "Belum ada DPT aktif (terverifikasi wajah) di sesi ini.")
        return redirect('committee_dashboard')

    with transaction.atomic():
        # Clear existing tokens for this session
        VoteToken.objects.filter(election_session=session).delete()
        
        created = 0
        while created < active_voters_count:
            code = secrets.token_hex(4).upper() # 8 characters
            if not VoteToken.objects.filter(code=code).exists():
                VoteToken.objects.create(
                    election_session=session,
                    code=code,
                    is_distributed=False,
                    is_used=False
                )
                created += 1
        
        messages.success(request, f"Berhasil membuat {created} token secara massal untuk DPT aktif.")
    return redirect('/committee/?tab=token')


# COMMITTEE DASHBOARD VIEWS

@login_required
@role_required(['committee', 'admin', 'registration_officer', 'token_officer'])
def committee_dashboard(request):
    session = ElectionSession.get_active_session()
    active_tab = request.GET.get('tab', 'voters')
    
    # Enforce role-based tabs on backend
    user = request.user
    if not (user.is_superuser or user.role in ['admin', 'committee']):
        if user.role == 'registration_officer':
            if active_tab not in ['voters', 'presence']:
                active_tab = 'voters'
            if active_tab == 'presence' and (not session or session.status != 'voting'):
                active_tab = 'voters'
        elif user.role == 'token_officer':
            if active_tab not in ['token_pool', 'token']:
                active_tab = 'token' if (session and session.status == 'voting') else 'token_pool'
            if active_tab == 'token' and (not session or session.status != 'voting'):
                active_tab = 'token_pool'
        else:
            raise PermissionDenied
    else:
        if active_tab in ['presence', 'token'] and (not session or session.status != 'voting'):
            active_tab = 'voters'
        if active_tab == 'token_pool' and (not session or session.status not in ['preparation', 'voting']):
            active_tab = 'voters'
        if active_tab == 'results' and (not session or session.status not in ['published', 'closed']):
            active_tab = 'voters'
    
    if not session:
        # Render page without active session
        return render(request, 'voting/committee_dashboard.html', {
            'session': None,
            'active_tab': active_tab
        })

    # 1. Voters & Presence search logic
    voter_query = request.GET.get('voter_search', '')
    if active_tab == 'presence':
        base_queryset = VoterProfile.objects.filter(election_session=session, is_excluded=False)
    else:
        base_queryset = VoterProfile.objects.filter(election_session=session)

    if voter_query:
        # Filter matching NIP or Name within the base queryset
        voters_list = base_queryset.filter(voter__nomor_identitas__icontains=voter_query) | base_queryset.filter(voter__nama_lengkap__icontains=voter_query)
    else:
        voters_list = base_queryset

    # Sort: unregistered face status first, then registered, then sorted by name
    if active_tab != 'presence':
        voters_list = voters_list.annotate(
            has_face=Case(
                When(voter__face_descriptor__isnull=True, then=Value(False)),
                When(voter__face_descriptor='', then=Value(False)),
                default=Value(True),
                output_field=BooleanField(),
            )
        ).order_by('has_face', 'voter__nama_lengkap')
    else:
        voters_list = voters_list.annotate(
            status_weight=Case(
                When(status_pemilih='registered', then=Value(1)),
                When(status_pemilih='present', then=Value(2)),
                When(status_pemilih='token_given', then=Value(3)),
                When(status_pemilih='voted', then=Value(4)),
                default=Value(5),
                output_field=IntegerField(),
            )
        ).order_by('status_weight', 'voter__nama_lengkap')

    # 2. Token Generator tab: list of voters marked as 'present'
    present_voters = VoterProfile.objects.filter(election_session=session, status_pemilih='present').order_by('presence_registered_at', 'id')

    # 3. Integrity Monitoring Stats
    tps_registered_voters = VoterProfile.objects.filter(election_session=session, status_pemilih__in=['present', 'token_given', 'voted']).count()
    used_tokens_count = VoteToken.objects.filter(election_session=session, is_used=True).count()
    total_votes_count = AnonymousVote.objects.filter(election_session=session).count()
    
    if session.token_expiry_minutes == 0:
        expired_tokens_count = 0
    elif session.status in ['published', 'closed']:
        expired_tokens_count = VoteToken.objects.filter(
            election_session=session,
            is_distributed=True,
            is_used=False
        ).count()
    else:
        expiry_limit = timedelta(minutes=session.token_expiry_minutes)
        cutoff = timezone.now() - expiry_limit
        expired_tokens_count = VoteToken.objects.filter(
            election_session=session,
            is_distributed=True,
            is_used=False,
            distributed_at__lt=cutoff
        ).count()

    integrity_ok = (used_tokens_count == total_votes_count)
    
    voters_status_counts = VoterProfile.objects.filter(election_session=session).values('status_pemilih').annotate(count=Count('status_pemilih'))
    status_summary = {item['status_pemilih']: item['count'] for item in voters_status_counts}

    # 4. Results & Publish
    candidates = CandidateProfile.objects.filter(election_session=session).annotate(vote_count=Count('votes'))
    
    color_palette = [
        {'color': '#6366f1', 'gradient': 'linear-gradient(90deg, #6366f1, #a5b4fc)', 'light_bg': 'linear-gradient(135deg, rgba(99, 102, 241, 0.15), rgba(168, 85, 247, 0.05))', 'border': 'rgba(99, 102, 241, 0.25)'},
        {'color': '#10b981', 'gradient': 'linear-gradient(90deg, #10b981, #6ee7b7)', 'light_bg': 'linear-gradient(135deg, rgba(16, 185, 129, 0.15), rgba(52, 211, 153, 0.05))', 'border': 'rgba(16, 185, 129, 0.25)'},
        {'color': '#f59e0b', 'gradient': 'linear-gradient(90deg, #f59e0b, #fde047)', 'light_bg': 'linear-gradient(135deg, rgba(245, 158, 11, 0.15), rgba(251, 191, 36, 0.05))', 'border': 'rgba(245, 158, 11, 0.25)'},
        {'color': '#f43f5e', 'gradient': 'linear-gradient(90deg, #f43f5e, #fda4af)', 'light_bg': 'linear-gradient(135deg, rgba(244, 63, 94, 0.15), rgba(253, 164, 175, 0.05))', 'border': 'rgba(244, 63, 94, 0.25)'},
        {'color': '#3b82f6', 'gradient': 'linear-gradient(90deg, #3b82f6, #93c5fd)', 'light_bg': 'linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(147, 197, 253, 0.05))', 'border': 'rgba(59, 130, 246, 0.25)'},
    ]
    for idx, candidate in enumerate(candidates):
        palette = color_palette[idx % len(color_palette)]
        candidate.color = palette['color']
        candidate.gradient = palette['gradient']
        candidate.light_bg = palette['light_bg']
        candidate.border = palette['border']

    total_valid_votes = sum(c.vote_count for c in candidates)
    
    winner = None
    if total_valid_votes > 0:
        max_votes = max(c.vote_count for c in candidates)
        top_candidates = [c for c in candidates if c.vote_count == max_votes]
        if len(top_candidates) == 1:
            winner = top_candidates[0]

    # 5. Token Pool List for Monitoring
    token_pool = VoteToken.objects.filter(election_session=session).order_by('is_used', 'id')
    
    votes = None
    if session.status in ['published', 'closed']:
        votes = AnonymousVote.objects.filter(election_session=session).order_by('created_at').select_related('vote_token', 'candidate')

    context = {
        'session': session,
        'active_tab': active_tab,
        'voters_list': voters_list,
        'voter_query': voter_query,
        'present_voters': present_voters,
        'tps_registered_voters': tps_registered_voters,
        'used_tokens_count': used_tokens_count,
        'expired_tokens_count': expired_tokens_count,
        'total_votes_count': total_votes_count,
        'integrity_ok': integrity_ok,
        'status_summary': status_summary,
        'candidates': candidates,
        'total_valid_votes': total_valid_votes,
        'winner': winner,
        'token_pool': token_pool,
        'votes': votes,
    }
    return render(request, 'voting/committee_dashboard.html', context)


# COMMITTEE ACTIONS

@login_required
@role_required(['committee', 'admin', 'registration_officer'])
def committee_verify_presence(request, voter_id):
    voter = get_object_or_404(VoterProfile, id=voter_id)
    session = voter.election_session
    is_test = request.GET.get('test') == 'true'
    is_re_register = request.GET.get('re_register') == 'true'

    if is_re_register and voter.status_pemilih == 'voted':
        messages.error(request, "Tidak dapat meregistrasi ulang wajah pemilih yang sudah selesai memilih.")
        return redirect('/committee/?tab=voters')

    if not is_test and not is_re_register:
        if voter.status_pemilih != 'registered':
            messages.warning(request, f"Status pemilih ini sudah {voter.get_status_pemilih_display()}.")
            if session.status == 'voting':
                return redirect('/committee/?tab=presence')
            else:
                return redirect('/committee/?tab=voters')
    else:
        if not is_re_register and not voter.voter.face_descriptor:
            messages.error(request, "Pemilih belum memiliki data wajah terdaftar untuk diuji.")
            return redirect('/committee/?tab=voters')

    if request.method == 'POST':
        verification_type = request.POST.get('verification_type')
        
        if verification_type == 'face':
            if voter.voter.face_descriptor:
                if session.status == 'voting':
                    voter.status_pemilih = 'present'
                    voter.presence_registered_at = timezone.now()
                    messages.success(request, f"Verifikasi wajah berhasil! Pemilih {voter.voter.nama_lengkap} aktif (Hadir di TPS).")
                    voter.save()
                else:
                    messages.warning(request, "Verifikasi wajah hanya dapat dilakukan pada tahap pemungutan suara.")
            else:
                messages.error(request, "Pemilih belum memiliki data wajah terdaftar.")
                
        elif verification_type == 'register':
            face_descriptor = request.POST.get('face_descriptor')
            if face_descriptor:
                voter.voter.face_descriptor = face_descriptor
                voter.voter.save()
                if session.status == 'voting':
                    voter.status_pemilih = 'present'
                    voter.presence_registered_at = timezone.now()
                    messages.success(request, f"Registrasi wajah berhasil! Pemilih {voter.voter.nama_lengkap} aktif (Hadir di TPS).")
                else:
                    voter.status_pemilih = 'registered'
                    messages.success(request, f"Registrasi wajah berhasil untuk pemilih {voter.voter.nama_lengkap}.")
                voter.save()
            else:
                messages.error(request, "Data biometrik wajah tidak valid.")
                
        elif verification_type == 'bypass':
            if session.status == 'voting':
                voter.status_pemilih = 'present'
                voter.presence_registered_at = timezone.now()
                messages.success(request, f"Kehadiran berhasil dikonfirmasi (Bypass Manual)! Pemilih {voter.voter.nama_lengkap} aktif (Hadir di TPS).")
            else:
                voter.status_pemilih = 'registered'
                messages.success(request, f"Kehadiran manual terkonfirmasi untuk {voter.voter.nama_lengkap}.")
            voter.save()
            
        else:
            messages.error(request, "Metode verifikasi tidak valid atau dibatalkan.")
            if session.status == 'voting':
                return redirect('/committee/?tab=presence')
            else:
                return redirect('/committee/?tab=voters')
        
        if session.status == 'voting':
            return redirect('/committee/?tab=presence')
        else:
            return redirect('/committee/?tab=voters')

    return render(request, 'voting/committee_verify_presence.html', {
        'voter': voter,
        'is_test': is_test,
        'is_re_register': is_re_register
    })


@login_required
@role_required(['committee', 'admin', 'registration_officer'])
def mark_present(request, voter_id):
    voter = get_object_or_404(VoterProfile, id=voter_id)
    if voter.status_pemilih == 'registered':
        voter.status_pemilih = 'present'
        voter.presence_registered_at = timezone.now()
        voter.save()
        messages.success(request, f"Pemilih {voter.voter.nama_lengkap} ditandai hadir di TPS.")
    else:
        messages.warning(request, f"Status pemilih ini sudah {voter.get_status_pemilih_display()}.")
    return redirect('/committee/?tab=presence')


@login_required
@role_required(['committee', 'admin', 'token_officer'])
def distribute_token(request, voter_id):
    voter = get_object_or_404(VoterProfile, id=voter_id)
    if voter.status_pemilih != 'present':
        messages.error(request, "Token hanya dapat diberikan untuk pemilih yang berstatus Hadir di TPS.")
        return redirect('/committee/?tab=token')

    session = voter.election_session
    if request.method == 'POST':
        token_id = request.POST.get('token_id')
        is_scanned = request.POST.get('is_scanned') == 'true'
        
        if not token_id:
            messages.error(request, "Silakan pilih token yang ingin diserahkan.")
            return redirect('distribute_token', voter_id=voter.id)

        token = get_object_or_404(VoteToken, id=token_id, election_session=session, is_distributed=False)
        
        with transaction.atomic():
            token.is_distributed = True
            token.distributed_at = timezone.now()
            token.save()
            
            voter.status_pemilih = 'token_given'
            voter.save()
            
        messages.success(request, f"Token {token.code} berhasil diserahkan kepada pemilih {voter.voter.nama_lengkap}.")
        
        if is_scanned:
            return redirect('/committee/?tab=token')
            
        # Display the distributed token code for manual select (needs printing)
        context = {
            'token': token,
            'voter': voter,
            'config': session,
        }
        return render(request, 'voting/token_display.html', context)
        
    tokens = VoteToken.objects.filter(election_session=session, is_distributed=False)
    return render(request, 'voting/distribute_token.html', {'voter': voter, 'tokens': tokens})


@login_required
@role_required(['committee', 'admin', 'token_officer'])
def cancel_token_distribution(request, token_id):
    if request.method == 'POST':
        token = get_object_or_404(VoteToken, id=token_id)
        if token.is_distributed and not token.is_used:
            token.is_distributed = False
            token.distributed_at = None
            token.save()
            messages.success(request, f"Status penyerahan token {token.code} berhasil dibatalkan.")
        else:
            messages.error(request, "Token belum diserahkan atau sudah digunakan untuk memilih.")
    return redirect('/committee/?tab=token_pool')


@login_required
@role_required(['committee', 'admin'])
def deregister_voter(request, voter_id):
    voter = get_object_or_404(VoterProfile, id=voter_id)
    if voter.status_pemilih == 'token_given':
        voter.status_pemilih = 'voted'
        voter.save()
        messages.success(request, f"Pemilih {voter.voter.nama_lengkap} berhasil dide-registrasi (ditandai Selesai).")
    elif voter.status_pemilih == 'voted':
        messages.info(request, f"Pemilih {voter.voter.nama_lengkap} sudah berstatus Selesai Memilih.")
    else:
        messages.error(request, "Pemilih belum menerima token.")
    return redirect('/committee/?tab=monitor')


@login_required
@role_required(['committee', 'admin'])
def reset_voter_status(request, voter_id):
    voter = get_object_or_404(VoterProfile, id=voter_id)
    if voter.status_pemilih in ['present', 'token_given']:
        voter.status_pemilih = 'registered'
        voter.presence_registered_at = None
        voter.save()
        messages.success(request, f"Status kehadiran pemilih {voter.voter.nama_lengkap} berhasil direset.")
    else:
        messages.error(request, "Tidak bisa mereset pemilih yang sudah selesai memilih.")
    return redirect('/committee/?tab=monitor')


@login_required
def super_admin_deregister_voter(request, voter_id):
    if not request.user.is_superuser:
        raise PermissionDenied("Hanya Super Admin yang dapat melakukan tindakan ini.")
        
    voter = get_object_or_404(VoterProfile, id=voter_id)
    if voter.status_pemilih != 'registered':
        old_status = voter.get_status_pemilih_display()
        voter.status_pemilih = 'registered'
        voter.presence_registered_at = None
        voter.save()
        messages.success(request, f"Pemilih {voter.voter.nama_lengkap} (sebelumnya: {old_status}) berhasil dide-registrasi kembali ke status Terdaftar.")
    else:
        messages.error(request, f"Pemilih {voter.voter.nama_lengkap} sudah berstatus Terdaftar.")
        
    return redirect('/committee/?tab=presence')


@login_required
@role_required(['committee', 'admin'])
def publish_results(request):
    if request.method == 'POST':
        session = ElectionSession.get_active_session()
        if session:
            session.status = 'published'
            session.save()
            import time
            REPLAY_TRIGGER_TOKENS[session.id] = str(int(time.time() * 1000))
            messages.success(request, "Hasil Pemilu telah berhasil dipublikasikan untuk umum.")
    return redirect('/committee/?tab=results')


# COMMITTEE REGISTRATION ACTIONS (ADD NEW)

@login_required
@role_required(['committee', 'admin', 'registration_officer'])
def committee_register_voter(request):
    session = ElectionSession.get_active_session()
    if not session or session.status != 'voter_reg':
        messages.error(request, "Pendaftaran DPT saat ini terkunci/tidak aktif.")
        return redirect('committee_dashboard')

    if request.method == 'POST':
        form = CommitteeVoterRegisterForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Pemilih baru berhasil ditambahkan ke DPT.")
            return redirect('/committee/?tab=presence')
    else:
        form = CommitteeVoterRegisterForm()
    return render(request, 'voting/committee_register_voter.html', {'form': form, 'session': session})


@login_required
@role_required(['committee', 'admin'])
def committee_register_candidate(request):
    session = ElectionSession.get_active_session()
    if not session or session.status != 'candidate_reg':
        messages.error(request, "Pendaftaran Kandidat saat ini terkunci/tidak aktif.")
        return redirect('committee_dashboard')

    if request.method == 'POST':
        form = CommitteeCandidateRegisterForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Kandidat baru berhasil ditambahkan.")
            return redirect('/committee/?tab=results')
    else:
        form = CommitteeCandidateRegisterForm()
    return render(request, 'voting/committee_register_candidate.html', {'form': form})


# DIGITAL VOTING BOOTH (PEMUNGUTAN SUARA)

@login_required
@role_required(['booth_user'])
def voting_booth(request):
    if request.method == 'GET' and 'reset' in request.GET:
        if 'voting_token' in request.session:
            del request.session['voting_token']

    if request.method == 'POST':
        token_code = request.POST.get('token_code', '').strip().upper()
        try:
            token = VoteToken.objects.get(code=token_code)
            if token.is_valid():
                request.session['voting_token'] = token_code
                return redirect('booth_select_candidate')
            else:
                messages.error(request, "Token sudah digunakan atau pemungutan suara belum aktif.")
        except VoteToken.DoesNotExist:
            messages.error(request, "Kode Token tidak terdaftar di database.")
            
    return render(request, 'voting/voting_booth.html')


@login_required
@role_required(['booth_user'])
def booth_select_candidate(request):
    token_code = request.session.get('voting_token')
    if not token_code:
        messages.error(request, "Silakan masukkan token terlebih dahulu di bilik suara.")
        return redirect('voting_booth')
        
    try:
        token = VoteToken.objects.get(code=token_code)
        if not token.is_valid():
            del request.session['voting_token']
            messages.error(request, "Token tidak valid atau pemilu tidak aktif.")
            return redirect('voting_booth')
    except VoteToken.DoesNotExist:
        del request.session['voting_token']
        messages.error(request, "Token tidak valid.")
        return redirect('voting_booth')

    candidates = CandidateProfile.objects.filter(election_session=token.election_session)
    context = {
        'candidates': candidates,
        'token': token,
    }
    return render(request, 'voting/booth_select_candidate.html', context)


@login_required
@role_required(['booth_user'])
def booth_vote(request):
    if request.method != 'POST':
        return redirect('voting_booth')
        
    token_code = request.session.get('voting_token')
    if not token_code:
        messages.error(request, "Token tidak ditemukan. Sesi berakhir.")
        return redirect('voting_booth')
        
    candidate_id = request.POST.get('candidate_id')
    candidate = get_object_or_404(CandidateProfile, id=candidate_id)

    with transaction.atomic():
        token = VoteToken.objects.select_for_update().get(code=token_code)
        if not token.is_valid():
            del request.session['voting_token']
            messages.error(request, "Token sudah digunakan atau tidak valid.")
            return redirect('voting_booth')

        # 1. Anonymously record the vote (Linked to the election session and the token used)
        AnonymousVote.objects.create(
            election_session=token.election_session,
            candidate=candidate,
            vote_token=token
        )
        
        # 2. Invalidate the token
        token.is_used = True
        token.save()
        
        # Clear token session
        del request.session['voting_token']

    return render(request, 'voting/vote_success.html', {'candidate': candidate})


# PUBLIC ELECTION RESULTS

def results_view(request):
    session = ElectionSession.get_active_session()
    if not session:
        messages.warning(request, "Tidak ada pemilu aktif saat ini.")
        return redirect('home')

    if session.status not in ['voting', 'published', 'closed']:
        messages.error(request, "Hasil pemungutan suara belum dipublikasikan oleh Panitia.")
        return redirect('home')

    user_is_com = request.user.is_authenticated and (request.user.role in ['committee', 'admin'] or request.user.is_superuser)

    # Base queryset for candidates
    candidates = CandidateProfile.objects.filter(election_session=session)
    
    # Hide raw candidate vote counts from visitors during voting stage
    if session.status in ['published', 'closed'] or user_is_com:
        candidates = candidates.annotate(vote_count=Count('votes'))
        votes_sequence = list(AnonymousVote.objects.filter(election_session=session).order_by('created_at').values_list('candidate_id', flat=True))
        votes = AnonymousVote.objects.filter(election_session=session).order_by('created_at').select_related('vote_token', 'candidate')
    else:
        # Avoid leaking counts (annotate with 0)
        candidates = candidates.annotate(vote_count=Value(0, output_field=IntegerField()))
        votes_sequence = []
        votes = AnonymousVote.objects.none()

    color_palette = [
        {'color': '#6366f1', 'gradient': 'linear-gradient(90deg, #6366f1, #a5b4fc)', 'light_bg': 'linear-gradient(135deg, rgba(99, 102, 241, 0.15), rgba(168, 85, 247, 0.05))', 'border': 'rgba(99, 102, 241, 0.25)'},
        {'color': '#10b981', 'gradient': 'linear-gradient(90deg, #10b981, #6ee7b7)', 'light_bg': 'linear-gradient(135deg, rgba(16, 185, 129, 0.15), rgba(52, 211, 153, 0.05))', 'border': 'rgba(16, 185, 129, 0.25)'},
        {'color': '#f59e0b', 'gradient': 'linear-gradient(90deg, #f59e0b, #fde047)', 'light_bg': 'linear-gradient(135deg, rgba(245, 158, 11, 0.15), rgba(251, 191, 36, 0.05))', 'border': 'rgba(245, 158, 11, 0.25)'},
        {'color': '#f43f5e', 'gradient': 'linear-gradient(90deg, #f43f5e, #fda4af)', 'light_bg': 'linear-gradient(135deg, rgba(244, 63, 94, 0.15), rgba(253, 164, 175, 0.05))', 'border': 'rgba(244, 63, 94, 0.25)'},
        {'color': '#3b82f6', 'gradient': 'linear-gradient(90deg, #3b82f6, #93c5fd)', 'light_bg': 'linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(147, 197, 253, 0.05))', 'border': 'rgba(59, 130, 246, 0.25)'},
    ]
    for idx, candidate in enumerate(candidates):
        palette = color_palette[idx % len(color_palette)]
        candidate.color = palette['color']
        candidate.gradient = palette['gradient']
        candidate.light_bg = palette['light_bg']
        candidate.border = palette['border']

    if session.status in ['published', 'closed'] or user_is_com:
        total_valid_votes = sum(c.vote_count for c in candidates)
        winner = None
        if total_valid_votes > 0:
            max_votes = max(c.vote_count for c in candidates)
            top_candidates = [c for c in candidates if c.vote_count == max_votes]
            if len(top_candidates) == 1:
                winner = top_candidates[0]
        chart_votes = [c.vote_count for c in candidates]
    else:
        total_valid_votes = 0
        winner = None
        chart_votes = [0 for _ in candidates]

    chart_labels = [f"No. {c.nomor_urut} - {c.nama_lengkap}" for c in candidates]

    total_dpt = VoterProfile.objects.filter(election_session=session).count()
    status_present = VoterProfile.objects.filter(election_session=session, status_pemilih='present').count()
    status_token_given = VoterProfile.objects.filter(election_session=session, status_pemilih='token_given').count()
    status_voted = VoterProfile.objects.filter(election_session=session, status_pemilih='voted').count()
    
    distributed_tokens_count = VoteToken.objects.filter(election_session=session, is_distributed=True).count()
    used_tokens_count = VoteToken.objects.filter(election_session=session, is_used=True).count()
    unused_tokens_count = VoteToken.objects.filter(election_session=session, is_used=False).count()
    total_votes_count = AnonymousVote.objects.filter(election_session=session).count()
    
    tps_registered_voters = max(status_present + status_token_given + status_voted, distributed_tokens_count, used_tokens_count)
    
    if session.token_expiry_minutes == 0:
        expired_tokens_count = 0
    elif session.status in ['published', 'closed']:
        expired_tokens_count = VoteToken.objects.filter(
            election_session=session,
            is_distributed=True,
            is_used=False
        ).count()
    else:
        expiry_limit = timedelta(minutes=session.token_expiry_minutes)
        cutoff = timezone.now() - expiry_limit
        expired_tokens_count = VoteToken.objects.filter(
            election_session=session,
            is_distributed=True,
            is_used=False,
            distributed_at__lt=cutoff
        ).count()

    integrity_ok = (used_tokens_count == total_votes_count)

    context = {
        'config': session,
        'candidates': candidates,
        'total_valid_votes': total_valid_votes,
        'winner': winner,
        'chart_labels': chart_labels,
        'chart_votes': chart_votes,
        'is_committee_viewer': user_is_com,
        'total_dpt': total_dpt,
        'status_present': status_present,
        'status_token_given': status_token_given,
        'status_voted': status_voted,
        'tps_registered_voters': tps_registered_voters,
        'distributed_tokens_count': distributed_tokens_count,
        'used_tokens_count': used_tokens_count,
        'unused_tokens_count': unused_tokens_count,
        'expired_tokens_count': expired_tokens_count,
        'total_votes_count': total_votes_count,
        'integrity_ok': integrity_ok,
        'votes_sequence': votes_sequence,
        'votes': votes,
        'animation_token': REPLAY_TRIGGER_TOKENS.get(session.id, "0"),
    }
    return render(request, 'voting/results.html', context)


@login_required
@role_required(['committee', 'admin', 'registration_officer'])
def toggle_exclude_voter(request, voter_id):
    if request.method == 'POST':
        voter = get_object_or_404(VoterProfile, id=voter_id)
        try:
            data = json.loads(request.body)
            voter.is_excluded = data.get('is_excluded', False)
            voter.save()
            return JsonResponse({'status': 'success', 'is_excluded': voter.is_excluded})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Invalid request method'}, status=405)


@login_required
@role_required(['committee', 'admin', 'token_officer'])
def print_all_tokens(request):
    session = ElectionSession.get_active_session()
    if not session:
        messages.error(request, "Tidak ada masa pemilihan aktif.")
        return redirect('committee_dashboard')
        
    active_only = request.GET.get('active_only') == 'true'
    
    queryset = VoteToken.objects.filter(election_session=session)
    if active_only:
        queryset = queryset.filter(is_used=False)
        
    tokens = list(queryset.order_by('id'))
    # Chunk the tokens into groups of 4
    token_chunks = [tokens[i:i + 4] for i in range(0, len(tokens), 4)]
    return render(request, 'voting/print_all_tokens.html', {
        'token_chunks': token_chunks,
        'session': session,
        'has_tokens': len(tokens) > 0,
        'active_only': active_only
    })


@login_required
@role_required(['committee', 'admin'])
def reset_voting_session(request):
    if request.method == 'POST':
        session = ElectionSession.get_active_session()
        if not session:
            messages.error(request, "Tidak ada masa pemilihan aktif.")
            return redirect('committee_dashboard')
            
        with transaction.atomic():
            # 1. Rollback stage to preparation
            session.status = 'preparation'
            session.save()
            
            # Clear replay token
            REPLAY_TRIGGER_TOKENS[session.id] = "0"
            
            # 2. Clear/reset votes (AnonymousVote)
            AnonymousVote.objects.filter(election_session=session).delete()
            
            # 3. Clear existing tokens (VoteToken)
            VoteToken.objects.filter(election_session=session).delete()
            
            # 4. Reset voter statuses to 'registered'
            VoterProfile.objects.filter(election_session=session).update(status_pemilih='registered')
            
            # 5. Auto generate new tokens for active DPTs
            active_voters_count = VoterProfile.objects.filter(
                election_session=session,
                is_excluded=False
            ).count()
            
            created = 0
            while created < active_voters_count:
                code = secrets.token_hex(4).upper()
                if not VoteToken.objects.filter(code=code).exists():
                    VoteToken.objects.create(
                        election_session=session,
                        code=code,
                        is_distributed=False,
                        is_used=False
                    )
                    created += 1
            
            messages.success(
                request, 
                f"Pemungutan suara berhasil direset! Tahap kembali ke Persiapan, {created} token baru telah digenerate, dan suara direset."
            )
            
        return redirect('/committee/?tab=voters')
    return redirect('committee_dashboard')


@login_required
@role_required(['committee', 'admin', 'token_officer'])
def view_single_token(request, token_id):
    token = get_object_or_404(VoteToken, id=token_id)
    back_url = request.GET.get('back', 'token')
    return render(request, 'voting/token_display.html', {
        'token': token,
        'back_url': back_url
    })


def api_integrity_stats(request):
    session = ElectionSession.get_active_session()
    if not session:
        return JsonResponse({
            'status': 'error',
            'message': 'No active session'
        }, status=404)

    if session.status not in ['voting', 'published', 'closed']:
        return JsonResponse({
            'status': 'error',
            'message': 'Pemantauan hasil tidak tersedia pada tahap ini.'
        }, status=403)

    total_dpt = VoterProfile.objects.filter(election_session=session).count()
    status_present = VoterProfile.objects.filter(election_session=session, status_pemilih='present').count()
    status_token_given = VoterProfile.objects.filter(election_session=session, status_pemilih='token_given').count()
    status_voted = VoterProfile.objects.filter(election_session=session, status_pemilih='voted').count()
    
    distributed_tokens_count = VoteToken.objects.filter(election_session=session, is_distributed=True).count()
    used_tokens_count = VoteToken.objects.filter(election_session=session, is_used=True).count()
    unused_tokens_count = VoteToken.objects.filter(election_session=session, is_used=False).count()
    total_votes_count = AnonymousVote.objects.filter(election_session=session).count()
    
    if session.token_expiry_minutes == 0:
        expired_tokens_count = 0
    elif session.status in ['published', 'closed']:
        expired_tokens_count = VoteToken.objects.filter(
            election_session=session,
            is_distributed=True,
            is_used=False
        ).count()
    else:
        expiry_limit = timedelta(minutes=session.token_expiry_minutes)
        cutoff = timezone.now() - expiry_limit
        expired_tokens_count = VoteToken.objects.filter(
            election_session=session,
            is_distributed=True,
            is_used=False,
            distributed_at__lt=cutoff
        ).count()

    tps_registered_voters = max(status_present + status_token_given + status_voted, distributed_tokens_count, used_tokens_count)
    integrity_ok = (used_tokens_count == total_votes_count)
    user_is_com = request.user.is_authenticated and (request.user.role in ['committee', 'admin'] or request.user.is_superuser)
    if session.status in ['published', 'closed'] or user_is_com:
        votes_sequence = list(AnonymousVote.objects.filter(election_session=session).order_by('created_at').values_list('candidate_id', flat=True))
    else:
        votes_sequence = []
    
    return JsonResponse({
        'status': 'success',
        'session_name': session.nama,
        'session_status': session.status,
        'total_dpt': total_dpt,
        'status_present': status_present,
        'status_token_given': status_token_given,
        'status_voted': status_voted,
        'tps_registered_voters': tps_registered_voters,
        'distributed_tokens_count': distributed_tokens_count,
        'used_tokens_count': used_tokens_count,
        'unused_tokens_count': unused_tokens_count,
        'expired_tokens_count': expired_tokens_count,
        'total_votes_count': total_votes_count,
        'integrity_ok': integrity_ok,
        'votes_sequence': votes_sequence,
        'animation_token': REPLAY_TRIGGER_TOKENS.get(session.id, "0")
    })


@login_required
@role_required(['committee', 'admin', 'token_officer'])
def api_present_voters(request):
    session = ElectionSession.get_active_session()
    if not session:
        return JsonResponse({
            'status': 'error',
            'message': 'No active session'
        }, status=404)
        
    present_voters = VoterProfile.objects.filter(
        election_session=session,
        status_pemilih='present'
    ).select_related('voter').order_by('presence_registered_at', 'id')
    
    voters_data = []
    for v in present_voters:
        voters_data.append({
            'id': v.id,
            'nama_lengkap': v.voter.nama_lengkap,
            'jenis_kelamin': v.voter.get_jenis_kelamin_display() if v.voter.jenis_kelamin else "-",
            'deskripsi': v.deskripsi or "-",
            'nomor_identitas': v.voter.nomor_identitas,
        })
        
    return JsonResponse({
        'status': 'success',
        'present_voters': voters_data
    })

