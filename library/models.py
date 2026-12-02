from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Book(models.Model):
    """Represents a book title in the library catalog and tracks its stock."""

    title = models.CharField(max_length=200)
    author = models.CharField(max_length=150)
    isbn = models.CharField(max_length=20, unique=True, verbose_name='ISBN')
    quantity = models.PositiveIntegerField(default=1)
    available_quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['title']

    def clean(self):
        if self.available_quantity > self.quantity:
            raise ValidationError(
                {'available_quantity': 'Available quantity cannot exceed total quantity.'}
            )

    def __str__(self):
        return f'{self.title} by {self.author} (ISBN: {self.isbn})'


class Member(models.Model):
    """Represents a registered library member who can borrow books."""

    full_name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20)
    address = models.TextField()
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['full_name']

    def __str__(self):
        return f'{self.full_name} ({self.email})'


class IssueRecord(models.Model):
    """Tracks each book issue and return transaction for a member."""

    STATUS_ISSUED = 'ISSUED'
    STATUS_RETURNED = 'RETURNED'
    STATUS_CHOICES = [
        (STATUS_ISSUED, 'Issued'),
        (STATUS_RETURNED, 'Returned'),
    ]

    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='issue_records',
    )
    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name='issue_records',
    )
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=STATUS_ISSUED,
    )

    class Meta:
        ordering = ['-issue_date', '-id']

    @property
    def is_overdue(self):
        return self.status == self.STATUS_ISSUED and self.due_date < timezone.localdate()

    def clean(self):
        if self.due_date and self.issue_date and self.due_date < self.issue_date:
            raise ValidationError({'due_date': 'Due date cannot be earlier than the issue date.'})

    def __str__(self):
        return f'{self.book.title} -> {self.member.full_name} ({self.get_status_display()})'
