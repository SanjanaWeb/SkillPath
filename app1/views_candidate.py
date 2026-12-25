import json
from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import (
    ApplicationHistoryEvent,
    JobApplication,
    JobPosting,
    Question,
    ResourceProgress,
    TargetRole,
    Topic,
    TopicAssessmentAttempt,
    TopicResource,
    UserProfile,
    VerifiedSkill,
)
from .seed import ensure_seeded
from .services import evaluate_job_match, get_topic_status_map


def _require_candidate(request):
    ensure_seeded()
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role == 'professional':
        return None, redirect('professional_dashboard')
    if profile.role == 'admin':
        return None, redirect('admin_dashboard')
    if not profile.role:
        return None, redirect('role_selection')
    if not profile.target_role:
        profile.target_role = TargetRole.objects.order_by('order', 'id').first()
        profile.save()
    return profile, None


@login_required
def candidate_profile(request):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    eligible_roles = list(
        TargetRole.objects.filter(
            min_entry_score__lte=profile.entry_test_score or 0,
        )
    )
    if profile.target_role and profile.target_role not in eligible_roles:
        eligible_roles.append(profile.target_role)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'profile':
            full_name = (request.POST.get('full_name') or '').strip()
            college = (request.POST.get('college') or '').strip()
            graduation_year = (request.POST.get('graduation_year') or '').strip()
            if not full_name or not college or not graduation_year:
                messages.error(request, 'Name, college, and graduation year are required.')
                return redirect('candidate_profile')

            role_id = (request.POST.get('target_role') or '').strip()
            target_role = None
            if role_id:
                try:
                    role_pk = int(role_id)
                except ValueError:
                    role_pk = None
                target_role = TargetRole.objects.filter(pk=role_pk).first() if role_pk is not None else None
                if not target_role or target_role not in eligible_roles:
                    messages.error(request, 'Choose your current role or a role unlocked by your Entry Test score.')
                    return redirect('candidate_profile')

            profile.full_name = full_name
            profile.college = college
            profile.branch = (request.POST.get('branch') or '').strip()
            profile.graduation_year = graduation_year
            profile.interests = (request.POST.get('interests') or '').strip()
            profile.target_role = target_role
            profile.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('candidate_profile')

        if action == 'notifications':
            profile.email_notifications = 'email_notifications' in request.POST
            profile.save(update_fields=['email_notifications'])
            messages.success(request, 'Your email notification preference has been updated.')
            return redirect('candidate_profile')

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
            return redirect('candidate_profile')

        if action == 'delete':
            if not request.user.check_password(request.POST.get('current_password') or ''):
                messages.error(request, 'Your current password is incorrect.')
                return redirect('candidate_profile')
            if request.POST.get('confirmation') != 'DELETE':
                messages.error(request, 'Type DELETE to confirm account anonymization.')
                return redirect('candidate_profile')

            request.user.delete()
            logout(request)
            return redirect('landing')

        messages.error(request, 'Choose a valid profile action.')
        return redirect('candidate_profile')

    return render(request, 'candidate/profile_settings.html', {
        'workspace_role': 'candidate',
        'active_nav': 'profile',
        'profile': profile,
        'target_roles': eligible_roles,
    })


@login_required
def candidate_dashboard(request):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    role = profile.target_role
    topic_items = get_topic_status_map(request.user, role) if role else []
    cleared_count = sum(1 for item in topic_items if item['state'] == 'cleared')
    total_topics = len(topic_items)
    roadmap_pct = round((cleared_count / total_topics) * 100) if total_topics else 0

    next_item = next((i for i in topic_items if i['state'] in ('active', 'unlocked')), None)
    if not next_item and topic_items:
        next_item = topic_items[0]

    verified_skills = VerifiedSkill.objects.filter(user=request.user).select_related('topic')

    published_jobs = JobPosting.objects.filter(status='published')
    ready_count = 0
    almost_count = 0
    not_yet_count = 0
    for job in published_jobs:
        match = evaluate_job_match(job, request.user)
        if match['bucket'] == 'ready':
            ready_count += 1
        elif match['bucket'] == 'almost':
            almost_count += 1
        else:
            not_yet_count += 1

    open_roles_count = TargetRole.objects.filter(
        min_entry_score__lte=(profile.entry_test_score or 0)
    ).count() if profile.entry_test_score is not None else 0

    recent_apps = JobApplication.objects.filter(candidate=request.user).select_related('job')[:3]

    return render(request, 'candidate/dashboard.html', {
        'workspace_role': 'candidate',
        'active_nav': 'dashboard',
        'profile': profile,
        'role': role,
        'topic_items': topic_items,
        'cleared_count': cleared_count,
        'total_topics': total_topics,
        'roadmap_pct': roadmap_pct,
        'next_topic': next_item['topic'] if next_item else None,
        'verified_skills': verified_skills,
        'ready_count': ready_count,
        'almost_count': almost_count,
        'not_yet_count': not_yet_count,
        'open_roles_count': open_roles_count,
        'recent_apps': recent_apps,
    })


@login_required
def entry_test(request):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    questions = list(Question.objects.filter(is_entry_test=True).order_by('order', 'id'))

    if request.method == 'POST':
        correct = 0
        total = len(questions)
        for q in questions:
            chosen = request.POST.get(f'q_{q.id}', '').strip().lower()
            if chosen == q.correct_option:
                correct += 1
        score = round((correct / total) * 100) if total else 0
        profile.entry_test_score = score
        profile.entry_test_taken_at = timezone.now()
        profile.save()
        unlocked = TargetRole.objects.filter(min_entry_score__lte=score).count()
        messages.success(request, f'Entry Test submitted: {score}% ({correct}/{total} correct). {unlocked} role tracks unlocked!')
        return redirect('roles_list')

    questions_json = [
        {
            'id': q.id,
            'section': q.section_label,
            'prompt': q.prompt,
            'code': q.code_snippet,
            'options': [
                {'key': 'a', 'text': q.option_a},
                {'key': 'b', 'text': q.option_b},
                {'key': 'c', 'text': q.option_c},
                {'key': 'd', 'text': q.option_d},
            ],
        }
        for q in questions
    ]

    return render(request, 'candidate/entry_test.html', {
        'workspace_role': 'candidate',
        'active_nav': 'entry_test',
        'profile': profile,
        'questions': questions,
        'questions_json': json.dumps(questions_json),
    })


@login_required
def roles_list(request):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    if request.method == 'POST':
        role_id = request.POST.get('role_id')
        new_role = get_object_or_404(TargetRole, id=role_id)
        score = profile.entry_test_score or 0
        if score >= new_role.min_entry_score:
            profile.target_role = new_role
            profile.save()
            messages.success(request, f'Target role switched to {new_role.title}. Your verified skills are preserved.')
        else:
            messages.error(request, f'{new_role.title} requires an Entry Test score of {new_role.min_entry_score}%.')
        return redirect('roles_list')

    entry_score = profile.entry_test_score or 0
    roles = TargetRole.objects.all()
    role_cards = []
    open_count = 0
    for r in roles:
        items = get_topic_status_map(request.user, r)
        cleared = sum(1 for i in items if i['state'] == 'cleared')
        total = len(items)
        pct = round((cleared / total) * 100) if total else 0
        is_open = entry_score >= r.min_entry_score
        if is_open:
            open_count += 1
        role_cards.append({
            'role': r,
            'cleared': cleared,
            'total': total,
            'pct': pct,
            'is_open': is_open,
            'is_current': profile.target_role_id == r.id,
            'short_by': max(0, r.min_entry_score - entry_score),
        })

    return render(request, 'candidate/roles.html', {
        'workspace_role': 'candidate',
        'active_nav': 'roles',
        'profile': profile,
        'role_cards': role_cards,
        'open_count': open_count,
        'entry_score': entry_score,
    })


@login_required
def roadmap_view(request):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    role_slug = request.GET.get('role')
    if role_slug:
        role = get_object_or_404(TargetRole, slug=role_slug)
    else:
        role = profile.target_role

    topic_items = get_topic_status_map(request.user, role) if role else []
    cleared_count = sum(1 for i in topic_items if i['state'] == 'cleared')
    total_count = len(topic_items)
    pct = round((cleared_count / total_count) * 100) if total_count else 0

    return render(request, 'candidate/roadmap.html', {
        'workspace_role': 'candidate',
        'active_nav': 'roadmap',
        'profile': profile,
        'role': role,
        'is_preview': bool(role_slug and profile.target_role_id != role.id),
        'topic_items': topic_items,
        'cleared_count': cleared_count,
        'total_count': total_count,
        'pct': pct,
    })


@login_required
def topic_page(request, slug):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    topic = get_object_or_404(Topic.objects.select_related('role', 'prerequisite'), slug=slug)
    resources = list(topic.resources.all())
    done_ids = set(
        ResourceProgress.objects.filter(user=request.user, resource__in=resources, completed=True)
        .values_list('resource_id', flat=True)
    )
    resource_rows = [
        {'resource': res, 'completed': res.id in done_ids}
        for res in resources
    ]
    done_count = len(done_ids)

    verified = VerifiedSkill.objects.filter(user=request.user, topic=topic).first()
    prereq_verified = True
    if topic.prerequisite_id:
        prereq_verified = VerifiedSkill.objects.filter(user=request.user, topic=topic.prerequisite).exists()

    attempts = TopicAssessmentAttempt.objects.filter(user=request.user, topic=topic)
    failed_attempts = attempts.filter(passed=False).count()
    attempts_left = max(1, 3 - failed_attempts)

    q_count = topic.questions.count() or 10

    return render(request, 'candidate/topic_page.html', {
        'workspace_role': 'candidate',
        'active_nav': 'topic',
        'profile': profile,
        'topic': topic,
        'resource_rows': resource_rows,
        'done_count': done_count,
        'total_resources': len(resources),
        'verified': verified,
        'prereq_verified': prereq_verified,
        'attempts_left': attempts_left,
        'question_count': q_count,
    })


@login_required
@require_POST
def toggle_resource(request, resource_id):
    resource = get_object_or_404(TopicResource, id=resource_id)
    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
        completed = bool(payload.get('completed'))
    except Exception:
        completed = True
    rp, _ = ResourceProgress.objects.get_or_create(user=request.user, resource=resource)
    rp.completed = completed
    rp.save()
    total = resource.topic.resources.count()
    done = ResourceProgress.objects.filter(user=request.user, resource__topic=resource.topic, completed=True).count()
    return JsonResponse({'ok': True, 'done': done, 'total': total})


@login_required
@require_POST
def report_broken_resource(request, resource_id):
    resource = get_object_or_404(TopicResource, id=resource_id)
    resource.is_broken_reported = True
    resource.save()
    return JsonResponse({'ok': True, 'message': 'Link flagged for admin review. Thank you!'})


def _get_topic_questions(topic):
    qs = list(topic.questions.order_by('order', 'id'))
    if not qs:
        qs = list(Question.objects.filter(is_entry_test=False).order_by('order', 'id')[:10])
    return qs


@login_required
def topic_assessment(request, slug):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    topic = get_object_or_404(Topic, slug=slug)
    questions = _get_topic_questions(topic)

    if request.method == 'POST':
        correct = 0
        missed = []
        total = len(questions)
        for q in questions:
            chosen = request.POST.get(f'q_{q.id}', '').strip().lower()
            if chosen == q.correct_option:
                correct += 1
            else:
                label = q.subtopic_label or q.section_label
                if label and label not in missed:
                    missed.append(label)

        score = round((correct / total) * 100) if total else 0
        passed = score >= topic.pass_mark

        attempt = TopicAssessmentAttempt.objects.create(
            user=request.user,
            topic=topic,
            score=score,
            correct_count=correct,
            total_count=total,
            passed=passed,
            missed_subtopics=missed[:4],
        )

        if passed:
            vs, created = VerifiedSkill.objects.get_or_create(
                user=request.user,
                topic=topic,
                defaults={'skill_name': topic.skill_tag, 'best_score': score},
            )
            if not created and score > vs.best_score:
                vs.best_score = score
                vs.save()

        return redirect('assessment_result', slug=topic.slug, attempt_id=attempt.id)

    questions_json = [
        {
            'id': q.id,
            'prompt': q.prompt,
            'code': q.code_snippet,
            'options': [
                {'key': 'a', 'text': q.option_a},
                {'key': 'b', 'text': q.option_b},
                {'key': 'c', 'text': q.option_c},
                {'key': 'd', 'text': q.option_d},
            ],
        }
        for q in questions
    ]

    return render(request, 'candidate/topic_assessment.html', {
        'workspace_role': 'candidate',
        'active_nav': 'topic',
        'profile': profile,
        'topic': topic,
        'questions': questions,
        'questions_json': json.dumps(questions_json),
    })


@login_required
def assessment_result(request, slug, attempt_id=None):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    topic = get_object_or_404(Topic, slug=slug)
    if attempt_id:
        attempt = get_object_or_404(TopicAssessmentAttempt, id=attempt_id, user=request.user, topic=topic)
    else:
        attempt = TopicAssessmentAttempt.objects.filter(user=request.user, topic=topic).first()
        if not attempt:
            return redirect('topic_assessment', slug=topic.slug)

    next_topic = Topic.objects.filter(role=topic.role, order__gt=topic.order).order_by('order', 'id').first()

    return render(request, 'candidate/assessment_result.html', {
        'workspace_role': 'candidate',
        'active_nav': 'topic',
        'profile': profile,
        'topic': topic,
        'attempt': attempt,
        'next_topic': next_topic,
    })


@login_required
def jobs_list(request):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    jobs = JobPosting.objects.filter(status='published')
    applied_ids = set(JobApplication.objects.filter(candidate=request.user).values_list('job_id', flat=True))

    job_cards = []
    counts = {'ready': 0, 'almost': 0, 'not-yet': 0}
    for job in jobs:
        match = evaluate_job_match(job, request.user)
        counts[match['bucket']] += 1
        job_cards.append({
            'job': job,
            'match': match,
            'applied': job.id in applied_ids,
            'search_text': f'{job.title} {job.company_name} {job.location}'.lower(),
        })

    # Sort descending by overall match score
    job_cards.sort(key=lambda c: c['match']['overall_score'], reverse=True)

    return render(request, 'candidate/jobs_list.html', {
        'workspace_role': 'candidate',
        'active_nav': 'jobs',
        'profile': profile,
        'job_cards': job_cards,
        'counts': counts,
    })


@login_required
def job_detail(request, job_id):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    job = get_object_or_404(JobPosting, id=job_id, status='published')
    match = evaluate_job_match(job, request.user)
    existing_app = JobApplication.objects.filter(job=job, candidate=request.user).first()

    if request.method == 'POST' and not existing_app:
        app = JobApplication.objects.create(
            job=job,
            candidate=request.user,
            status='applied',
            match_score=match['overall_score'],
            is_external=job.is_external_curated,
        )
        ApplicationHistoryEvent.objects.create(
            application=app,
            title='External Application Logged' if job.is_external_curated else 'Application Submitted',
            detail=f'{match["verified_mandatory_count"]} of {match["total_mandatory"]} mandatory skills verified ({match["overall_score"]}% match)',
        )
        messages.success(request, f'Application submitted for {job.title} at {job.company_name}!')
        return redirect('my_applications')

    return render(request, 'candidate/job_detail.html', {
        'workspace_role': 'candidate',
        'active_nav': 'jobs',
        'profile': profile,
        'job': job,
        'match': match,
        'existing_app': existing_app,
    })


@login_required
def my_applications(request):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    apps = list(
        JobApplication.objects.filter(candidate=request.user)
        .select_related('job')
        .prefetch_related('history')
    )

    counts = {
        'all': len(apps),
        'applied': sum(1 for a in apps if a.status == 'applied'),
        'shortlisted': sum(1 for a in apps if a.status == 'shortlisted'),
        'interview': sum(1 for a in apps if a.status in ('interview', 'interview_completed')),
        'offered': sum(1 for a in apps if a.status == 'offered'),
    }

    apps_data = []
    for a in apps:
        history_list = [
            {
                'title': ev.title,
                'detail': ev.detail,
                'date': ev.created_at.strftime('%d %b %Y'),
            }
            for ev in a.history.all()
        ]
        apps_data.append({
            'app': a,
            'history_json': json.dumps(history_list),
            'days_since': (timezone.now() - a.updated_at).days,
        })

    return render(request, 'candidate/my_applications.html', {
        'workspace_role': 'candidate',
        'active_nav': 'applications',
        'profile': profile,
        'apps_data': apps_data,
        'counts': counts,
        'first_app': apps[0] if apps else None,
    })


@login_required
@require_POST
def withdraw_application(request, app_id):
    app = get_object_or_404(JobApplication, id=app_id, candidate=request.user)
    title = app.job.title
    app.delete()
    messages.success(request, f'Application for {title} withdrawn.')
    return redirect('my_applications')


@login_required
@require_POST
def update_external_application_status(request, app_id):
    app = get_object_or_404(JobApplication, id=app_id, candidate=request.user)
    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
        new_status = payload.get('status', 'applied')
    except Exception:
        new_status = 'applied'
    valid = {'applied', 'shortlisted', 'interview', 'no_response'}
    if new_status in valid:
        app.status = new_status
        app.save()
        ApplicationHistoryEvent.objects.create(
            application=app,
            title=f'Self-logged Status: {app.get_status_display()}',
            detail='Updated by candidate for external application tracking',
        )
    return JsonResponse({'ok': True, 'status': app.status, 'label': app.get_status_display()})


@login_required
def phase2_page(request, page):
    profile, redir = _require_candidate(request)
    if redir:
        return redir

    verified_skills = VerifiedSkill.objects.filter(user=request.user)
    return render(request, 'candidate/phase2_preview.html', {
        'workspace_role': 'candidate',
        'active_nav': page,
        'profile': profile,
        'page': page,
        'verified_skills': verified_skills,
    })
