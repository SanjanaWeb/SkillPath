from django.conf import settings
from django.db import models


class TargetRole(models.Model):
    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=160)
    description = models.TextField()
    min_entry_score = models.PositiveIntegerField(default=60)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.title


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('', 'Unassigned'),
        ('candidate', 'Candidate'),
        ('professional', 'Professional'),
        ('admin', 'Admin'),
    ]
    VERIFICATION_CHOICES = [
        ('not_submitted', 'Not Submitted'),
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='', blank=True)
    email_verified = models.BooleanField(default=False)
    full_name = models.CharField(max_length=120, blank=True)

    # Candidate fields
    college = models.CharField(max_length=180, blank=True)
    branch = models.CharField(max_length=160, blank=True)
    graduation_year = models.CharField(max_length=40, blank=True)
    interests = models.TextField(blank=True)
    email_notifications = models.BooleanField(default=True)
    entry_test_score = models.PositiveIntegerField(null=True, blank=True)
    entry_test_taken_at = models.DateTimeField(null=True, blank=True)
    target_role = models.ForeignKey(
        TargetRole,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='candidates',
    )

    # Professional fields
    job_title = models.CharField(max_length=160, blank=True)
    company_name = models.CharField(max_length=160, blank=True)
    company_website = models.CharField(max_length=255, blank=True)
    linkedin_url = models.CharField(max_length=255, blank=True)
    work_email = models.EmailField(blank=True)
    professional_bio = models.TextField(blank=True)
    verification_status = models.CharField(
        max_length=20,
        choices=VERIFICATION_CHOICES,
        default='not_submitted',
    )
    can_hire = models.BooleanField(default=False)
    can_post_tasks = models.BooleanField(default=False)
    verification_note = models.TextField(blank=True)
    requested_at = models.DateTimeField(null=True, blank=True)

    def initials(self):
        name = (self.full_name or self.user.get_full_name() or self.user.email or self.user.username).strip()
        parts = [p for p in name.replace('@', ' ').split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[1][0]).upper()
        return (parts[0][:2] if parts else 'SP').upper()

    def display_name(self):
        return self.full_name or self.user.get_full_name() or self.user.email or self.user.username

    def __str__(self):
        return f'{self.display_name()} ({self.role or "unassigned"})'


class Topic(models.Model):
    role = models.ForeignKey(TargetRole, on_delete=models.CASCADE, related_name='topics')
    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=180)
    skill_tag = models.CharField(max_length=180)
    description = models.TextField()
    order = models.PositiveIntegerField(default=1)
    is_required = models.BooleanField(default=True)
    prerequisite = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='unlocks',
    )
    duration_minutes = models.PositiveIntegerField(default=20)
    pass_mark = models.PositiveIntegerField(default=70)

    class Meta:
        ordering = ['role', 'order', 'id']

    def __str__(self):
        return f'{self.role.title}: {self.title}'


class TopicResource(models.Model):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='resources')
    title = models.CharField(max_length=220)
    resource_type = models.CharField(max_length=60, default='Article')
    source = models.CharField(max_length=120, blank=True)
    duration_label = models.CharField(max_length=40, default='20 min')
    url = models.CharField(max_length=500, default='https://docs.python.org/3/')
    order = models.PositiveIntegerField(default=1)
    is_broken_reported = models.BooleanField(default=False)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.title


class ResourceProgress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='resource_progress')
    resource = models.ForeignKey(TopicResource, on_delete=models.CASCADE, related_name='user_progress')
    completed = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'resource')


class Question(models.Model):
    OPTION_CHOICES = [('a', 'A'), ('b', 'B'), ('c', 'C'), ('d', 'D')]

    is_entry_test = models.BooleanField(default=False)
    topic = models.ForeignKey(
        Topic,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='questions',
    )
    section_label = models.CharField(max_length=80, default='PYTHON CORE')
    subtopic_label = models.CharField(max_length=180, blank=True)
    prompt = models.TextField()
    code_snippet = models.TextField(blank=True)
    option_a = models.CharField(max_length=255)
    option_b = models.CharField(max_length=255)
    option_c = models.CharField(max_length=255)
    option_d = models.CharField(max_length=255)
    correct_option = models.CharField(max_length=1, choices=OPTION_CHOICES, default='a')
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'id']

    def options_list(self):
        return [
            ('a', self.option_a),
            ('b', self.option_b),
            ('c', self.option_c),
            ('d', self.option_d),
        ]

    def __str__(self):
        prefix = 'Entry' if self.is_entry_test else (self.topic.title if self.topic else 'General')
        return f'[{prefix}] {self.prompt[:50]}'


class TopicAssessmentAttempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='assessment_attempts')
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='attempts')
    score = models.PositiveIntegerField()
    correct_count = models.PositiveIntegerField()
    total_count = models.PositiveIntegerField()
    passed = models.BooleanField(default=False)
    missed_subtopics = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class VerifiedSkill(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='verified_skills')
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='verified_by')
    skill_name = models.CharField(max_length=180)
    best_score = models.PositiveIntegerField(default=70)
    verified_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'topic')
        ordering = ['-verified_at']

    def __str__(self):
        return f'{self.user} - {self.skill_name} ({self.best_score}%)'


class JobPosting(models.Model):
    TYPE_CHOICES = [('job', 'Full-time Job'), ('internship', 'Internship')]
    MODE_CHOICES = [('remote', 'Remote'), ('hybrid', 'Hybrid'), ('onsite', 'On-site')]
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('pending', 'Pending Approval'),
        ('published', 'Published'),
        ('rejected', 'Rejected'),
        ('closed', 'Closed'),
    ]

    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='job_postings',
    )
    title = models.CharField(max_length=180)
    company_name = models.CharField(max_length=160)
    opportunity_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='job')
    location = models.CharField(max_length=120, default='Remote')
    work_mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='remote')
    openings = models.PositiveIntegerField(default=1)
    compensation = models.CharField(max_length=120, blank=True)
    deadline = models.DateField(null=True, blank=True)
    experience_label = models.CharField(max_length=80, default='0–1 years experience')
    description = models.TextField()
    mandatory_skills = models.JSONField(default=list)
    preferred_skills = models.JSONField(default=list, blank=True)
    no_fee_declared = models.BooleanField(default=True)
    is_external_curated = models.BooleanField(default=False)
    external_url = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', 'id']

    def __str__(self):
        return f'{self.title} at {self.company_name}'


class JobApplication(models.Model):
    STATUS_CHOICES = [
        ('applied', 'Applied'),
        ('shortlisted', 'Shortlisted'),
        ('interview', 'Interview Scheduled'),
        ('interview_completed', 'Interview Completed'),
        ('offered', 'Offered'),
        ('rejected', 'Rejected'),
        ('no_response', 'No Response'),
    ]

    job = models.ForeignKey(JobPosting, on_delete=models.CASCADE, related_name='applications')
    candidate = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='job_applications',
    )
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='applied')
    match_score = models.PositiveIntegerField(default=0)
    interview_date = models.DateField(null=True, blank=True)
    interview_mode = models.CharField(max_length=40, default='Video Call', blank=True)
    note = models.TextField(blank=True)
    is_external = models.BooleanField(default=False)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('job', 'candidate')
        ordering = ['-updated_at', '-applied_at']

    def __str__(self):
        return f'{self.candidate} -> {self.job.title} ({self.status})'


class ApplicationHistoryEvent(models.Model):
    application = models.ForeignKey(JobApplication, on_delete=models.CASCADE, related_name='history')
    title = models.CharField(max_length=160)
    detail = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']


class AuditLog(models.Model):
    actor = models.CharField(max_length=120)
    action = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
