from .models import Topic, UserProfile


def skillpath_context(request):
    profile = None
    first_topic = Topic.objects.order_by('order', 'id').first()
    if request.user.is_authenticated:
        profile, _ = UserProfile.objects.get_or_create(
            user=request.user,
            defaults={'full_name': request.user.get_full_name() or request.user.email or request.user.username},
        )
        if profile.target_role_id:
            role_topic = Topic.objects.filter(role=profile.target_role).order_by('order', 'id').first()
            if role_topic:
                first_topic = role_topic
    return {
        'user_profile': profile,
        'default_topic_slug': first_topic.slug if first_topic else 'rest-apis-django-fastapi',
    }
