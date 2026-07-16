from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, CandidateProfile, VoterProfile, ElectionSession, VoteToken, AnonymousVote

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

@admin.register(CandidateProfile)
class CandidateProfileAdmin(admin.ModelAdmin):
    list_display = ('nomor_urut', 'nama_lengkap', 'email')
    search_fields = ('nomor_urut', 'nama_lengkap', 'email')
    ordering = ('nomor_urut',)

@admin.register(VoterProfile)
class VoterProfileAdmin(admin.ModelAdmin):
    list_display = ('nomor_identitas', 'nama_lengkap', 'email', 'status_pemilih', 'is_excluded')
    list_filter = ('status_pemilih', 'is_excluded')
    search_fields = ('nomor_identitas', 'nama_lengkap', 'email')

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
