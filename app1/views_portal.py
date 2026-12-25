import json
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from .models import (
    ApplicationHistoryEvent,
    AuditLog,
    JobApplication,
    JobPosting,
    TargetRole,
    Topic,
    UserProfile,
    VerifiedSkill,
)
from .seed import ensure_seeded


def _require_professional(request):
    ensure_seeded()
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role == 'candidate':
        return None, redirect('candidate_dashboard')
    if profile.role == 'admin':
        return None, redirect('admin_dashboard')
    if profile.role != 'professional':
        return None, redirect('role_selection')
    if profile.verification_status != 'approved' or not profile.can_hire:
        return None, redirect('professional_onboarding')
    return profile, None


def _require_admin(request):
    ensure_seeded()
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role != 'admin' and not request.user.is_superuser:
        return None, redirect('workspace_home')
    return profile, None


# --- Professional (Employer) Views ---

@login_required
def professional_profile(request):
    ensure_seeded()
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role == 'candidate':
        return redirect('candidate_dashboard')
    if profile.role == 'admin':
        return redirect('admin_dashboard')
    if profile.role != 'professional':
        return redirect('role_selection')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'profile':
            full_name = (request.POST.get('full_name') or '').strip()
            job_title = (request.POST.get('job_title') or '').strip()
            company_name = (request.POST.get('company_name') or '').strip()
            company_website = (request.POST.get('company_website') or '').strip()
            linkedin_url = (request.POST.get('linkedin_url') or '').strip()

            if not full_name or not company_name:
                messages.error(request, 'Full name and company name are required.')
                return redirect('professional_profile')

            for label, value, max_length in (
                ('Full name', full_name, 120),
                ('Job title', job_title, 160),
                ('Company name', company_name, 160),
                ('Company website', company_website, 255),
                ('LinkedIn/profile URL', linkedin_url, 255),
            ):
                if len(value) > max_length:
                    messages.error(request, f'{label} must be {max_length} characters or fewer.')
                    return redirect('professional_profile')

            validate_url = URLValidator(schemes=['http', 'https'])
            for label, value in (
                ('Company website', company_website),
                ('LinkedIn/profile URL', linkedin_url),
            ):
                if value:
                    try:
                        validate_url(value)
                    except ValidationError:
                        messages.error(request, f'{label} must be a valid HTTP or HTTPS URL.')
                        return redirect('professional_profile')

            profile.full_name = full_name
            profile.job_title = job_title
            profile.company_name = company_name
            profile.company_website = company_website
            profile.linkedin_url = linkedin_url
            profile.save()
            messages.success(request, 'Your professional profile has been updated.')
            return redirect('professional_profile')

        if action == 'password':
            current_password = request.POST.get('current_password') or ''
            new_password = request.POST.get('new_password') or ''
            confirm_password = request.POST.get('confirm_password') or ''
            if not request.user.check_password(current_password):
                messages.error(request, 'Your current password is incorrect.')
            elif new_password != confirm_password:
                messages.error(request, 'The new passwords do not match.')
            else:
                try:
                    validate_password(new_password, user=request.user)
                except ValidationError as exc:
                    messages.error(request, ' '.join(exc.messages))
                else:
                    request.user.set_password(new_password)
                    request.user.save(update_fields=['password'])
                    update_session_auth_hash(request, request.user)
                    messages.success(request, 'Your password has been changed.')
            return redirect('professional_profile')

        messages.error(request, 'Choose a valid profile action.')
        return redirect('professional_profile')

    return render(request, 'employer/profile_settings.html', {
        'workspace_role': 'professional',
        'active_nav': 'profile',
        'profile': profile,
    })


@login_required
def professional_dashboard(request):
    profile, redir = _require_professional(request)
    if redir:
        return redir

    postings = JobPosting.objects.filter(posted_by=request.user).annotate(app_count=Count('applications'))
    published_count = postings.filter(status='published').count()
    pending_count = postings.filter(status='pending').count()
    active_postings = postings.filter(status='published')[:5]

    apps = JobApplication.objects.filter(job__posted_by=request.user)
    total_applicants = apps.count()
    ready_applicants = apps.filter(match_score__gte=80).count()
    shortlisted_count = apps.filter(status='shortlisted').count()
    waiting_action = apps.filter(status='applied').count()
    interviews_count = apps.filter(status='interview').count()
    next_interview = apps.filter(status='interview', interview_date__isnull=False).order_by('interview_date').first()

    return render(request, 'employer/dashboard.html', {
        'workspace_role': 'professional',
        'active_nav': 'dashboard',
        'profile': profile,
        'published_count': published_count,
        'pending_count': pending_count,
        'total_applicants': total_applicants,
        'ready_applicants': ready_applicants,
        'shortlisted_count': shortlisted_count,
        'waiting_action': waiting_action,
        'interviews_count': interviews_count,
        'next_interview': next_interview,
        'active_postings': active_postings,
    })


@login_required
def my_postings(request):
    profile, redir = _require_professional(request)
    if redir:
        return redir

    postings = list(JobPosting.objects.filter(posted_by=request.user).annotate(app_count=Count('applications')))
    counts = {
        'all': len(postings),
        'published': sum(1 for p in postings if p.status == 'published'),
        'pending': sum(1 for p in postings if p.status == 'pending'),
        'draft': sum(1 for p in postings if p.status == 'draft'),
        'closed': sum(1 for p in postings if p.status == 'closed'),
    }

    return render(request, 'employer/my_postings.html', {
        'workspace_role': 'professional',
        'active_nav': 'postings',
        'profile': profile,
        'postings': postings,
        'counts': counts,
    })


@login_required
def post_job_form(request, job_id=None):
    profile, redir = _require_professional(request)
    if redir:
        return redir

    job = get_object_or_404(JobPosting, id=job_id, posted_by=request.user) if job_id else None
    error_message = ''

    if request.method == 'POST':
        action = request.POST.get('action', 'submit')
        title = (request.POST.get('title') or '').strip()
        opp_type = request.POST.get('opportunity_type', 'job')
        location = (request.POST.get('location') or '').strip() or 'Remote'
        work_mode = request.POST.get('work_mode', 'hybrid')
        openings = max(1, int(request.POST.get('openings') or 1))
        compensation = (request.POST.get('compensation') or '').strip()
        deadline = parse_date(request.POST.get('deadline') or '')
        mandatory_raw = (request.POST.get('mandatory_skills') or '').strip()
        preferred_raw = (request.POST.get('preferred_skills') or '').strip()
        description = (request.POST.get('description') or '').strip()
        no_fee = bool(request.POST.get('no_fee_declared'))

        mandatory_skills = [s.strip() for s in mandatory_raw.split(',') if s.strip()]
        preferred_skills = [s.strip() for s in preferred_raw.split(',') if s.strip()]

        if not title or not mandatory_skills or not description:
            error_message = 'Please provide a job title, at least one mandatory skill, and a role description.'
        elif action != 'draft' and not no_fee:
            error_message = 'You must confirm the No-Fee Declaration before submitting for approval.'
        else:
            status = 'draft' if action == 'draft' else 'pending'
            if job is None:
                job = JobPosting.objects.create(
                    posted_by=request.user,
                    title=title,
                    company_name=profile.company_name or 'SkillPath Partner',
                    opportunity_type=opp_type,
                    location=location,
                    work_mode=work_mode,
                    openings=openings,
                    compensation=compensation,
                    deadline=deadline,
                    description=description,
                    mandatory_skills=mandatory_skills,
                    preferred_skills=preferred_skills,
                    no_fee_declared=no_fee,
                    status=status,
                )
            else:
                job.title = title
                job.opportunity_type = opp_type
                job.location = location
                job.work_mode = work_mode
                job.openings = openings
                job.compensation = compensation
                job.deadline = deadline
                job.description = description
                job.mandatory_skills = mandatory_skills
                job.preferred_skills = preferred_skills
                job.no_fee_declared = no_fee
                job.status = status
                job.save()

            if status == 'draft':
                messages.success(request, f'"{job.title}" saved as draft.')
            else:
                messages.success(request, f'"{job.title}" submitted for admin approval.')
            return redirect('my_postings')

    return render(request, 'employer/post_job.html', {
        'workspace_role': 'professional',
        'active_nav': 'post_job',
        'profile': profile,
        'job': job,
        'mandatory_str': ', '.join(job.mandatory_skills) if job else 'Python Data Structures & OOP, Django Models, ORM & Views, SQL Queries, Joins & Indexing',
        'preferred_str': ', '.join(job.preferred_skills) if job else 'REST APIs with Django & FastAPI, Git Workflows & Linux CLI',
        'error_message': error_message,
    })


@login_required
@require_POST
def close_posting(request, job_id):
    profile, redir = _require_professional(request)
    if redir:
        return redir
    job = get_object_or_404(JobPosting, id=job_id, posted_by=request.user)
    job.status = 'closed'
    job.save()
    messages.success(request, f'Posting "{job.title}" closed.')
    return redirect('my_postings')


@login_required
@require_POST
def delete_posting(request, job_id):
    profile, redir = _require_professional(request)
    if redir:
        return redir
    job = get_object_or_404(JobPosting, id=job_id, posted_by=request.user)
    title = job.title
    job.delete()
    messages.success(request, f'Draft "{title}" deleted.')
    return redirect('my_postings')


@login_required
def applicants_list(request, job_id=None):
    profile, redir = _require_professional(request)
    if redir:
        return redir

    if request.method == 'POST':
        app_id = request.POST.get('application_id')
        app = get_object_or_404(JobApplication, id=app_id, job__posted_by=request.user)
        new_status = request.POST.get('status', app.status)
        interview_date = parse_date(request.POST.get('interview_date') or '')
        interview_mode = request.POST.get('interview_mode', 'Video Call')
        note = (request.POST.get('note') or '').strip()

        app.status = new_status
        if interview_date:
            app.interview_date = interview_date
        app.interview_mode = interview_mode
        if note:
            app.note = note
        app.save()

        detail_parts = []
        if new_status == 'interview' and interview_date:
            detail_parts.append(f'{interview_date.strftime("%d %b %Y")} ({interview_mode})')
        if note:
            detail_parts.append(note)
        ApplicationHistoryEvent.objects.create(
            application=app,
            title=app.get_status_display(),
            detail=' · '.join(detail_parts) or f'Updated by {profile.company_name}',
        )
        applicant_profile = getattr(app.candidate, 'profile', None) if app.candidate else None
        applicant_name = (
            applicant_profile.display_name()
            if applicant_profile
            else (app.candidate.email if app.candidate else 'Deleted candidate')
        )
        messages.success(request, f'Updated {applicant_name} to {app.get_status_display()}.')
        return redirect(request.get_full_path())

    selected_job = None
    qs = JobApplication.objects.filter(job__posted_by=request.user).select_related('job', 'candidate', 'candidate__profile')
    if job_id:
        selected_job = get_object_or_404(JobPosting, id=job_id, posted_by=request.user)
        qs = qs.filter(job=selected_job)

    apps = list(qs.order_by('-match_score', '-applied_at'))
    applicant_rows = []
    for a in apps:
        cand_prof = getattr(a.candidate, 'profile', None) if a.candidate else None
        skills = (
            list(VerifiedSkill.objects.filter(user=a.candidate).values_list('skill_name', flat=True))
            if a.candidate
            else []
        )
        applicant_rows.append({
            'app': a,
            'name': cand_prof.display_name() if cand_prof else (
                a.candidate.email if a.candidate else 'Deleted candidate'
            ),
            'email': a.candidate.email if a.candidate else '',
            'year': cand_prof.graduation_year if cand_prof else '',
            'skills': skills,
            'skills_json': json.dumps(skills),
        })

    return render(request, 'employer/applicants.html', {
        'workspace_role': 'professional',
        'active_nav': 'applicants',
        'profile': profile,
        'selected_job': selected_job,
        'applicant_rows': applicant_rows,
        'first_row': applicant_rows[0] if applicant_rows else None,
    })


# --- Admin Portal Views ---

@login_required
def admin_dashboard(request):
    profile, redir = _require_admin(request)
    if redir:
        return redir

    candidates_qs = UserProfile.objects.filter(role='candidate')
    active_candidates = candidates_qs.count()
    entry_done = candidates_qs.filter(entry_test_score__isnull=False).count()

    pending_profs = UserProfile.objects.filter(role='professional', verification_status='pending')
    approved_profs = UserProfile.objects.filter(role='professional', verification_status='approved').count()

    pending_postings = JobPosting.objects.filter(status='pending').count()
    published_postings = JobPosting.objects.filter(status='published').count()
    verified_records = VerifiedSkill.objects.count()
    topics_count = Topic.objects.count()
    roles = TargetRole.objects.all()

    audit_logs = AuditLog.objects.all()[:6]

    return render(request, 'admin_portal/dashboard.html', {
        'workspace_role': 'admin',
        'active_nav': 'dashboard',
        'profile': profile,
        'active_candidates': active_candidates,
        'entry_done': entry_done,
        'pending_profs': pending_profs,
        'approved_profs': approved_profs,
        'pending_postings': pending_postings,
        'published_postings': published_postings,
        'verified_records': verified_records,
        'topics_count': topics_count,
        'roles': roles,
        'audit_logs': audit_logs,
    })


@login_required
def verify_professionals(request):
    profile, redir = _require_admin(request)
    if redir:
        return redir

    if request.method == 'POST':
        prof_id = request.POST.get('profile_id')
        decision = request.POST.get('decision')
        target = get_object_or_404(UserProfile, id=prof_id, role='professional')

        if decision == 'approve':
            can_hire = bool(request.POST.get('approve_hiring'))
            can_tasks = bool(request.POST.get('approve_tasks'))
            target.verification_status = 'approved'
            target.can_hire = can_hire or True
            target.can_post_tasks = can_tasks
            target.save()
            AuditLog.objects.create(
                actor=profile.display_name(),
                action=f'Approved Hiring capability for {target.display_name()} ({target.company_name})',
            )
            messages.success(request, f'{target.display_name()} ({target.company_name}) approved.')
        elif decision == 'reject':
            reason = (request.POST.get('reason') or 'Could not verify company domain').strip()
            target.verification_status = 'rejected'
            target.can_hire = False
            target.can_post_tasks = False
            target.verification_note = reason
            target.save()
            AuditLog.objects.create(
                actor=profile.display_name(),
                action=f'Rejected professional verification for {target.display_name()} ({reason})',
            )
            messages.success(request, f'{target.display_name()} rejected.')
        return redirect('verify_professionals')

    pending_list = list(UserProfile.objects.filter(role='professional', verification_status='pending').select_related('user'))
    free_domains = ('gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com')
    enriched = []
    for p in pending_list:
        email = p.work_email or p.user.email or ''
        domain = email.split('@')[-1].lower() if '@' in email else ''
        enriched.append({
            'prof': p,
            'is_free_email': domain in free_domains,
        })

    return render(request, 'admin_portal/verify_professionals.html', {
        'workspace_role': 'admin',
        'active_nav': 'verify',
        'profile': profile,
        'pending_list': enriched,
    })


@login_required
def manage_postings(request):
    profile, redir = _require_admin(request)
    if redir:
        return redir

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_external':
            title = (request.POST.get('title') or '').strip()
            company = (request.POST.get('company_name') or '').strip()
            location = (request.POST.get('location') or 'Remote').strip()
            work_mode = request.POST.get('work_mode', 'remote')
            opp_type = request.POST.get('opportunity_type', 'job')
            skills_raw = (request.POST.get('mandatory_skills') or '').strip()
            ext_url = (request.POST.get('external_url') or 'https://careers.example.com').strip()
            desc = (request.POST.get('description') or 'Curated external opportunity verified by SkillPath Admin.').strip()
            mandatory_skills = [s.strip() for s in skills_raw.split(',') if s.strip()] or ['Python Data Structures & OOP']

            if title and company:
                job = JobPosting.objects.create(
                    posted_by=request.user,
                    title=title,
                    company_name=company,
                    opportunity_type=opp_type,
                    location=location,
                    work_mode=work_mode,
                    description=desc,
                    mandatory_skills=mandatory_skills,
                    is_external_curated=True,
                    external_url=ext_url,
                    status='published',
                )
                AuditLog.objects.create(actor=profile.display_name(), action=f'Published curated external job "{job.title}" ({job.company_name})')
                messages.success(request, f'Curated external job "{job.title}" published.')
        else:
            job_id = request.POST.get('job_id')
            job = get_object_or_404(JobPosting, id=job_id)
            if action == 'approve':
                job.status = 'published'
                job.save()
                AuditLog.objects.create(actor=profile.display_name(), action=f'Approved posting "{job.title}" ({job.company_name})')
                messages.success(request, f'"{job.title}" approved and published live.')
            elif action == 'reject':
                job.status = 'rejected'
                job.save()
                AuditLog.objects.create(actor=profile.display_name(), action=f'Rejected posting "{job.title}" ({job.company_name})')
                messages.success(request, f'"{job.title}" rejected.')
            elif action == 'close':
                job.status = 'closed'
                job.save()
                AuditLog.objects.create(actor=profile.display_name(), action=f'Closed posting "{job.title}" ({job.company_name})')
                messages.success(request, f'"{job.title}" closed.')
        return redirect('manage_postings')

    postings = JobPosting.objects.filter(status__in=['pending', 'published']).select_related('posted_by', 'posted_by__profile')
    pending_count = postings.filter(status='pending').count()

    return render(request, 'admin_portal/manage_postings.html', {
        'workspace_role': 'admin',
        'active_nav': 'manage_postings',
        'profile': profile,
        'postings': postings,
        'pending_count': pending_count,
    })
