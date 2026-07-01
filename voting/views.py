import secrets
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from datetime import timedelta
from django.db import transaction
from django.db.models import Count
from django.contrib import messages
from django.http import JsonResponse

from .models import CustomUser, CandidateProfile, VoterProfile, SystemConfig, VoteToken, AnonymousVote
from .forms import (
    VoterRegistrationForm, CandidateRegistrationForm,
    VoterProfileForm, CandidateProfileForm,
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
    config = SystemConfig.get_config()
    candidates = CandidateProfile.objects.all()
    
    # Calculate stats for home page
    context = {
        'config': config,
        'candidates_count': candidates.count(),
        'voters_count': VoterProfile.objects.count(),
        'is_candidate_reg_open': config.is_candidate_reg_open(),
        'is_voter_reg_open': config.is_voter_reg_open(),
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
    if user.is_superuser or user.role == 'admin':
        return redirect('committee_dashboard')  # Admin defaults to committee view
    elif user.role == 'committee':
        return redirect('committee_dashboard')
    elif user.role == 'candidate':
        return redirect('profile_candidate')
    elif user.role == 'voter':
        return redirect('profile_voter')
    return redirect('home')


# SELF-REGISTRATION VIEWS

def register_voter(request):
    config = SystemConfig.get_config()
    if not config.is_voter_reg_open():
        messages.error(request, "Pendaftaran Pemilih sudah ditutup atau belum dimulai.")
        return redirect('home')

    if request.method == 'POST':
        form = VoterRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Registrasi pemilih berhasil! Silakan lengkapi data Anda.")
            return redirect('profile_voter')
    else:
        form = VoterRegistrationForm()
    return render(request, 'voting/register_voter.html', {'form': form})


def register_candidate(request):
    config = SystemConfig.get_config()
    if not config.is_candidate_reg_open():
        messages.error(request, "Pendaftaran Kandidat sudah ditutup atau belum dimulai.")
        return redirect('home')

    if request.method == 'POST':
        form = CandidateRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Registrasi kandidat berhasil! Lengkapi profil Anda.")
            return redirect('profile_candidate')
    else:
        form = CandidateRegistrationForm()
    return render(request, 'voting/register_candidate.html', {'form': form})


# PROFILE VIEWS (SELF-MANAGEMENT)

@login_required
@role_required(['voter'])
def profile_voter(request):
    profile = get_object_or_404(VoterProfile, user=request.user)
    if request.method == 'POST':
        form = VoterProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil pemilih berhasil diperbarui.")
            return redirect('profile_voter')
    else:
        form = VoterProfileForm(instance=profile)
    return render(request, 'voting/profile_voter.html', {'form': form, 'profile': profile})


@login_required
@role_required(['candidate'])
def profile_candidate(request):
    profile = get_object_or_404(CandidateProfile, user=request.user)
    if request.method == 'POST':
        form = CandidateProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil kandidat berhasil diperbarui.")
            return redirect('profile_candidate')
    else:
        form = CandidateProfileForm(instance=profile)
    return render(request, 'voting/profile_candidate.html', {'form': form, 'profile': profile})


# COMMITTEE DASHBOARD VIEWS

@login_required
@role_required(['committee', 'admin'])
def committee_dashboard(request):
    # Active tab state
    active_tab = request.GET.get('tab', 'presence')
    
    # 1. Presence management: voters search & mark present
    voter_query = request.GET.get('voter_search', '')
    if voter_query:
        voters_list = VoterProfile.objects.filter(
            nomor_identitas__icontains=voter_query
        ) | VoterProfile.objects.filter(
            user__nama_lengkap__icontains=voter_query
        ) | VoterProfile.objects.filter(
            user__username__icontains=voter_query
        )
    else:
        voters_list = VoterProfile.objects.all()

    # 2. Token Generator tab: list of voters marked as 'present'
    present_voters = VoterProfile.objects.filter(status_pemilih='present')

    # 3. Integrity Monitoring Stats
    tps_registered_voters = VoterProfile.objects.filter(status_pemilih__in=['present', 'token_given', 'voted']).count()
    used_tokens_count = VoteToken.objects.filter(is_used=True).count()
    total_votes_count = AnonymousVote.objects.count()
    
    integrity_ok = (tps_registered_voters == used_tokens_count == total_votes_count)
    
    voters_status_counts = VoterProfile.objects.values('status_pemilih').annotate(count=Count('status_pemilih'))
    status_summary = {item['status_pemilih']: item['count'] for item in voters_status_counts}

    # 4. Results & Publish
    config = SystemConfig.get_config()
    candidates = CandidateProfile.objects.all().annotate(vote_count=Count('votes'))
    total_valid_votes = sum(c.vote_count for c in candidates)
    
    # Find winning candidate
    winner = None
    if total_valid_votes > 0:
        winner = max(candidates, key=lambda c: c.vote_count)

    context = {
        'active_tab': active_tab,
        'voters_list': voters_list,
        'voter_query': voter_query,
        'present_voters': present_voters,
        'tps_registered_voters': tps_registered_voters,
        'used_tokens_count': used_tokens_count,
        'total_votes_count': total_votes_count,
        'integrity_ok': integrity_ok,
        'status_summary': status_summary,
        'config': config,
        'candidates': candidates,
        'total_valid_votes': total_valid_votes,
        'winner': winner,
    }
    return render(request, 'voting/committee_dashboard.html', context)


# COMMITTEE ACTIONS

@login_required
@role_required(['committee', 'admin'])
def mark_present(request, voter_id):
    voter = get_object_or_404(VoterProfile, id=voter_id)
    if voter.status_pemilih == 'registered':
        voter.status_pemilih = 'present'
        voter.save()
        messages.success(request, f"Pemilih {voter.user.nama_lengkap or voter.user.username} ditandai hadir di TPS.")
    else:
        messages.warning(request, f"Status pemilih ini sudah {voter.get_status_pemilih_display()}.")
    return redirect('/committee/?tab=presence')


@login_required
@role_required(['committee', 'admin'])
def generate_token(request, voter_id):
    voter = get_object_or_404(VoterProfile, id=voter_id)
    if voter.status_pemilih != 'present':
        messages.error(request, "Token hanya dapat dibuat untuk pemilih yang berstatus Hadir di TPS.")
        return redirect('/committee/?tab=token')

    config = SystemConfig.get_config()
    
    # Generate random secure code
    token_code = secrets.token_hex(4).upper() # 8 characters
    expires_at = timezone.now() + timedelta(minutes=config.token_expiry_minutes)

    with transaction.atomic():
        # Expire any previous unused tokens for this voter
        VoteToken.objects.filter(voter=voter, is_used=False).update(is_used=True)
        
        token = VoteToken.objects.create(
            code=token_code,
            voter=voter,
            expires_at=expires_at
        )
        
        voter.status_pemilih = 'token_given'
        voter.save()

    # Pass the generated token code in context to display
    context = {
        'token': token,
        'config': config,
        'voter': voter,
    }
    return render(request, 'voting/token_display.html', context)


@login_required
@role_required(['committee', 'admin'])
def deregister_voter(request, voter_id):
    voter = get_object_or_404(VoterProfile, id=voter_id)
    if voter.status_pemilih == 'token_given':
        # Mark voter as completed manually (usually done automatically by booth)
        # Find their active token and mark it used (expired)
        VoteToken.objects.filter(voter=voter, is_used=False).update(is_used=True)
        voter.status_pemilih = 'voted'
        voter.save()
        messages.success(request, f"Pemilih {voter.user.nama_lengkap} berhasil dide-registrasi (ditandai Selesai).")
    elif voter.status_pemilih == 'voted':
        messages.info(request, f"Pemilih {voter.user.nama_lengkap} sudah berstatus Selesai Memilih.")
    else:
        messages.error(request, "Pemilih belum menerima token.")
    return redirect('/committee/?tab=monitor')


@login_required
@role_required(['committee', 'admin'])
def reset_voter_status(request, voter_id):
    """Resets voter to registered if their token expired or they need a redo (only if they haven't voted)."""
    voter = get_object_or_404(VoterProfile, id=voter_id)
    if voter.status_pemilih in ['present', 'token_given']:
        with transaction.atomic():
            VoteToken.objects.filter(voter=voter, is_used=False).update(is_used=True)
            voter.status_pemilih = 'registered'
            voter.save()
        messages.success(request, f"Status kehadiran dan token {voter.user.nama_lengkap} berhasil direset.")
    else:
        messages.error(request, "Tidak bisa mereset pemilih yang sudah selesai memilih.")
    return redirect('/committee/?tab=monitor')


@login_required
@role_required(['committee', 'admin'])
def publish_results(request):
    if request.method == 'POST':
        config = SystemConfig.get_config()
        config.is_published = True
        config.save()
        messages.success(request, "Hasil Pemilu telah berhasil dipublikasikan untuk umum.")
    return redirect('/committee/?tab=results')


# COMMITTEE REGISTRATION ACTIONS (ADD NEW)

@login_required
@role_required(['committee', 'admin'])
def committee_register_voter(request):
    if request.method == 'POST':
        form = CommitteeVoterRegisterForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Pemilih baru berhasil ditambahkan oleh panitia.")
            return redirect('/committee/?tab=presence')
    else:
        form = CommitteeVoterRegisterForm(initial={'password': 'pemilih123'})
    return render(request, 'voting/committee_register_voter.html', {'form': form})


@login_required
@role_required(['committee', 'admin'])
def committee_register_candidate(request):
    if request.method == 'POST':
        form = CommitteeCandidateRegisterForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Kandidat baru berhasil ditambahkan oleh panitia.")
            return redirect('/committee/?tab=results')
    else:
        form = CommitteeCandidateRegisterForm(initial={'password': 'kandidat123'})
    return render(request, 'voting/committee_register_candidate.html', {'form': form})


# DIGITAL VOTING BOOTH (PEMUNGUTAN SUARA)

def voting_booth(request):
    # Clear any leftover booth session state if accessing the token input page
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
                messages.error(request, "Token sudah digunakan atau telah kedaluwarsa.")
        except VoteToken.DoesNotExist:
            messages.error(request, "Kode Token tidak terdaftar di database.")
            
    return render(request, 'voting/voting_booth.html')


def booth_select_candidate(request):
    token_code = request.session.get('voting_token')
    if not token_code:
        messages.error(request, "Silakan masukkan token terlebih dahulu di bilik suara.")
        return redirect('voting_booth')
        
    try:
        token = VoteToken.objects.get(code=token_code)
        if not token.is_valid():
            del request.session['voting_token']
            messages.error(request, "Token sudah kedaluwarsa atau telah digunakan.")
            return redirect('voting_booth')
    except VoteToken.DoesNotExist:
        del request.session['voting_token']
        messages.error(request, "Token tidak valid.")
        return redirect('voting_booth')

    candidates = CandidateProfile.objects.all()
    context = {
        'candidates': candidates,
        'token': token,
    }
    return render(request, 'voting/booth_select_candidate.html', context)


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
        # Lock token row to prevent double submission
        token = VoteToken.objects.select_for_update().get(code=token_code)
        if not token.is_valid():
            del request.session['voting_token']
            messages.error(request, "Token sudah kedaluwarsa atau telah digunakan.")
            return redirect('voting_booth')

        # 1. Anonymously record the vote (Strict decoupling from Voter or Token ID)
        AnonymousVote.objects.create(candidate=candidate)
        
        # 2. Invalidate the token
        token.is_used = True
        token.save()
        
        # 3. Update voter status to completed
        voter = token.voter
        voter.status_pemilih = 'voted'
        voter.save()
        
        # Clear token session
        del request.session['voting_token']

    return render(request, 'voting/vote_success.html', {'candidate': candidate})


# PUBLIC ELECTION RESULTS

def results_view(request):
    config = SystemConfig.get_config()
    
    # Restrict to public only if published. Committee can always see.
    user_is_com = request.user.is_authenticated and (request.user.role in ['committee', 'admin'] or request.user.is_superuser)
    
    if not config.is_published and not user_is_com:
        messages.warning(request, "Hasil pemungutan suara belum dipublikasikan oleh Panitia.")
        return redirect('home')

    candidates = CandidateProfile.objects.all().annotate(vote_count=Count('votes'))
    total_valid_votes = sum(c.vote_count for c in candidates)
    
    winner = None
    if total_valid_votes > 0:
        winner = max(candidates, key=lambda c: c.vote_count)

    # Format data for chart
    chart_labels = [f"No. {c.nomor_urut} - {c.user.nama_lengkap or c.user.username}" for c in candidates]
    chart_votes = [c.vote_count for c in candidates]

    context = {
        'config': config,
        'candidates': candidates,
        'total_valid_votes': total_valid_votes,
        'winner': winner,
        'chart_labels': chart_labels,
        'chart_votes': chart_votes,
        'is_committee_viewer': user_is_com
    }
    return render(request, 'voting/results.html', context)
