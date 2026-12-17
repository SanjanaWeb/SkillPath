import json
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import (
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

    def test_register_onboarding_and_entry_test_flow(self):
        resp = self.client.post(reverse('register'), {
            'email': 'newstudent@college.edu',
            'password': 'secret123',
            'confirm_password': 'secret123',
            'intent': 'candidate',
        })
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

        user = User.objects.get(username='newstudent@college.edu')
        self.assertEqual(user.profile.entry_test_score, 100)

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
