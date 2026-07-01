from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, CandidateProfile, VoterProfile, SystemConfig, VoteToken, AnonymousVote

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
    list_display = ('nomor_urut', 'get_name', 'get_email')
    search_fields = ('user__username', 'user__nama_lengkap', 'user__email')
    ordering = ('nomor_urut',)

    def get_name(self, obj):
        return obj.user.nama_lengkap or obj.user.username
    get_name.short_description = 'Nama Kandidat'

    def get_email(self, obj):
        return obj.user.email
    get_email.short_description = 'Email'

@admin.register(VoterProfile)
class VoterProfileAdmin(admin.ModelAdmin):
    list_display = ('nomor_identitas', 'get_name', 'status_pemilih')
    list_filter = ('status_pemilih',)
    search_fields = ('nomor_identitas', 'user__username', 'user__nama_lengkap')

    def get_name(self, obj):
        return obj.user.nama_lengkap or obj.user.username
    get_name.short_description = 'Nama Pemilih'

@admin.register(SystemConfig)
class SystemConfigAdmin(admin.ModelAdmin):
    list_display = ('id', 'candidate_reg_start', 'candidate_reg_end', 'voter_reg_start', 'voter_reg_end', 'token_expiry_minutes', 'is_published')
    
    # Restrict deletion of configuration to prevent system malfunction
    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(VoteToken)
class VoteTokenAdmin(admin.ModelAdmin):
    list_display = ('code', 'voter', 'created_at', 'expires_at', 'is_used', 'is_valid')
    list_filter = ('is_used',)
    search_fields = ('code', 'voter__nomor_identitas', 'voter__user__username')
    readonly_fields = ('code', 'voter', 'created_at', 'expires_at')

@admin.register(AnonymousVote)
class AnonymousVoteAdmin(admin.ModelAdmin):
    list_display = ('candidate', 'created_at')
    readonly_fields = ('candidate', 'created_at')

    # Read-only model to prevent tampering with votes
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
