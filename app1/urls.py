from django.urls import path

from . import views_auth, views_candidate, views_portal

urlpatterns = [
    # Public & Auth
    path('health/', views_auth.health_check, name='health_check'),
    path('', views_auth.landing, name='landing'),
    path('workspace/', views_auth.workspace_home, name='workspace_home'),
    path('login/', views_auth.login_view, name='login'),
    path('demo-login/', views_auth.demo_login_view, name='demo_login'),
    path('register/', views_auth.register_view, name='register'),
    path('logout/', views_auth.logout_view, name='logout'),
    path('verify-email/', views_auth.verify_email_view, name='verify_email'),
    path('verify-email/<str:token>/', views_auth.verify_email_token_view, name='verify_email_token'),
    path('resend-verification-email/', views_auth.resend_verification_email_view, name='resend_verification_email'),
    path('role-selection/', views_auth.role_selection_view, name='role_selection'),
    path('onboarding/candidate/', views_auth.candidate_onboarding_view, name='candidate_onboarding'),
    path('onboarding/professional/', views_auth.professional_onboarding_view, name='professional_onboarding'),

    # Candidate Workspace
    path('candidate/dashboard/', views_candidate.candidate_dashboard, name='candidate_dashboard'),
    path('candidate/profile/', views_candidate.candidate_profile, name='candidate_profile'),
    path('candidate/entry-test/', views_candidate.entry_test, name='entry_test'),
    path('candidate/roles/', views_candidate.roles_list, name='roles_list'),
    path('candidate/roadmap/', views_candidate.roadmap_view, name='roadmap'),
    path('candidate/topic/<slug:slug>/', views_candidate.topic_page, name='topic_page'),
    path('candidate/assessment/<slug:slug>/', views_candidate.topic_assessment, name='topic_assessment'),
    path('candidate/assessment/<slug:slug>/result/', views_candidate.assessment_result, name='assessment_result_latest'),
    path('candidate/assessment/<slug:slug>/result/<int:attempt_id>/', views_candidate.assessment_result, name='assessment_result'),
    path('candidate/jobs/', views_candidate.jobs_list, name='jobs_list'),
    path('candidate/jobs/<int:job_id>/', views_candidate.job_detail, name='job_detail'),
    path('candidate/applications/', views_candidate.my_applications, name='my_applications'),
    path('candidate/applications/<int:app_id>/withdraw/', views_candidate.withdraw_application, name='withdraw_application'),
    path('candidate/preview/<slug:page>/', views_candidate.phase2_page, name='phase2_page'),

    # Candidate Interactive APIs
    path('api/resources/<int:resource_id>/toggle/', views_candidate.toggle_resource, name='toggle_resource'),
    path('api/resources/<int:resource_id>/report/', views_candidate.report_broken_resource, name='report_broken_resource'),
    path('api/applications/<int:app_id>/external-status/', views_candidate.update_external_application_status, name='update_external_status'),

    # Professional (Employer) Workspace
    path('employer/profile/', views_portal.professional_profile, name='professional_profile'),
    path('employer/dashboard/', views_portal.professional_dashboard, name='professional_dashboard'),
    path('employer/postings/', views_portal.my_postings, name='my_postings'),
    path('employer/postings/new/', views_portal.post_job_form, name='post_job_new'),
    path('employer/postings/<int:job_id>/edit/', views_portal.post_job_form, name='post_job_edit'),
    path('employer/postings/<int:job_id>/close/', views_portal.close_posting, name='close_posting'),
    path('employer/postings/<int:job_id>/delete/', views_portal.delete_posting, name='delete_posting'),
    path('employer/applicants/', views_portal.applicants_list, name='applicants_list'),
    path('employer/postings/<int:job_id>/applicants/', views_portal.applicants_list, name='job_applicants'),

    # Admin Portal
    path('admin-portal/dashboard/', views_portal.admin_dashboard, name='admin_dashboard'),
    path('admin-portal/verify-professionals/', views_portal.verify_professionals, name='verify_professionals'),
    path('admin-portal/manage-postings/', views_portal.manage_postings, name='manage_postings'),
]
