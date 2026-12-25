import logging
from uuid import uuid4

from django.core.cache import cache
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from .models import TargetRole, UserProfile
from .seed import ensure_seeded


logger = logging.getLogger(__name__)


def health_check(request):
    database_status = 'ok'
    cache_status = 'ok'

    try:
        connection.ensure_connection()
    except DatabaseError:
        logger.exception('Database health check failed.')
        database_status = 'error'

    cache_key = f'skillpath-health-{uuid4().hex}'
    cache_value = uuid4().hex
    try:
        cache.set(cache_key, cache_value, timeout=10)
        if cache.get(cache_key) != cache_value:
            logger.error('Cache health check could not read back its test value.')
            cache_status = 'error'
    except Exception:
        logger.exception('Cache health check failed.')
        cache_status = 'error'

    healthy = database_status == 'ok' and cache_status == 'ok'
    return JsonResponse({
        'status': 'ok' if healthy else 'error',
        'database': database_status,
        'cache': cache_status,
    }, status=200 if healthy else 503)


def _redirect_for_user(user):
    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={'full_name': user.get_full_name() or user.email or user.username},
    )
    if user.is_superuser and not profile.role:
        profile.role = 'admin'
        profile.email_verified = True
        profile.save()

    if not profile.email_verified:
        return redirect('verify_email')
    if not profile.role:
        return redirect('role_selection')
    if profile.role == 'admin':
        return redirect('admin_dashboard')
    if profile.role == 'professional':
        if profile.verification_status != 'approved' or not profile.can_hire:
            return redirect('professional_onboarding')
        return redirect('professional_dashboard')
    # Candidate
    if not profile.full_name or not profile.college:
        return redirect('candidate_onboarding')
    return redirect('candidate_dashboard')


def landing(request):
    ensure_seeded()
    return render(request, 'public/landing.html')


def workspace_home(request):
    ensure_seeded()
    if not request.user.is_authenticated:
        return redirect('login')
    return _redirect_for_user(request.user)


def login_view(request):
    ensure_seeded()
    if request.user.is_authenticated:
        return _redirect_for_user(request.user)

    error_message = ''
    email_value = ''
    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip().lower()
        password = (request.POST.get('password') or '').strip()
        email_value = email
        user = authenticate(request, username=email, password=password)
        if user is None and email:
            matched = User.objects.filter(email__iexact=email).first()
            if matched:
                user = authenticate(request, username=matched.username, password=password)
        if user is not None:
            login(request, user)
            if not request.POST.get('remember_me'):
                request.session.set_expiry(0)
            return _redirect_for_user(user)
        error_message = 'Invalid email or password.'

    return render(request, 'public/login.html', {
        'error_message': error_message,
        'email_value': email_value,
    })


def demo_login_view(request):
    ensure_seeded()
    if request.method != 'POST':
        return redirect('login')
    demo_role = request.POST.get('demo_role', 'candidate')
    email_map = {
        'candidate': 'ananya@skillpath.dev',
        'professional': 'rohan@finedgelabs.com',
        'admin': 'admin@skillpath.dev',
    }
    target_email = email_map.get(demo_role, 'ananya@skillpath.dev')
    user = User.objects.filter(username=target_email).first()
    if user:
        login(request, user)
        return _redirect_for_user(user)
    messages.error(request, 'Demo account unavailable.')
    return redirect('login')


def register_view(request):
    ensure_seeded()
    if request.user.is_authenticated:
        return _redirect_for_user(request.user)

    intent = request.GET.get('intent') or request.POST.get('intent') or ''
    error_message = ''
    email_value = ''

    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip().lower()
        password = (request.POST.get('password') or '').strip()
        confirm = (request.POST.get('confirm_password') or '').strip()
        email_value = email

        if not email or '@' not in email:
            error_message = 'Please enter a valid email address.'
        elif len(password) < 6:
            error_message = 'Password must be at least 6 characters.'
        elif password != confirm:
            error_message = 'Passwords do not match.'
        elif User.objects.filter(username=email).exists() or User.objects.filter(email__iexact=email).exists():
            error_message = 'An account with this email already exists. Please log in.'
        else:
            user = User.objects.create_user(username=email, email=email, password=password)
            UserProfile.objects.create(
                user=user,
                email_verified=False,
                full_name=email.split('@')[0].replace('.', ' ').title(),
            )
            login(request, user)
            if intent in ('candidate', 'professional'):
                request.session['pending_intent'] = intent
            return redirect('verify_email')

    return render(request, 'public/register.html', {
        'error_message': error_message,
        'email_value': email_value,
        'intent': intent,
    })


def logout_view(request):
    logout(request)
    return redirect('landing')


@login_required
def verify_email_view(request):
    ensure_seeded()
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        profile.email_verified = True
        profile.save()
        if not profile.role:
            return redirect('role_selection')
        return _redirect_for_user(request.user)
    return render(request, 'public/verify_email.html')


@login_required
def role_selection_view(request):
    ensure_seeded()
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role in ('candidate', 'professional', 'admin'):
        return _redirect_for_user(request.user)

    if request.method == 'POST':
        role = request.POST.get('role')
        if role in ('candidate', 'professional'):
            profile.role = role
            if role == 'candidate':
                default_role = TargetRole.objects.order_by('order', 'id').first()
                profile.target_role = default_role
            profile.save()
            request.session.pop('pending_intent', None)
            return redirect('candidate_onboarding' if role == 'candidate' else 'professional_onboarding')

    preselected = request.session.get('pending_intent', '')
    return render(request, 'public/role_selection.html', {'preselected_role': preselected})


@login_required
def candidate_onboarding_view(request):
    ensure_seeded()
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role != 'candidate':
        return _redirect_for_user(request.user)

    error_message = ''
    if request.method == 'POST':
        name = (request.POST.get('name') or '').strip()
        college = (request.POST.get('college') or '').strip()
        year = (request.POST.get('year') or '').strip()
        if not name or not college or not year:
            error_message = 'Please complete all fields to continue.'
        else:
            profile.full_name = name
            profile.college = college
            profile.graduation_year = year
            if not profile.target_role:
                profile.target_role = TargetRole.objects.order_by('order', 'id').first()
            profile.save()
            return redirect('entry_test')

    return render(request, 'public/candidate_onboarding.html', {'error_message': error_message})


@login_required
def professional_onboarding_view(request):
    ensure_seeded()
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role != 'professional':
        return _redirect_for_user(request.user)
    if profile.verification_status == 'approved' and profile.can_hire:
        return redirect('professional_dashboard')

    error_message = ''
    if request.method == 'POST':
        full_name = (request.POST.get('full_name') or '').strip()
        company_name = (request.POST.get('company_name') or '').strip()
        website = (request.POST.get('website') or '').strip()
        linkedin = (request.POST.get('linkedin') or '').strip()
        work_email = (request.POST.get('work_email') or '').strip()
        if not full_name or not company_name or not website or not linkedin or not work_email:
            error_message = 'Please fill in all verification fields.'
        else:
            profile.full_name = full_name
            profile.company_name = company_name
            profile.company_website = website
            profile.linkedin_url = linkedin
            profile.work_email = work_email
            profile.verification_status = 'pending'
            profile.requested_at = timezone.now()
            profile.save()
            return redirect('professional_onboarding')

    return render(request, 'public/professional_onboarding.html', {'error_message': error_message})
