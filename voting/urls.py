from django.urls import path
from . import views

urlpatterns = [
    # General / Portals
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    
    # Self-Registration (Redirect to home with error)
    path('register/voter/', views.register_voter, name='register_voter'),
    path('register/candidate/', views.register_candidate, name='register_candidate'),
    
    # Self-Profile Management (Permission Denied)
    path('profile/voter/', views.profile_voter, name='profile_voter'),
    path('profile/candidate/', views.profile_candidate, name='profile_candidate'),
    
    # Election Session Lifecycle Control
    path('committee/session/create/', views.create_session, name='create_session'),
    path('committee/session/status/', views.change_session_status, name='change_session_status'),
    path('committee/session/generate-tokens/', views.generate_mass_tokens, name='generate_mass_tokens'),
    path('committee/session/print-tokens/', views.print_all_tokens, name='print_all_tokens'),
    path('committee/session/trigger-replay/', views.trigger_replay, name='trigger_replay'),
    
    # Committee Dashboard & Actions
    path('committee/', views.committee_dashboard, name='committee_dashboard'),
    path('committee/presence/<int:voter_id>/verify/', views.committee_verify_presence, name='committee_verify_presence'),
    path('committee/presence/<int:voter_id>/mark/', views.mark_present, name='mark_present'),
    path('committee/token/<int:voter_id>/distribute/', views.distribute_token, name='distribute_token'),
    path('committee/token/<int:token_id>/view/', views.view_single_token, name='view_single_token'),
    path('committee/token/<int:token_id>/cancel-distribution/', views.cancel_token_distribution, name='cancel_token_distribution'),
    path('committee/voter/<int:voter_id>/deregister/', views.deregister_voter, name='deregister_voter'),
    path('committee/voter/<int:voter_id>/reset/', views.reset_voter_status, name='reset_voter_status'),
    path('committee/voter/<int:voter_id>/super-deregister/', views.super_admin_deregister_voter, name='super_admin_deregister'),
    path('committee/voter/<int:voter_id>/toggle-exclude/', views.toggle_exclude_voter, name='toggle_exclude_voter'),
    path('committee/session/reset/', views.reset_voting_session, name='reset_voting_session'),
    path('committee/publish/', views.publish_results, name='publish_results'),
    path('committee/register-voter/', views.committee_register_voter, name='committee_register_voter'),
    path('committee/register-candidate/', views.committee_register_candidate, name='committee_register_candidate'),
    
    # Digital Voting Booth (Bilik Suara)
    path('booth/', views.voting_booth, name='voting_booth'),
    path('booth/select/', views.booth_select_candidate, name='booth_select_candidate'),
    path('booth/vote/', views.booth_vote, name='booth_vote'),
    
    # Election Results
    path('results/', views.results_view, name='results_view'),
    path('api/integrity-stats/', views.api_integrity_stats, name='api_integrity_stats'),
    path('api/present-voters/', views.api_present_voters, name='api_present_voters'),
]
