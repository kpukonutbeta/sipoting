from django.urls import path
from . import views

urlpatterns = [
    # General / Portals
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    
    # Self-Registration
    path('register/voter/', views.register_voter, name='register_voter'),
    path('register/candidate/', views.register_candidate, name='register_candidate'),
    
    # Self-Profile Management
    path('profile/voter/', views.profile_voter, name='profile_voter'),
    path('profile/candidate/', views.profile_candidate, name='profile_candidate'),
    
    # Committee Dashboard & Actions
    path('committee/', views.committee_dashboard, name='committee_dashboard'),
    path('committee/presence/<int:voter_id>/mark/', views.mark_present, name='mark_present'),
    path('committee/token/<int:voter_id>/generate/', views.generate_token, name='generate_token'),
    path('committee/voter/<int:voter_id>/deregister/', views.deregister_voter, name='deregister_voter'),
    path('committee/voter/<int:voter_id>/reset/', views.reset_voter_status, name='reset_voter_status'),
    path('committee/publish/', views.publish_results, name='publish_results'),
    path('committee/register-voter/', views.committee_register_voter, name='committee_register_voter'),
    path('committee/register-candidate/', views.committee_register_candidate, name='committee_register_candidate'),
    
    # Digital Voting Booth (Bilik Suara)
    path('booth/', views.voting_booth, name='voting_booth'),
    path('booth/select/', views.booth_select_candidate, name='booth_select_candidate'),
    path('booth/vote/', views.booth_vote, name='booth_vote'),
    
    # Election Results
    path('results/', views.results_view, name='results_view'),
]
