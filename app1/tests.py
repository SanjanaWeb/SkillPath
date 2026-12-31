import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import signing
from django.core.cache import cache
from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (
    ApplicationHistoryEvent,
    AuditLog,
    JobApplication,
    JobPosting,
    Question,
    Topic,
    TopicResource,
    UserProfile,
    VerifiedSkill,
)
from .seed import ensure_seeded


class SkillPathIntegrationTests(TestCase):
    def setUp(self):
        ensure_seeded()

    def test_landing_and_public_pages(self):
        for name in ['landing', 'login', 'register']:
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, f'Failed on {name}')

    def test_health_check_reports_database_and_cache_status(self):
        local_cache = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
        with override_settings(CACHES=local_cache):
            response = self.client.get(reverse('health_check'))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {
                'status': 'ok',
                'database': 'ok',
                'cache': 'ok',
            })

            with patch('app1.views_auth.connection.ensure_connection', side_effect=DatabaseError):
                response = self.client.get(reverse('health_check'))
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()['database'], 'error')

            with patch('app1.views_auth.cache.get', side_effect=ConnectionError):
                response = self.client.get(reverse('health_check'))
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()['cache'], 'error')

    def test_candidate_profile_updates_details_notifications_and_password(self):
        password = 'Current-passphrase-785!'
        user = User.objects.create_user(
            username='profile-candidate@example.com',
            email='profile-candidate@example.com',
            password=password,
        )
        profile = UserProfile.objects.create(
            user=user,
            role='candidate',
            full_name='Profile Candidate',
            college='Original College',
            graduation_year='2027',
        )
        self.client.force_login(user)

        response = self.client.get(reverse('candidate_profile'))
        self.assertEqual(response.status_code, 200)
        profile.refresh_from_db()
        self.assertIsNotNone(profile.target_role_id)
        current_role_id = profile.target_role_id

        response = self.client.post(reverse('candidate_profile'), {
            'action': 'profile',
            'full_name': 'Updated Candidate',
            'college': 'Updated College',
            'graduation_year': '2028',
            'target_role': 'not-a-role-id',
        })
        self.assertRedirects(response, reverse('candidate_profile'))
        profile.refresh_from_db()
        self.assertEqual(profile.target_role_id, current_role_id)

        response = self.client.post(reverse('candidate_profile'), {
            'action': 'profile',
            'full_name': 'Updated Candidate',
            'college': 'Updated College',
            'branch': 'Computer Science',
            'graduation_year': '2028',
            'interests': 'Databases and backend systems',
            'target_role': str(profile.target_role_id),
        })
        self.assertRedirects(response, reverse('candidate_profile'))
        profile.refresh_from_db()
        self.assertEqual(profile.full_name, 'Updated Candidate')
        self.assertEqual(profile.branch, 'Computer Science')
        self.assertEqual(profile.interests, 'Databases and backend systems')

        self.client.post(reverse('candidate_profile'), {
            'action': 'notifications',
        })
        profile.refresh_from_db()
        self.assertFalse(profile.email_notifications)

        new_password = 'A-new-long-passphrase-with-unique-words-693!'
        response = self.client.post(reverse('candidate_profile'), {
            'action': 'password',
            'current_password': password,
            'new_password': new_password,
            'confirm_password': new_password,
        })
        self.assertRedirects(response, reverse('candidate_profile'))
        user.refresh_from_db()
        self.assertTrue(user.check_password(new_password))
        self.assertEqual(self.client.get(reverse('candidate_profile')).status_code, 200)

    def test_candidate_account_anonymization_preserves_applications(self):
        user = User.objects.create_user(
            username='delete-candidate@example.com',
            email='delete-candidate@example.com',
            password='Delete-account-passphrase-487!',
        )
        UserProfile.objects.create(
            user=user,
            role='candidate',
            full_name='Candidate to Delete',
            college='Private College',
        )
        job = JobPosting.objects.first()
        application = JobApplication.objects.create(candidate=user, job=job)
        history = ApplicationHistoryEvent.objects.create(
            application=application,
            title='Applied',
            detail='Application submitted',
        )
        user_id = user.pk
        self.client.force_login(user)

        response = self.client.post(reverse('candidate_profile'), {
            'action': 'delete',
            'current_password': 'Delete-account-passphrase-487!',
            'confirmation': 'DELETE',
        })
        self.assertRedirects(response, reverse('landing'))
        self.assertFalse(User.objects.filter(pk=user_id).exists())
        application.refresh_from_db()
        self.assertIsNone(application.candidate_id)
        self.assertTrue(ApplicationHistoryEvent.objects.filter(pk=history.pk).exists())

        employer = User.objects.get(username='rohan@finedgelabs.com')
        self.client.force_login(employer)
        response = self.client.get(reverse('applicants_list'))
        self.assertContains(response, 'Deleted candidate')

    def test_applicant_detail_renders_verified_skill_names(self):
        employer = User.objects.get(username='rohan@finedgelabs.com')
        job = JobPosting.objects.filter(posted_by=employer).first()
        topic = Topic.objects.first()
        candidate = User.objects.create_user(
            username='applicant-candidate@example.com',
            email='applicant-candidate@example.com',
            password='Applicant-passphrase-584!',
        )
        UserProfile.objects.create(
            user=candidate,
            role='candidate',
            full_name='Applicant Candidate',
        )
        skill_name = 'Verified SQL skill name'
        VerifiedSkill.objects.create(user=candidate, topic=topic, skill_name=skill_name)
        JobApplication.objects.create(candidate=candidate, job=job, match_score=100)
        self.client.force_login(employer)

        response = self.client.get(reverse('applicants_list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['first_row']['skills'], [skill_name])
        self.assertContains(response, f'data-skills="[&quot;{skill_name}&quot;]"')
        self.assertContains(response, f'>{skill_name}</span>')

    def test_pending_professional_can_switch_to_admin_demo(self):
        user = User.objects.create_user(
            username='pending-professional@example.com',
            email='pending-professional@example.com',
            password='Pending-professional-793!',
        )
        UserProfile.objects.create(
            user=user,
            role='professional',
            email_verified=True,
            full_name='Pending Professional',
            verification_status='pending',
        )
        self.client.force_login(user)

        response = self.client.get(reverse('professional_onboarding'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'action="{reverse("demo_login")}"')
        self.assertContains(response, 'name="demo_role" value="admin"')

    def test_professional_profile_updates_details_and_password(self):
        professional = User.objects.get(username='rohan@finedgelabs.com')
        self.client.force_login(professional)

        response = self.client.get(reverse('professional_profile'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'href="{reverse("professional_profile")}"')
        self.assertContains(response, 'Verification status is managed by the SkillPath admin team.')
        self.assertNotContains(response, 'name="verification_status"')

        response = self.client.post(reverse('professional_profile'), {
            'action': 'profile',
            'full_name': 'Rohan Updated',
            'job_title': 'Engineering Director',
            'company_name': 'FinEdge Updated',
            'company_website': 'https://example.com',
            'linkedin_url': 'https://www.linkedin.com/in/rohan-updated',
        })
        self.assertRedirects(response, reverse('professional_profile'))
        professional.profile.refresh_from_db()
        self.assertEqual(professional.profile.full_name, 'Rohan Updated')
        self.assertEqual(professional.profile.job_title, 'Engineering Director')
        self.assertEqual(professional.profile.company_name, 'FinEdge Updated')
        self.assertEqual(professional.profile.verification_status, 'approved')

        response = self.client.post(reverse('professional_profile'), {
            'action': 'password',
            'current_password': 'password123',
            'new_password': 'Fleet$Orbit-Quasar-618!Comet',
            'confirm_password': 'Fleet$Orbit-Quasar-618!Comet',
        })
        self.assertRedirects(response, reverse('professional_profile'))
        professional.refresh_from_db()
        self.assertTrue(professional.check_password('Fleet$Orbit-Quasar-618!Comet'))
        self.assertEqual(self.client.get(reverse('professional_profile')).status_code, 200)

    def test_pending_professional_can_view_profile(self):
        pending_professional = User.objects.get(username='vikram@cloudnest.io')
        self.client.force_login(pending_professional)

        response = self.client.get(reverse('professional_profile'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Pending Review')

    def test_sql_topic_uses_sql_resources(self):
        topic = Topic.objects.get(slug='sql-queries-joins-indexing')
        urls = set(topic.resources.values_list('url', flat=True))
        self.assertEqual(urls, {
            'https://www.postgresql.org/docs/current/tutorial.html',
            'https://www.w3schools.com/sql/',
            'https://sqlbolt.com/',
        })

    def test_register_onboarding_and_entry_test_flow(self):
        cache.clear()
        with patch('app1.views_auth.send_mail') as send_verification:
            resp = self.client.post(reverse('register'), {
                'email': 'newstudent@college.edu',
                'password': 'secret123',
                'confirm_password': 'secret123',
                'intent': 'candidate',
            })
        self.assertRedirects(resp, reverse('verify_email'))
        send_verification.assert_called_once()
        user = User.objects.get(username='newstudent@college.edu')
        self.assertFalse(user.profile.email_verified)
        token = signing.dumps(
            {'user_id': user.pk, 'email': user.email},
            salt='app1.email_verification',
        )
        resp = self.client.get(reverse('verify_email_token', kwargs={'token': token}))
        self.assertRedirects(resp, reverse('verify_email'))

        resp = self.client.post(reverse('verify_email'))
        self.assertRedirects(resp, reverse('role_selection'))

        resp = self.client.post(reverse('role_selection'), {'role': 'candidate'})
        self.assertRedirects(resp, reverse('candidate_onboarding'))

        resp = self.client.post(reverse('candidate_onboarding'), {
            'name': 'Riya Patel',
            'college': 'IIT Bombay',
            'year': '3rd Year',
        })
        self.assertRedirects(resp, reverse('entry_test'))

        # Submit Entry Test answering all questions correctly
        questions = Question.objects.filter(is_entry_test=True)
        payload = {f'q_{q.id}': q.correct_option for q in questions}
        resp = self.client.post(reverse('entry_test'), payload)
        self.assertRedirects(resp, reverse('roles_list'))

        user.profile.refresh_from_db()
        self.assertEqual(user.profile.entry_test_score, 100)

    def test_unverified_registration_cannot_log_in_and_offers_resend(self):
        cache.clear()
        with patch('app1.views_auth.send_mail') as send_verification:
            response = self.client.post(reverse('register'), {
                'email': 'unverified@example.com',
                'password': 'secret123',
                'confirm_password': 'secret123',
                'intent': 'professional',
            })
        self.assertRedirects(response, reverse('verify_email'))
        user = User.objects.get(username='unverified@example.com')
        self.assertFalse(user.profile.email_verified)

        response = self.client.post(reverse('login'), {
            'email': user.email,
            'password': 'secret123',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please verify your email before logging in.')
        self.assertContains(response, 'Resend verification email')
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        send_verification.assert_called_once()

        cache.delete(f'skillpath-email-verification-resend-{user.pk}')
        with patch('app1.views_auth.send_mail') as resend_verification:
            response = self.client.post(reverse('resend_verification_email'))
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response['Location'], reverse('verify_email'))
            self.assertContains(
                self.client.get(reverse('verify_email')),
                'A new verification link has been sent.',
            )
            response = self.client.post(reverse('resend_verification_email'))
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response['Location'], reverse('verify_email'))
            self.assertContains(
                self.client.get(reverse('verify_email')),
                'Please wait 60 seconds',
            )
            resend_verification.assert_called_once()

    def test_valid_email_token_verifies_account_and_allows_login(self):
        user = User.objects.create_user(
            username='verified-after-token@example.com',
            email='verified-after-token@example.com',
            password='secret123',
        )
        profile = UserProfile.objects.create(user=user, email_verified=False)
        token = signing.dumps(
            {'user_id': user.pk, 'email': user.email},
            salt='app1.email_verification',
        )

        response = self.client.get(reverse('verify_email_token', kwargs={'token': token}))
        self.assertRedirects(response, reverse('verify_email'))
        profile.refresh_from_db()
        self.assertTrue(profile.email_verified)

        response = self.client.post(reverse('login'), {
            'email': user.email,
            'password': 'secret123',
        })
        self.assertRedirects(response, reverse('role_selection'))
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_invalid_email_token_does_not_verify_account(self):
        user = User.objects.create_user(
            username='invalid-token@example.com',
            email='invalid-token@example.com',
            password='secret123',
        )
        profile = UserProfile.objects.create(user=user, email_verified=False)

        response = self.client.get(reverse('verify_email_token', kwargs={'token': 'invalid-token'}))

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'invalid or has expired', status_code=400)
        self.assertContains(response, 'Resend verification email', status_code=400)
        token = signing.dumps(
            {'user_id': user.pk, 'email': user.email},
            salt='app1.email_verification',
        )
        with patch('app1.views_auth.EMAIL_VERIFICATION_MAX_AGE', -1):
            expired_response = self.client.get(
                reverse('verify_email_token', kwargs={'token': token})
            )
        self.assertEqual(expired_response.status_code, 400)
        profile.refresh_from_db()
        self.assertFalse(profile.email_verified)

    def test_public_resend_cannot_authenticate_verified_account(self):
        user = User.objects.create_user(
            username='already-verified@example.com',
            email='already-verified@example.com',
            password='secret123',
        )
        UserProfile.objects.create(user=user, email_verified=True)

        response = self.client.post(reverse('resend_verification_email'), {
            'email': user.email,
        })
        self.assertEqual(response.status_code, 302)
        response = self.client.post(reverse('verify_email'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please register or log in to continue.')
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_continue_does_not_verify_account(self):
        user = User.objects.create_user(
            username='continue-without-token@example.com',
            email='continue-without-token@example.com',
            password='secret123',
        )
        profile = UserProfile.objects.create(user=user, email_verified=False)
        self.client.force_login(user)

        response = self.client.post(reverse('verify_email'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'not verified yet')
        profile.refresh_from_db()
        self.assertFalse(profile.email_verified)

    def test_candidate_portal_and_assessment_updates_job_match(self):
        self.client.post(reverse('demo_login'), {'demo_role': 'candidate'})
        for url in [
            reverse('candidate_dashboard'),
            reverse('entry_test'),
            reverse('roles_list'),
            reverse('roadmap'),
            reverse('jobs_list'),
            reverse('my_applications'),
            reverse('phase2_page', kwargs={'page': 'certificates'}),
            reverse('phase2_page', kwargs={'page': 'leaderboard'}),
            reverse('phase2_page', kwargs={'page': 'practice-tasks'}),
            reverse('phase2_page', kwargs={'page': 'interview-log'}),
            reverse('phase2_page', kwargs={'page': 'public-profile'}),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Candidate page {url} returned {resp.status_code}')

        # Toggle a resource via API
        topic = Topic.objects.get(slug='rest-apis-django-fastapi')
        res = topic.resources.first()
        api_resp = self.client.post(
            reverse('toggle_resource', kwargs={'resource_id': res.id}),
            data=json.dumps({'completed': True}),
            content_type='application/json',
        )
        self.assertEqual(api_resp.status_code, 200)
        self.assertTrue(api_resp.json()['ok'])

        # Pass REST APIs assessment -> unlocks VerifiedSkill
        qs = topic.questions.all()
        ans = {f'q_{q.id}': q.correct_option for q in qs}
        resp = self.client.post(reverse('topic_assessment', kwargs={'slug': topic.slug}), ans)
        self.assertEqual(resp.status_code, 302)

        ananya = User.objects.get(username='ananya@skillpath.dev')
        self.assertTrue(VerifiedSkill.objects.filter(user=ananya, topic=topic).exists())

        # Apply to Django Backend Intern (now Ready to Apply!)
        cloudnest_job = JobPosting.objects.get(title='Django Backend Intern')
        resp = self.client.post(reverse('job_detail', kwargs={'job_id': cloudnest_job.id}))
        self.assertRedirects(resp, reverse('my_applications'))
        self.assertTrue(JobApplication.objects.filter(job=cloudnest_job, candidate=ananya).exists())

    def test_employer_and_admin_workflows(self):
        # Employer posts a new job
        self.client.post(reverse('demo_login'), {'demo_role': 'professional'})
        self.assertEqual(self.client.get(reverse('professional_dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('my_postings')).status_code, 200)
        self.assertEqual(self.client.get(reverse('applicants_list')).status_code, 200)

        resp = self.client.post(reverse('post_job_new'), {
            'action': 'submit',
            'title': 'Senior FastAPI Intern',
            'opportunity_type': 'internship',
            'location': 'Remote',
            'work_mode': 'remote',
            'openings': '2',
            'compensation': '₹30,000 / month',
            'deadline': '2027-02-01',
            'mandatory_skills': 'Python Data Structures & OOP, REST APIs with Django & FastAPI',
            'preferred_skills': 'Git Workflows & Linux CLI',
            'description': 'Build async FastAPI endpoints.',
            'no_fee_declared': 'on',
        })
        self.assertRedirects(resp, reverse('my_postings'))
        new_job = JobPosting.objects.get(title='Senior FastAPI Intern')
        self.assertEqual(new_job.status, 'pending')

        # Admin logs in, approves the pending job and a pending professional
        self.client.get(reverse('logout'))
        self.client.post(reverse('demo_login'), {'demo_role': 'admin'})
        self.assertEqual(self.client.get(reverse('admin_dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('verify_professionals')).status_code, 200)
        self.assertEqual(self.client.get(reverse('manage_postings')).status_code, 200)

        resp = self.client.post(reverse('manage_postings'), {
            'action': 'approve',
            'job_id': new_job.id,
        })
        self.assertRedirects(resp, reverse('manage_postings'))
        new_job.refresh_from_db()
        self.assertEqual(new_job.status, 'published')

        pending_prof = UserProfile.objects.filter(role='professional', verification_status='pending').first()
        resp = self.client.post(reverse('verify_professionals'), {
            'profile_id': pending_prof.id,
            'decision': 'approve',
            'approve_hiring': 'on',
            'approve_tasks': 'on',
        })
        self.assertRedirects(resp, reverse('verify_professionals'))
        pending_prof.refresh_from_db()
        self.assertEqual(pending_prof.verification_status, 'approved')
        self.assertTrue(pending_prof.can_hire)
        self.assertTrue(AuditLog.objects.filter(action__icontains=pending_prof.company_name).exists())
