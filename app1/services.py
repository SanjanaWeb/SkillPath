from .models import Topic, VerifiedSkill


def _norm(text):
    return (text or '').strip().lower()


def find_topic_for_skill(skill_name):
    """Return the closest matching Topic for a skill label so missing skills link to learning."""
    key = _norm(skill_name)
    topics = list(Topic.objects.all())
    for t in topics:
        if _norm(t.skill_tag) == key or _norm(t.title) == key:
            return t
    for t in topics:
        if key in _norm(t.skill_tag) or _norm(t.skill_tag) in key or key in _norm(t.title):
            return t
    # Keyword fallback for common shorthand names
    keywords = {
        'python': 'python-data-structures-oop',
        'oop': 'python-data-structures-oop',
        'sql': 'sql-queries-joins-indexing',
        'django': 'django-models-orm-views',
        'orm': 'django-models-orm-views',
        'rest': 'rest-apis-django-fastapi',
        'api': 'rest-apis-django-fastapi',
        'fastapi': 'rest-apis-django-fastapi',
        'http': 'rest-apis-django-fastapi',
        'git': 'git-workflows-linux-cli',
        'linux': 'git-workflows-linux-cli',
        'auth': 'authentication-sessions-rbac',
        'rbac': 'authentication-sessions-rbac',
        'pytest': 'automated-testing-pytest',
        'test': 'automated-testing-pytest',
        'docker': 'docker-deployment-basics',
        'celery': 'async-workers-redis-queues',
        'redis': 'async-workers-redis-queues',
    }
    for kw, slug in keywords.items():
        if kw in key:
            for t in topics:
                if t.slug == slug:
                    return t
    return topics[0] if topics else None


def is_skill_verified(skill_name, verified_skills_qs):
    """Check if a skill string matches any of the user's verified skills."""
    key = _norm(skill_name)
    for vs in verified_skills_qs:
        vs_skill = _norm(vs.skill_name)
        vs_topic = _norm(vs.topic.title)
        if key == vs_skill or key == vs_topic or key in vs_skill or vs_skill in key or key in vs_topic:
            return True
    # Also check via topic mapping
    matched_topic = find_topic_for_skill(skill_name)
    if matched_topic:
        for vs in verified_skills_qs:
            if vs.topic_id == matched_topic.id:
                return True
    return False


def evaluate_job_match(job, user):
    """
    Compute candidate readiness bucket ('ready', 'almost', 'not-yet'),
    match percentage, and per-skill verification breakdown.
    """
    verified = list(VerifiedSkill.objects.filter(user=user).select_related('topic'))
    mandatory = list(job.mandatory_skills or [])
    preferred = list(job.preferred_skills or [])

    mandatory_details = []
    verified_mandatory_count = 0
    missing_mandatory = []
    for sk in mandatory:
        ok = is_skill_verified(sk, verified)
        topic = find_topic_for_skill(sk)
        mandatory_details.append({
            'name': sk,
            'verified': ok,
            'topic': topic,
        })
        if ok:
            verified_mandatory_count += 1
        else:
            missing_mandatory.append(sk)

    preferred_details = []
    verified_preferred_count = 0
    for sk in preferred:
        ok = is_skill_verified(sk, verified)
        topic = find_topic_for_skill(sk)
        preferred_details.append({
            'name': sk,
            'verified': ok,
            'topic': topic,
        })
        if ok:
            verified_preferred_count += 1

    total_m = len(mandatory)
    total_p = len(preferred)
    m_pct = round((verified_mandatory_count / total_m) * 100) if total_m else 100
    p_pct = round((verified_preferred_count / total_p) * 100) if total_p else 100

    if total_m:
        overall = round((verified_mandatory_count * 0.8 + (verified_preferred_count / max(total_p, 1)) * 0.2 * total_m) / total_m * 100) if total_p else m_pct
        # Keep score intuitive: if all mandatory verified -> 85..100
        if verified_mandatory_count == total_m:
            overall = 85 + round((verified_preferred_count / max(total_p, 1)) * 15) if total_p else 95
        else:
            overall = round((verified_mandatory_count / total_m) * 80 + (verified_preferred_count / max(total_p, 1)) * 15)
    else:
        overall = 100
    overall = min(100, max(0, overall))

    missing_count = len(missing_mandatory)
    if missing_count == 0:
        bucket = 'ready'
        bucket_label = 'Ready to Apply'
    elif missing_count == 1 or m_pct >= 65:
        bucket = 'almost'
        bucket_label = 'Almost There'
    else:
        bucket = 'not-yet'
        bucket_label = 'Not Yet'

    return {
        'bucket': bucket,
        'bucket_label': bucket_label,
        'overall_score': overall,
        'mandatory_pct': m_pct,
        'preferred_pct': p_pct,
        'verified_mandatory_count': verified_mandatory_count,
        'total_mandatory': total_m,
        'missing_mandatory': missing_mandatory,
        'mandatory_details': mandatory_details,
        'preferred_details': preferred_details,
    }


def get_topic_status_map(user, role):
    """Return ordered list of topic state dicts for a user and target role."""
    topics = list(Topic.objects.filter(role=role).select_related('prerequisite').prefetch_related('resources'))
    verified_map = {vs.topic_id: vs for vs in VerifiedSkill.objects.filter(user=user)}
    progress_set = set(
        user.resource_progress.filter(completed=True).values_list('resource_id', flat=True)
    )
    attempts_by_topic = {}
    for att in user.assessment_attempts.all():
        attempts_by_topic.setdefault(att.topic_id, []).append(att)

    items = []
    first_active_found = False
    for topic in topics:
        vs = verified_map.get(topic.id)
        resources = list(topic.resources.all())
        done_res = sum(1 for r in resources if r.id in progress_set)
        total_res = len(resources)
        prereq_cleared = True
        if topic.prerequisite_id and topic.prerequisite_id not in verified_map:
            prereq_cleared = False

        if vs:
            state = 'cleared'
        elif not prereq_cleared:
            state = 'locked'
        elif not first_active_found:
            state = 'active'
            first_active_found = True
        else:
            state = 'unlocked'

        attempts = attempts_by_topic.get(topic.id, [])
        attempts_left = max(0, 3 - len([a for a in attempts if not a.passed]))
        items.append({
            'topic': topic,
            'state': state,
            'verified': vs,
            'done_resources': done_res,
            'total_resources': total_res,
            'attempts_left': attempts_left if attempts_left > 0 else 1,
            'latest_attempt': attempts[0] if attempts else None,
        })
    return items
