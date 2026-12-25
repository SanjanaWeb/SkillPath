from datetime import date, timedelta
from django.contrib.auth.models import User
from django.utils import timezone
from .models import (
    ApplicationHistoryEvent,
    AuditLog,
    JobApplication,
    JobPosting,
    Question,
    ResourceProgress,
    TargetRole,
    Topic,
    TopicResource,
    UserProfile,
    VerifiedSkill,
)


def ensure_seeded():
    if TargetRole.objects.exists():
        return

    # 1. Target Roles
    role_backend = TargetRole.objects.create(
        slug='python-backend-developer',
        title='Python Backend Developer',
        description='Build production REST APIs, relational data models, and automated tests with Python, Django, and PostgreSQL.',
        min_entry_score=60,
        order=1,
    )
    role_automation = TargetRole.objects.create(
        slug='junior-python-automation-engineer',
        title='Junior Python Automation Engineer',
        description='Write Python scripts for API integration, data transformation, scheduled jobs, and QA test automation.',
        min_entry_score=60,
        order=2,
    )
    role_analyst = TargetRole.objects.create(
        slug='python-data-analyst-intern',
        title='Python Data Analyst Intern',
        description='Analyze structured datasets with Python, SQL, and tabular reporting to surface product and operations insights.',
        min_entry_score=60,
        order=3,
    )
    role_distributed = TargetRole.objects.create(
        slug='distributed-systems-python-engineer',
        title='Distributed Systems Python Engineer',
        description='Async workers, Redis queues, and containerized service architecture. Preview the roadmap while assessments stay locked.',
        min_entry_score=85,
        order=4,
    )

    # 2. Topics for Python Backend Developer (6 cleared/ready + remaining so user can progress)
    t_oop = Topic.objects.create(
        role=role_backend,
        slug='python-data-structures-oop',
        title='Python Data Structures & OOP',
        skill_tag='Python Data Structures & OOP',
        description='Master lists, dicts, sets, tuples, classes, inheritance, dunder methods, and clean object-oriented Python patterns.',
        order=1,
        is_required=True,
    )
    t_sql = Topic.objects.create(
        role=role_backend,
        slug='sql-queries-joins-indexing',
        title='SQL Queries, Joins & Indexing',
        skill_tag='SQL Queries, Joins & Indexing',
        description='Write relational queries using INNER/LEFT joins, aggregations, window functions, and composite B-tree indexes.',
        order=2,
        is_required=True,
        prerequisite=t_oop,
    )
    t_django = Topic.objects.create(
        role=role_backend,
        slug='django-models-orm-views',
        title='Django Models, ORM & Views',
        skill_tag='Django Models, ORM & Views',
        description='Model relational schemas, optimize QuerySets with select_related/prefetch_related, and build class/function views.',
        order=3,
        is_required=True,
        prerequisite=t_sql,
    )
    t_git = Topic.objects.create(
        role=role_backend,
        slug='git-workflows-linux-cli',
        title='Git Workflows & Linux CLI',
        skill_tag='Git Workflows & Linux CLI',
        description='Use branching, rebasing, pull requests, shell pipelines, process inspection, and environment management.',
        order=4,
        is_required=True,
        prerequisite=t_django,
    )
    t_rest = Topic.objects.create(
        role=role_backend,
        slug='rest-apis-django-fastapi',
        title='REST APIs with Django & FastAPI',
        skill_tag='REST APIs with Django & FastAPI',
        description='Design clean HTTP endpoints, validate request payloads, handle status codes and pagination, and serialize relational models cleanly.',
        order=5,
        is_required=True,
        prerequisite=t_git,
    )
    t_auth = Topic.objects.create(
        role=role_backend,
        slug='authentication-sessions-rbac',
        title='Authentication, Sessions & RBAC',
        skill_tag='Authentication, Sessions & RBAC',
        description='Implement cookie sessions, JWTs, password hashing, CSRF protection, and role-based access control.',
        order=6,
        is_required=False,
        prerequisite=t_rest,
    )
    t_pytest = Topic.objects.create(
        role=role_backend,
        slug='automated-testing-pytest',
        title='Automated Testing with Pytest',
        skill_tag='Automated Testing with Pytest',
        description='Write fixtures, parametrized unit tests, API integration tests, and mock external dependencies.',
        order=7,
        is_required=True,
        prerequisite=t_rest,
    )
    t_docker = Topic.objects.create(
        role=role_backend,
        slug='docker-deployment-basics',
        title='Docker & Production Deployment',
        skill_tag='Docker & Production Deployment',
        description='Containerize Django services with Gunicorn, manage environment variables, and run database migrations safely.',
        order=8,
        is_required=True,
        prerequisite=t_pytest,
    )

    # Topics for other roles
    Topic.objects.create(
        role=role_automation,
        slug='python-scripting-file-io',
        title='Python Scripting & File I/O',
        skill_tag='Python Scripting & File I/O',
        description='Automate CSV, JSON, filesystem operations, and CLI tools with pathlib and argparse.',
        order=1,
        is_required=True,
    )
    Topic.objects.create(
        role=role_automation,
        slug='http-clients-api-automation',
        title='HTTP Clients & API Automation',
        skill_tag='HTTP Clients & API Automation',
        description='Consume external REST APIs with retries, rate limiting, and structured error logging.',
        order=2,
        is_required=True,
    )
    Topic.objects.create(
        role=role_analyst,
        slug='pandas-data-cleaning',
        title='Pandas DataFrames & Cleaning',
        skill_tag='Pandas DataFrames & Cleaning',
        description='Load, reshape, filter, merge, and aggregate real-world tabular datasets in Python.',
        order=1,
        is_required=True,
    )
    Topic.objects.create(
        role=role_distributed,
        slug='async-workers-redis-queues',
        title='Async Workers & Redis Queues',
        skill_tag='Celery Queues & Redis Caching',
        description='Design idempotent background tasks, Celery worker pools, and Redis caching layers.',
        order=1,
        is_required=True,
    )

    # 3. Curated Resources for Topics
    rest_resources = [
        ('HTTP Methods, Status Codes & REST Principles', 'Article', 'MDN Web Docs', '20 min', 'https://developer.mozilla.org/en-US/docs/Web/HTTP/Methods', 1),
        ('FastAPI Request Validation & Pydantic Models', 'Official Tutorial', 'FastAPI Docs', '35 min', 'https://fastapi.tiangolo.com/tutorial/', 2),
        ('Django REST Framework Serializers & ViewSets', 'Video Walkthrough', 'DRF Official', '40 min', 'https://www.django-rest-framework.org/tutorial/quickstart/', 3),
        ('Pagination, Filtering & Error Responses', 'Practice Guide', 'Real Python', '25 min', 'https://realpython.com/api-integration-in-python/', 4),
    ]
    created_rest_res = []
    for title, rtype, src, dur, url, order in rest_resources:
        created_rest_res.append(
            TopicResource.objects.create(
                topic=t_rest,
                title=title,
                resource_type=rtype,
                source=src,
                duration_label=dur,
                url=url,
                order=order,
            )
        )

    for topic in [t_oop, t_django, t_git, t_auth, t_pytest, t_docker]:
        TopicResource.objects.create(
            topic=topic,
            title=f'{topic.title} — Core Documentation & Examples',
            resource_type='Official Guide',
            source='Python / Django Docs',
            duration_label='25 min',
            url='https://docs.python.org/3/',
            order=1,
        )
        TopicResource.objects.create(
            topic=topic,
            title=f'Hands-on Practice: {topic.title}',
            resource_type='Practice Guide',
            source='Real Python',
            duration_label='30 min',
            url='https://realpython.com/',
            order=2,
        )

    sql_resources = [
        ('PostgreSQL SQL Tutorial', 'Official Tutorial', 'PostgreSQL', '30 min', 'https://www.postgresql.org/docs/current/tutorial.html'),
        ('SQL Tutorial', 'Tutorial', 'W3Schools', '30 min', 'https://www.w3schools.com/sql/'),
        ('SQLBolt Interactive Lessons', 'Interactive Tutorial', 'SQLBolt', '30 min', 'https://sqlbolt.com/'),
    ]
    for order, (title, rtype, source, duration, url) in enumerate(sql_resources, start=1):
        TopicResource.objects.create(
            topic=t_sql,
            title=title,
            resource_type=rtype,
            source=source,
            duration_label=duration,
            url=url,
            order=order,
        )

    # 4. Entry Test Questions (10 diagnostic questions)
    entry_qs = [
        (
            'PYTHON CORE', 'Mutable Default Arguments',
            'What is the output of the following Python snippet when executed?',
            'def append_item(val, items=None):\n    if items is None:\n        items = []\n    items.append(val)\n    return items\n\nprint(append_item(1), append_item(2))',
            '[1] [2]', '[1] [1, 2]', 'TypeError: NoneType has no attribute append', '[1, 2] [1, 2]', 'a'
        ),
        (
            'PYTHON CORE', 'Data Types',
            'Which built-in Python collection preserves insertion order, allows duplicates, and is mutable?',
            '', 'tuple', 'set', 'list', 'frozenset', 'c'
        ),
        (
            'PYTHON CORE', 'Dictionary Lookup',
            'What does d.get("missing", 0) return when "missing" is not in dictionary d?',
            '', 'Raises KeyError', 'Returns None', 'Returns 0', 'Adds "missing": 0 to d', 'c'
        ),
        (
            'FUNDAMENTALS', 'HTTP Status Codes',
            'Which HTTP status code indicates a new resource was successfully created by a POST request?',
            '', '200 OK', '201 Created', '204 No Content', '400 Bad Request', 'b'
        ),
        (
            'FUNDAMENTALS', 'SQL Aggregations',
            'Which SQL clause filters grouped results after GROUP BY is applied?',
            '', 'WHERE', 'ORDER BY', 'HAVING', 'DISTINCT', 'c'
        ),
        (
            'PYTHON CORE', 'Time Complexity',
            'What is the average time complexity of checking x in my_set for a Python set of size N?',
            '', 'O(1)', 'O(log N)', 'O(N)', 'O(N log N)', 'a'
        ),
        (
            'FUNDAMENTALS', 'Git Basics',
            'Which Git command creates and switches to a new branch named feature/api in modern Git?',
            '', 'git switch -c feature/api', 'git merge feature/api', 'git clone feature/api', 'git init feature/api', 'a'
        ),
        (
            'PYTHON CORE', 'Generators & Memory',
            'Why do generator expressions like (x * 2 for x in range(10**6)) use less memory than list comprehensions?',
            '', 'They compress integers automatically', 'They compute values lazily one item at a time', 'They store values on disk', 'They skip even numbers', 'b'
        ),
        (
            'FUNDAMENTALS', 'Database Indexing',
            'What is the primary trade-off of adding multiple indexes to a frequently written SQL table?',
            '', 'SELECT queries become slower', 'INSERT/UPDATE/DELETE writes incur extra index maintenance overhead', 'Foreign keys stop working', 'Table rows become read-only', 'b'
        ),
        (
            'PYTHON CORE', 'Exceptions',
            'Which block in a Python try/except/else/finally construct ALWAYS executes whether an exception occurred or not?',
            '', 'else', 'except', 'finally', 'try', 'c'
        ),
    ]
    for idx, (sec, sub, prompt, code, oa, ob, oc, od, ans) in enumerate(entry_qs, start=1):
        Question.objects.create(
            is_entry_test=True,
            section_label=sec,
            subtopic_label=sub,
            prompt=prompt,
            code_snippet=code,
            option_a=oa,
            option_b=ob,
            option_c=oc,
            option_d=od,
            correct_option=ans,
            order=idx,
        )

    # 5. Topic Assessment Questions for REST APIs & general Python topics
    rest_qs = [
        ('REST APIs', 'HTTP Idempotency', 'Which HTTP method is defined as idempotent when updating an entire resource at a known URI?', '', 'POST', 'PUT', 'CONNECT', 'PATCH (always)', 'b'),
        ('REST APIs', 'Validation Status Codes', 'Which HTTP status code best represents invalid JSON payload semantics (validation failure)?', '', '200 OK', '302 Found', '422 Unprocessable Entity', '500 Internal Server Error', 'c'),
        ('REST APIs', 'Django ORM N+1 Queries', 'In Django, which QuerySet method uses a SQL JOIN to fetch a single-valued ForeignKey relationship in one query?', '', 'select_related()', 'prefetch_related()', 'defer()', 'only()', 'a'),
        ('REST APIs', 'FastAPI Request Body', 'In FastAPI, how do you declare a strongly typed, validated JSON request body?', '', 'Using a Pydantic BaseModel parameter', 'Using os.environ', 'Using sys.argv', 'Using a global dict', 'a'),
        ('REST APIs', 'Pagination Design', 'Why is cursor-based pagination preferred over OFFSET/LIMIT on very large, fast-changing feeds?', '', 'It avoids duplicate/skipped rows and deep-offset scans', 'It disables database indexes', 'It returns XML instead of JSON', 'It requires no sorting', 'a'),
        ('REST APIs', 'REST Resource Naming', 'Which endpoint follows RESTful resource-naming conventions for retrieving orders belonging to user 42?', '', 'GET /getUserOrders?id=42', 'GET /users/42/orders', 'POST /fetchOrders/42', 'DELETE /orders/get/42', 'b'),
        ('REST APIs', 'Content Negotiation', 'Which HTTP request header tells the server what response media type (e.g., application/json) the client expects?', '', 'Content-Length', 'Accept', 'User-Agent', 'Host', 'b'),
        ('REST APIs', 'Serializer Validation', 'In Django REST Framework, where should cross-field validation across two serializer fields be placed?', '', 'validate(self, attrs)', 'save_model()', 'get_queryset()', 'Meta.ordering', 'a'),
        ('REST APIs', 'Error Payloads', 'When returning a 404 Not Found from a JSON API, what should the response include?', '', 'An HTML stack trace with DB credentials', 'A consistent structured JSON error message and code', 'A 200 OK status code', 'An empty TCP reset', 'b'),
        ('REST APIs', 'Rate Limiting', 'Which HTTP status code signals that a client has sent too many requests in a given amount of time?', '', '401 Unauthorized', '403 Forbidden', '429 Too Many Requests', '503 Service Unavailable', 'c'),
    ]
    for idx, (sec, sub, prompt, code, oa, ob, oc, od, ans) in enumerate(rest_qs, start=1):
        Question.objects.create(
            is_entry_test=False,
            topic=t_rest,
            section_label=sec,
            subtopic_label=sub,
            prompt=prompt,
            code_snippet=code,
            option_a=oa,
            option_b=ob,
            option_c=oc,
            option_d=od,
            correct_option=ans,
            order=idx,
        )

    # Generic Python questions attached to t_oop (and fallback for any topic without custom Qs)
    oop_qs = [
        ('PYTHON BASICS', 'Collection Types', 'What is the output of print(type([1, 2, 3])) in Python?', '', "<class 'tuple'>", "<class 'list'>", "<class 'dict'>", "<class 'set'>", 'b'),
        ('PYTHON BASICS', 'Function Syntax', 'Which keyword is used to define a function in Python?', '', 'func', 'define', 'def', 'lambda', 'c'),
        ('PYTHON BASICS', 'String Length', "What does len('SkillPath') return?", '', '8', '9', '10', 'Error', 'b'),
        ('PYTHON BASICS', 'Sets & Uniqueness', 'Which data structure stores unique, unordered elements?', '', 'list', 'tuple', 'set', 'string', 'c'),
        ('PYTHON BASICS', 'Floor Division', 'What is the result of 7 // 2 in Python 3?', '', '3.5', '3', '4', '1', 'b'),
        ('PYTHON BASICS', 'Comments', 'How do you start a single-line comment in Python?', '', '//', '/*', '#', '--', 'c'),
        ('PYTHON BASICS', 'List Methods', 'Which method adds a single item to the end of a list?', '', 'push()', 'insert()', 'append()', 'extend()', 'c'),
        ('PYTHON BASICS', 'Truthiness', 'What is the output of bool([]) in Python?', '', 'True', 'False', 'None', 'TypeError', 'b'),
        ('PYTHON BASICS', 'Dictionary KeyError Handling & .get()', "Which exception is raised when accessing a missing dictionary key with d['missing']?", '', 'IndexError', 'ValueError', 'KeyError', 'AttributeError', 'c'),
        ('PYTHON BASICS', 'Ranges', 'What does range(3) generate when converted to a list?', '', '[1, 2, 3]', '[0, 1, 2]', '[0, 1, 2, 3]', '[1, 2]', 'b'),
    ]
    for idx, (sec, sub, prompt, code, oa, ob, oc, od, ans) in enumerate(oop_qs, start=1):
        Question.objects.create(
            is_entry_test=False,
            topic=t_oop,
            section_label=sec,
            subtopic_label=sub,
            prompt=prompt,
            code_snippet=code,
            option_a=oa,
            option_b=ob,
            option_c=oc,
            option_d=od,
            correct_option=ans,
            order=idx,
        )

    # 6. Demo Users (Candidate, Verified Employer, Pending Employers, Admin)
    ananya = User.objects.create_user(username='ananya@skillpath.dev', email='ananya@skillpath.dev', password='password123')
    ananya_prof = UserProfile.objects.create(
        user=ananya,
        role='candidate',
        email_verified=True,
        full_name='Ananya Sharma',
        college='Sri Venkateswara College of Engineering',
        graduation_year='CSE · Batch 2026',
        entry_test_score=78,
        entry_test_taken_at=timezone.now() - timedelta(days=10),
        target_role=role_backend,
    )

    karthik = User.objects.create_user(username='karthik@skillpath.dev', email='karthik@skillpath.dev', password='password123')
    UserProfile.objects.create(
        user=karthik,
        role='candidate',
        email_verified=True,
        full_name='Karthik Reddy',
        college='NIT Warangal',
        graduation_year='CSE · Batch 2026',
        entry_test_score=84,
        entry_test_taken_at=timezone.now() - timedelta(days=12),
        target_role=role_backend,
    )

    priya = User.objects.create_user(username='priya@skillpath.dev', email='priya@skillpath.dev', password='password123')
    UserProfile.objects.create(
        user=priya,
        role='candidate',
        email_verified=True,
        full_name='Priya Deshmukh',
        college='COEP Pune',
        graduation_year='IT · Batch 2026',
        entry_test_score=72,
        entry_test_taken_at=timezone.now() - timedelta(days=8),
        target_role=role_backend,
    )

    # Verified skills for Ananya (4 core backend skills verified; REST APIs is active next!)
    for topic, score in [(t_oop, 88), (t_sql, 82), (t_django, 76), (t_git, 91)]:
        VerifiedSkill.objects.create(user=ananya, topic=topic, skill_name=topic.skill_tag, best_score=score)
    for topic, score in [(t_oop, 92), (t_sql, 86), (t_django, 84), (t_git, 89), (t_rest, 85)]:
        VerifiedSkill.objects.create(user=karthik, topic=topic, skill_name=topic.skill_tag, best_score=score)
    for topic, score in [(t_oop, 80), (t_sql, 75), (t_django, 74)]:
        VerifiedSkill.objects.create(user=priya, topic=topic, skill_name=topic.skill_tag, best_score=score)

    # Mark first 2 resources done on REST APIs for Ananya
    for res in created_rest_res[:2]:
        ResourceProgress.objects.create(user=ananya, resource=res, completed=True)

    # Verified Professional: Rohan Kulkarni
    rohan = User.objects.create_user(username='rohan@finedgelabs.com', email='rohan@finedgelabs.com', password='password123')
    UserProfile.objects.create(
        user=rohan,
        role='professional',
        email_verified=True,
        full_name='Rohan Kulkarni',
        company_name='FinEdge Labs',
        company_website='https://finedgelabs.com',
        linkedin_url='https://linkedin.com/in/rohan-kulkarni',
        work_email='rohan@finedgelabs.com',
        verification_status='approved',
        can_hire=True,
        can_post_tasks=True,
        requested_at=timezone.now() - timedelta(days=14),
    )

    # Pending Professionals for Admin Queue
    vikram = User.objects.create_user(username='vikram@cloudnest.io', email='vikram@cloudnest.io', password='password123')
    UserProfile.objects.create(
        user=vikram,
        role='professional',
        email_verified=True,
        full_name='Vikram Mehta',
        company_name='CloudNest',
        company_website='https://cloudnest.io',
        linkedin_url='https://linkedin.com/in/vikram-mehta',
        work_email='vikram@cloudnest.io',
        professional_bio='Engineering Lead looking to hire 2 Django backend interns and contribute practice API tasks.',
        verification_status='pending',
        can_hire=False,
        can_post_tasks=False,
        requested_at=timezone.now() - timedelta(days=2),
    )

    neha = User.objects.create_user(username='neha.kapoor.hr@gmail.com', email='neha.kapoor.hr@gmail.com', password='password123')
    UserProfile.objects.create(
        user=neha,
        role='professional',
        email_verified=True,
        full_name='Neha Kapoor',
        company_name='ScaleGrid',
        company_website='https://scalegrid.dev',
        linkedin_url='https://linkedin.com/in/neha-kapoor-hr',
        work_email='neha.kapoor.hr@gmail.com',
        professional_bio='Talent Partner hiring distributed Python engineers.',
        verification_status='pending',
        can_hire=False,
        can_post_tasks=False,
        requested_at=timezone.now() - timedelta(days=1),
    )

    # Admin: Meera Nair
    admin_user = User.objects.create_user(username='admin@skillpath.dev', email='admin@skillpath.dev', password='password123', is_staff=True, is_superuser=True)
    UserProfile.objects.create(
        user=admin_user,
        role='admin',
        email_verified=True,
        full_name='Meera Nair',
    )

    # 7. Job Postings
    job1 = JobPosting.objects.create(
        posted_by=rohan,
        title='Junior Python Developer',
        company_name='FinEdge Labs',
        opportunity_type='job',
        location='Bengaluru',
        work_mode='hybrid',
        openings=2,
        compensation='₹6.0 – ₹8.5 LPA',
        deadline=date.today() + timedelta(days=14),
        experience_label='0–1 years experience',
        description='Build high-reliability Python backend services, relational data models, and payment reconciliation pipelines with Django and PostgreSQL.',
        mandatory_skills=['Python Data Structures & OOP', 'SQL Queries, Joins & Indexing', 'Django Models, ORM & Views', 'Git Workflows & Linux CLI'],
        preferred_skills=['REST APIs with Django & FastAPI'],
        status='published',
    )
    job2 = JobPosting.objects.create(
        posted_by=rohan,
        title='Python Automation Intern',
        company_name='NorthStar Systems',
        opportunity_type='internship',
        location='Remote',
        work_mode='remote',
        openings=3,
        compensation='₹22,000 / month',
        deadline=date.today() + timedelta(days=10),
        experience_label='Students & fresh graduates',
        description='Develop Python automation scripts, scheduled data checks, and SQL validation tooling for internal engineering workflows.',
        mandatory_skills=['Python Data Structures & OOP', 'SQL Queries, Joins & Indexing', 'Git Workflows & Linux CLI'],
        preferred_skills=['Automated Testing with Pytest'],
        status='published',
    )
    job3 = JobPosting.objects.create(
        posted_by=admin_user,
        title='Graduate Backend Engineer',
        company_name='MetricFlow',
        opportunity_type='job',
        location='Hyderabad',
        work_mode='onsite',
        openings=2,
        compensation='₹7.0 LPA',
        deadline=date.today() + timedelta(days=18),
        experience_label='2026 Graduates',
        description='Curated verified opening from MetricFlow engineering careers. Work on Django services and SQL query optimization.',
        mandatory_skills=['Python Data Structures & OOP', 'Django Models, ORM & Views', 'SQL Queries, Joins & Indexing'],
        preferred_skills=['Git Workflows & Linux CLI'],
        is_external_curated=True,
        external_url='https://careers.example.com/metricflow-backend',
        status='published',
    )
    job4 = JobPosting.objects.create(
        posted_by=rohan,
        title='Django Backend Intern',
        company_name='CloudNest',
        opportunity_type='internship',
        location='Remote',
        work_mode='remote',
        openings=2,
        compensation='₹25,000 / month',
        deadline=date.today() + timedelta(days=12),
        experience_label='0–1 years experience',
        description="Join CloudNest's backend engineering team to build RESTful APIs in Django and FastAPI, optimize PostgreSQL queries, and write automated pytest integration tests.",
        mandatory_skills=['Python Data Structures & OOP', 'Django Models, ORM & Views', 'SQL Queries, Joins & Indexing', 'REST APIs with Django & FastAPI'],
        preferred_skills=['Git Workflows & Linux CLI'],
        status='published',
    )
    job5 = JobPosting.objects.create(
        posted_by=rohan,
        title='Distributed Python Engineer',
        company_name='ScaleGrid',
        opportunity_type='job',
        location='Bengaluru',
        work_mode='onsite',
        openings=1,
        compensation='₹10.0 – ₹14.0 LPA',
        deadline=date.today() + timedelta(days=25),
        experience_label='1–2 years experience',
        description='Architect distributed task queues with Celery, Redis caching layers, and containerized microservices.',
        mandatory_skills=['Python Data Structures & OOP', 'REST APIs with Django & FastAPI', 'Celery Queues & Redis Caching', 'Docker & Production Deployment'],
        preferred_skills=['Automated Testing with Pytest'],
        status='published',
    )
    # Pending & Draft postings for Professional & Admin queues
    JobPosting.objects.create(
        posted_by=rohan,
        title='Python QA Automation Engineer',
        company_name='FinEdge Labs',
        opportunity_type='job',
        location='Bengaluru',
        work_mode='onsite',
        openings=2,
        compensation='₹5.5 – ₹7.0 LPA',
        deadline=date.today() + timedelta(days=27),
        description='Build automated pytest regression suites for backend REST APIs.',
        mandatory_skills=['Python Data Structures & OOP', 'Automated Testing with Pytest', 'REST APIs with Django & FastAPI'],
        preferred_skills=['Git Workflows & Linux CLI'],
        status='pending',
    )
    JobPosting.objects.create(
        posted_by=rohan,
        title='API Integration Intern (Draft)',
        company_name='FinEdge Labs',
        opportunity_type='internship',
        location='Remote',
        work_mode='remote',
        openings=1,
        compensation='₹20,000 / month',
        description='Draft opening for API webhook integration.',
        mandatory_skills=['Python Data Structures & OOP', 'REST APIs with Django & FastAPI'],
        preferred_skills=[],
        status='draft',
    )

    # 8. Applications & History
    app1 = JobApplication.objects.create(
        job=job1,
        candidate=ananya,
        status='interview',
        match_score=92,
        interview_date=date.today() + timedelta(days=2),
        interview_mode='Video Call',
        note='Technical Round 1 with backend lead.',
    )
    ApplicationHistoryEvent.objects.create(application=app1, title='Application Submitted', detail='All 4 mandatory skills verified')
    ApplicationHistoryEvent.objects.create(application=app1, title='Shortlisted by Hiring Team', detail='92% Skill Match')
    ApplicationHistoryEvent.objects.create(application=app1, title='Interview Scheduled', detail='Technical Round 1 · Video Call')

    app2 = JobApplication.objects.create(
        job=job2,
        candidate=ananya,
        status='shortlisted',
        match_score=88,
    )
    ApplicationHistoryEvent.objects.create(application=app2, title='Application Submitted', detail='All 3 mandatory skills verified')
    ApplicationHistoryEvent.objects.create(application=app2, title='Shortlisted by Hiring Team', detail='88% Skill Match')

    app3 = JobApplication.objects.create(
        job=job3,
        candidate=ananya,
        status='applied',
        match_score=85,
        is_external=True,
    )
    ApplicationHistoryEvent.objects.create(application=app3, title='External Application Logged', detail='MetricFlow · External official link')

    # Additional applicants on job1 for Rohan's pipeline
    app_k = JobApplication.objects.create(job=job1, candidate=karthik, status='shortlisted', match_score=96)
    ApplicationHistoryEvent.objects.create(application=app_k, title='Application Submitted', detail='All 4 mandatory skills verified')
    ApplicationHistoryEvent.objects.create(application=app_k, title='Shortlisted by Hiring Team', detail='96% Skill Match')

    app_p = JobApplication.objects.create(job=job1, candidate=priya, status='applied', match_score=75)
    ApplicationHistoryEvent.objects.create(application=app_p, title='Application Submitted', detail='3 of 4 mandatory skills verified')

    # 9. Audit Logs
    AuditLog.objects.create(actor='Meera Nair', action='Approved Hiring & Task Posting capability for Rohan Kulkarni (FinEdge Labs)')
    AuditLog.objects.create(actor='Meera Nair', action='Rejected posting "Paid Python Bootcamp Role" (Candidate fee policy violation)')
