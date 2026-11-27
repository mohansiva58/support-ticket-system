from django.db import models
from django.db.models import Q


class Category(models.TextChoices):
    BILLING = "billing", "Billing"
    TECHNICAL = "technical", "Technical"
    ACCOUNT = "account", "Account"
    GENERAL = "general", "General"


class Priority(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"
    CRITICAL = "critical", "Critical"


class Status(models.TextChoices):
    OPEN = "open", "Open"
    IN_PROGRESS = "in_progress", "In progress"
    RESOLVED = "resolved", "Resolved"
    CLOSED = "closed", "Closed"


class Ticket(models.Model):
    # Re-exported so callers can write Ticket.Category, Ticket.Priority, ...
    Category = Category
    Priority = Priority
    Status = Status

    title = models.CharField(max_length=200)
    description = models.TextField()
    # Defaults keep submission working when the LLM suggestion is unavailable.
    category = models.CharField(
        max_length=20, choices=Category.choices, default=Category.GENERAL
    )
    priority = models.CharField(
        max_length=20, choices=Priority.choices, default=Priority.MEDIUM
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["-created_at"], name="ticket_created_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=Category.values),
                name="ticket_category_valid",
            ),
            models.CheckConstraint(
                condition=Q(priority__in=Priority.values),
                name="ticket_priority_valid",
            ),
            models.CheckConstraint(
                condition=Q(status__in=Status.values),
                name="ticket_status_valid",
            ),
            models.CheckConstraint(
                condition=~Q(title=""),
                name="ticket_title_not_empty",
            ),
            models.CheckConstraint(
                condition=~Q(description=""),
                name="ticket_description_not_empty",
            ),
        ]

    def __str__(self):
        return f"#{self.pk} {self.title}"
