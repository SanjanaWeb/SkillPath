import logging
import smtplib
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core import signing
from django.core.mail import send_mail
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from .models import TargetRole, UserProfile
from .seed import ensure_seeded


logger = logging.getLogger(__name__)
EMAIL_VERIFICATION_SALT = 'app1.email_verification'
EMAIL_VERIFICATION_MAX_AGE = 60 * 60 * 24
EMAIL_VERIFICATION_RESEND_COOLDOWN = 60


def _verification_user(request):
    if request.user.is_authenticated:
        return request.user
    user_id = request.session.get('verification_user_id')
    if user_id:
        return User.objects.filter(pk=user_id).first()
    return None


def _verification_context(request, **extra):
    user = _verification_user(request)
    return {
        'verification_user': user,
        'email_value': user.email if user else '',
        **extra,
    }


def _verification_cache_key(user):
    return f'skillpath-email-verification-resend-{user.pk}'


def _send_verification_email(request, user):
    token = signing.dumps(
        {'user_id': user.pk, 'email': user.email},
        salt=EMAIL_VERIFICATION_SALT,
    )
    verification_url = request.build_absolute_uri(
        reverse('verify_email_token', kwargs={'token': token})
    )
    try:
        send_mail(
            'Verify your SkillPath email',
            f'Open this link to verify your SkillPath email address:\n\n{verification_url}\n\n'
            'This link expires in 24 hours.',
            None,
            [user.email],
            fail_silently=False,
        )
    except (OSError, smtplib.SMTPException):
        logger.exception('Could not send an email verification link.')
        return False
    return True


def _render_verification_page(request, status=200, **extra):
    return render(
        request,
        'public/verify_email.html',
        _verification_context(request, **extra),
        status=status,
    )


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
            profile, _ = UserProfile.objects.get_or_create(user=user)
            if not profile.email_verified:
                request.session['verification_user_id'] = user.pk
                error_message = 'Please verify your email before logging in.'
                return render(request, 'public/login.html', {
                    'error_message': error_message,
                    'email_value': email_value,
                    'resend_verification': True,
                })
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
            request.session['verification_user_id'] = user.pk
            if intent in ('candidate', 'professional'):
                request.session['pending_intent'] = intent
            cache_key = _verification_cache_key(user)
            cache.set(cache_key, True, timeout=EMAIL_VERIFICATION_RESEND_COOLDOWN)
            if not _send_verification_email(request, user):
                cache.delete(cache_key)
                messages.error(
                    request,
                    'We could not send your verification email. Please try resending it.',
                )
            return redirect('verify_email')

    return render(request, 'public/register.html', {
        'error_message': error_message,
        'email_value': email_value,
        'intent': intent,
    })


def logout_view(request):
    logout(request)
    return redirect('landing')


def verify_email_view(request):
    ensure_seeded()
    user = _verification_user(request)
    if request.method == 'POST':
        if not user:
            return _render_verification_page(
                request,
                error_message='Please register or log in to continue.',
            )
        profile, _ = UserProfile.objects.get_or_create(user=user)
        if not profile.email_verified:
            return _render_verification_page(
                request,
                error_message='Your email is not verified yet. Open the link sent to your email first.',
            )
        if not request.user.is_authenticated:
            login(request, user, backend=settings.AUTHENTICATION_BACKENDS[0])
        return _redirect_for_user(user)
    return _render_verification_page(request)


@require_GET
def verify_email_token_view(request, token):
    ensure_seeded()
    try:
        payload = signing.loads(
            token,
            salt=EMAIL_VERIFICATION_SALT,
            max_age=EMAIL_VERIFICATION_MAX_AGE,
        )
        user = User.objects.get(pk=payload['user_id'], email=payload['email'])
    except (signing.BadSignature, KeyError, TypeError, User.DoesNotExist):
        return _render_verification_page(
            request,
            status=400,
            error_message='This verification link is invalid or has expired. Request a new link below.',
        )

    profile, _ = UserProfile.objects.get_or_create(user=user)
    if not profile.email_verified:
        profile.email_verified = True
        profile.save(update_fields=['email_verified'])
    if request.user.is_authenticated and request.user.pk != user.pk:
        logout(request)
    request.session['verification_user_id'] = user.pk
    messages.success(request, 'Your email is verified. Continue to set up your SkillPath account.')
    return redirect('verify_email')


def resend_verification_email_view(request):
    ensure_seeded()
    if request.method != 'POST':
        return redirect('verify_email')

    session_user = _verification_user(request)
    user = session_user
    if not user:
        email = (request.POST.get('email') or '').strip().lower()
        if email:
            user = User.objects.filter(email__iexact=email).first()

    if user:
        profile, _ = UserProfile.objects.get_or_create(user=user)
        if profile.email_verified:
            if session_user:
                messages.info(request, 'This email address is already verified. You can log in.')
            else:
                messages.success(
                    request,
                    'If an unverified account matches that email, a verification link has been sent.',
                )
        else:
            cache_key = _verification_cache_key(user)
            if not cache.add(cache_key, True, timeout=EMAIL_VERIFICATION_RESEND_COOLDOWN):
                if session_user:
                    messages.error(request, 'Please wait 60 seconds before requesting another verification email.')
                else:
                    messages.success(
                        request,
                        'If an unverified account matches that email, a verification link has been sent.',
                    )
            elif _send_verification_email(request, user):
                if session_user:
                    messages.success(request, 'A new verification link has been sent. Please check your inbox.')
                else:
                    messages.success(
                        request,
                        'If an unverified account matches that email, a verification link has been sent.',
                    )
            else:
                cache.delete(cache_key)
                if session_user:
                    messages.error(request, 'We could not send your verification email. Please try again.')
                else:
                    messages.error(
                        request,
                        'We could not process that request. Please try again later.',
                    )
    else:
        messages.success(
            request,
            'If an unverified account matches that email, a verification link has been sent.',
        )
    return redirect('verify_email')


@login_required
def role_selection_view(request):
    ensure_seeded()
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if not profile.email_verified:
        return redirect('verify_email')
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
    if not profile.email_verified:
        return redirect('verify_email')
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
    if not profile.email_verified:
        return redirect('verify_email')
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
