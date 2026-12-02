from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Book, IssueRecord, Member


class LibraryManagementTests(TestCase):
    def setUp(self):
        self.book = Book.objects.create(
            title='Clean Code',
            author='Robert C. Martin',
            isbn='9780132350884',
            quantity=2,
            available_quantity=2,
        )
        self.empty_book = Book.objects.create(
            title='Design Patterns',
            author='Erich Gamma',
            isbn='9780201633610',
            quantity=1,
            available_quantity=0,
        )
        self.member = Member.objects.create(
            full_name='Asha Verma',
            email='asha@example.com',
            phone='555-0101',
            address='123 Main Street',
        )

    def test_all_pages_render_successfully(self):
        record = IssueRecord.objects.create(
            book=self.book,
            member=self.member,
            due_date=timezone.localdate() + timedelta(days=7),
        )
        urls = [
            reverse('library:dashboard'),
            reverse('library:book_list'),
            reverse('library:book_create'),
            reverse('library:book_update', args=[self.book.pk]),
            reverse('library:member_list'),
            reverse('library:member_create'),
            reverse('library:member_update', args=[self.member.pk]),
            reverse('library:issue_history'),
            f"{reverse('library:issue_history')}?status=ISSUED",
            reverse('library:issue_book'),
            f"{reverse('library:issue_book')}?book={self.book.pk}",
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f'Failed on {url}')
        self.assertIsNotNone(record.pk)

    def test_book_create_defaults_available_quantity(self):
        response = self.client.post(
            reverse('library:book_create'),
            {
                'title': 'Django for Beginners',
                'author': 'William S. Vincent',
                'isbn': '9781735467207',
                'quantity': 4,
                'available_quantity': '',
            },
        )
        self.assertRedirects(response, reverse('library:book_list'))
        created = Book.objects.get(isbn='9781735467207')
        self.assertEqual(created.quantity, 4)
        self.assertEqual(created.available_quantity, 4)

    def test_book_validation_rejects_available_gt_quantity(self):
        response = self.client.post(
            reverse('library:book_create'),
            {
                'title': 'Invalid Stock Book',
                'author': 'Test Author',
                'isbn': '9780000000001',
                'quantity': 2,
                'available_quantity': 5,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Available quantity cannot exceed total quantity.')
        self.assertFalse(Book.objects.filter(isbn='9780000000001').exists())

    def test_book_search_by_title_author_and_isbn(self):
        for term in ('Clean', 'Martin', '9780132350884'):
            response = self.client.get(reverse('library:book_list'), {'q': term})
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'Clean Code')
            self.assertNotContains(response, 'Design Patterns')

    def test_member_crud_flow(self):
        response = self.client.post(
            reverse('library:member_create'),
            {
                'full_name': 'Rohan Mehta',
                'email': 'rohan@example.com',
                'phone': '555-0199',
                'address': '45 Park Avenue',
            },
        )
        self.assertRedirects(response, reverse('library:member_list'))
        member = Member.objects.get(email='rohan@example.com')

        response = self.client.post(
            reverse('library:member_update', args=[member.pk]),
            {
                'full_name': 'Rohan K. Mehta',
                'email': 'rohan@example.com',
                'phone': '555-0199',
                'address': '46 Park Avenue',
            },
        )
        self.assertRedirects(response, reverse('library:member_list'))
        member.refresh_from_db()
        self.assertEqual(member.full_name, 'Rohan K. Mehta')

        response = self.client.post(reverse('library:member_delete', args=[member.pk]))
        self.assertRedirects(response, reverse('library:member_list'))
        self.assertFalse(Member.objects.filter(pk=member.pk).exists())

    def test_issue_and_return_book_updates_stock_and_prevents_double_return(self):
        due_date = (timezone.localdate() + timedelta(days=7)).isoformat()
        response = self.client.post(
            reverse('library:issue_book'),
            {
                'book': self.book.pk,
                'member': self.member.pk,
                'due_date': due_date,
            },
        )
        self.assertRedirects(response, reverse('library:issue_history'))

        self.book.refresh_from_db()
        self.assertEqual(self.book.available_quantity, 1)
        record = IssueRecord.objects.get(book=self.book, member=self.member)
        self.assertEqual(record.status, IssueRecord.STATUS_ISSUED)

        # Return the book
        response = self.client.post(reverse('library:return_book', args=[record.pk]))
        self.assertRedirects(response, reverse('library:issue_history'))

        self.book.refresh_from_db()
        record.refresh_from_db()
        self.assertEqual(self.book.available_quantity, 2)
        self.assertEqual(record.status, IssueRecord.STATUS_RETURNED)
        self.assertIsNotNone(record.return_date)

        # Attempt to return the same record a second time
        response = self.client.post(
            reverse('library:return_book', args=[record.pk]),
            follow=True,
        )
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_quantity, 2)
        self.assertContains(response, 'already returned')

    def test_prevent_issuing_unavailable_book(self):
        due_date = (timezone.localdate() + timedelta(days=7)).isoformat()
        response = self.client.post(
            reverse('library:issue_book'),
            {
                'book': self.empty_book.pk,
                'member': self.member.pk,
                'due_date': due_date,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'has no copies available')
        self.assertEqual(IssueRecord.objects.filter(book=self.empty_book).count(), 0)

    def test_delete_and_return_require_post(self):
        record = IssueRecord.objects.create(
            book=self.book,
            member=self.member,
            due_date=timezone.localdate() + timedelta(days=7),
        )
        self.assertEqual(
            self.client.get(reverse('library:book_delete', args=[self.book.pk])).status_code,
            405,
        )
        self.assertEqual(
            self.client.get(reverse('library:member_delete', args=[self.member.pk])).status_code,
            405,
        )
        self.assertEqual(
            self.client.get(reverse('library:return_book', args=[record.pk])).status_code,
            405,
        )

    def test_cannot_delete_book_or_member_with_active_issue(self):
        IssueRecord.objects.create(
            book=self.book,
            member=self.member,
            due_date=timezone.localdate() + timedelta(days=7),
            status=IssueRecord.STATUS_ISSUED,
        )
        book_resp = self.client.post(
            reverse('library:book_delete', args=[self.book.pk]), follow=True
        )
        self.assertContains(book_resp, 'Cannot delete')
        self.assertTrue(Book.objects.filter(pk=self.book.pk).exists())

        member_resp = self.client.post(
            reverse('library:member_delete', args=[self.member.pk]), follow=True
        )
        self.assertContains(member_resp, 'Cannot delete')
        self.assertTrue(Member.objects.filter(pk=self.member.pk).exists())
