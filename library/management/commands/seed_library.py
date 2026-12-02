from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from library.models import Book, IssueRecord, Member


class Command(BaseCommand):
    help = 'Populate the database with sample books, members, and issue history.'

    @transaction.atomic
    def handle(self, *args, **options):
        if Book.objects.exists() or Member.objects.exists():
            self.stdout.write(
                self.style.WARNING('Database already contains data. Skipping seed.')
            )
            return

        books = [
            Book.objects.create(
                title='Clean Code',
                author='Robert C. Martin',
                isbn='9780132350884',
                quantity=4,
                available_quantity=3,
            ),
            Book.objects.create(
                title='Python Crash Course',
                author='Eric Matthes',
                isbn='9781718502703',
                quantity=3,
                available_quantity=2,
            ),
            Book.objects.create(
                title='Django for Beginners',
                author='William S. Vincent',
                isbn='9781735467207',
                quantity=5,
                available_quantity=5,
            ),
            Book.objects.create(
                title='The Pragmatic Programmer',
                author='David Thomas & Andrew Hunt',
                isbn='9780135957059',
                quantity=2,
                available_quantity=2,
            ),
            Book.objects.create(
                title='Designing Data-Intensive Applications',
                author='Martin Kleppmann',
                isbn='9781449373320',
                quantity=1,
                available_quantity=0,
            ),
        ]

        members = [
            Member.objects.create(
                full_name='Asha Verma',
                email='asha.verma@example.com',
                phone='+1 555-0101',
                address='101 Maple Street, Springfield',
            ),
            Member.objects.create(
                full_name='Rohan Mehta',
                email='rohan.mehta@example.com',
                phone='+1 555-0102',
                address='204 Oak Avenue, Rivertown',
            ),
            Member.objects.create(
                full_name='Elena Rostova',
                email='elena.rostova@example.com',
                phone='+1 555-0103',
                address='88 Pine Road, Lakewood',
            ),
        ]

        today = timezone.localdate()

        # Active issued record (Clean Code: 4 -> 3 available)
        IssueRecord.objects.create(
            book=books[0],
            member=members[0],
            issue_date=today - timedelta(days=3),
            due_date=today + timedelta(days=11),
            status=IssueRecord.STATUS_ISSUED,
        )

        # Active overdue record (Python Crash Course: 3 -> 2 available)
        IssueRecord.objects.create(
            book=books[1],
            member=members[1],
            issue_date=today - timedelta(days=20),
            due_date=today - timedelta(days=6),
            status=IssueRecord.STATUS_ISSUED,
        )

        # Active issued record exhausting single copy (DDIA: 1 -> 0 available)
        IssueRecord.objects.create(
            book=books[4],
            member=members[2],
            issue_date=today - timedelta(days=2),
            due_date=today + timedelta(days=12),
            status=IssueRecord.STATUS_ISSUED,
        )

        # Completed returned record (Django for Beginners: 5/5 available)
        IssueRecord.objects.create(
            book=books[2],
            member=members[0],
            issue_date=today - timedelta(days=18),
            due_date=today - timedelta(days=4),
            return_date=today - timedelta(days=5),
            status=IssueRecord.STATUS_RETURNED,
        )

        self.stdout.write(
            self.style.SUCCESS(
                'Seeded 5 books, 3 members, and 4 issue/return records successfully.'
            )
        )
