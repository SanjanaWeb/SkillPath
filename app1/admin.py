from django.contrib import admin
from .models import (
    ApplicationHistoryEvent,
    AuditLog,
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


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'full_name', 'email_verified', 'verification_status', 'entry_test_score')
    list_filter = ('role', 'verification_status', 'email_verified')


@admin.register(TargetRole)
class TargetRoleAdmin(admin.ModelAdmin):
    list_display = ('title', 'slug', 'min_entry_score', 'order')


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ('title', 'role', 'order', 'is_required', 'pass_mark')
    list_filter = ('role', 'is_required')


@admin.register(TopicResource)
class TopicResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'topic', 'resource_type', 'is_broken_reported')


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('prompt', 'is_entry_test', 'topic', 'section_label', 'correct_option')
    list_filter = ('is_entry_test', 'topic')


@admin.register(VerifiedSkill)
class VerifiedSkillAdmin(admin.ModelAdmin):
    list_display = ('user', 'skill_name', 'best_score', 'verified_at')


@admin.register(JobPosting)
class JobPostingAdmin(admin.ModelAdmin):
    list_display = ('title', 'company_name', 'opportunity_type', 'work_mode', 'status', 'is_external_curated')
    list_filter = ('status', 'opportunity_type', 'work_mode')


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ('candidate', 'job', 'status', 'match_score', 'applied_at')
    list_filter = ('status',)


admin.site.register(ResourceProgress)
admin.site.register(TopicAssessmentAttempt)
admin.site.register(ApplicationHistoryEvent)
admin.site.register(AuditLog)
