from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import BookForm, IssueBookForm, MemberForm
from .models import Book, IssueRecord, Member


def dashboard(request):
    """Display library overview metrics and the most recent issue activity."""
    totals = Book.objects.aggregate(
        total_copies=Sum('quantity'),
        available_copies=Sum('available_quantity'),
    )
    today = timezone.localdate()
    context = {
        'total_titles': Book.objects.count(),
        'total_copies': totals['total_copies'] or 0,
        'available_copies': totals['available_copies'] or 0,
        'total_members': Member.objects.count(),
        'active_issues': IssueRecord.objects.filter(
            status=IssueRecord.STATUS_ISSUED
        ).count(),
        'overdue_issues': IssueRecord.objects.filter(
            status=IssueRecord.STATUS_ISSUED,
            due_date__lt=today,
        ).count(),
        'recent_records': IssueRecord.objects.select_related('book', 'member')[:6],
    }
    return render(request, 'library/dashboard.html', context)


def book_list(request):
    """List all books with optional search by title, author, or ISBN."""
    query = request.GET.get('q', '').strip()
    books = Book.objects.all()
    if query:
        books = books.filter(
            Q(title__icontains=query)
            | Q(author__icontains=query)
            | Q(isbn__icontains=query)
        )
    return render(
        request,
        'library/book_list.html',
        {'books': books, 'query': query},
    )


def book_create(request):
    """Create a new book record."""
    if request.method == 'POST':
        form = BookForm(request.POST)
        if form.is_valid():
            book = form.save()
            messages.success(request, f'Book "{book.title}" was added successfully.')
            return redirect('library:book_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = BookForm()
    return render(
        request,
        'library/book_form.html',
        {'form': form, 'page_title': 'Add New Book', 'submit_label': 'Save Book'},
    )


def book_update(request, pk):
    """Update an existing book record."""
    book = get_object_or_404(Book, pk=pk)
    if request.method == 'POST':
        form = BookForm(request.POST, instance=book)
        if form.is_valid():
            book = form.save()
            messages.success(request, f'Book "{book.title}" was updated successfully.')
            return redirect('library:book_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = BookForm(instance=book)
    return render(
        request,
        'library/book_form.html',
        {
            'form': form,
            'book': book,
            'page_title': f'Edit Book: {book.title}',
            'submit_label': 'Update Book',
        },
    )


@require_POST
def book_delete(request, pk):
    """Delete a book if no copies are currently issued."""
    book = get_object_or_404(Book, pk=pk)
    if book.issue_records.filter(status=IssueRecord.STATUS_ISSUED).exists():
        messages.error(
            request,
            f'Cannot delete "{book.title}" because one or more copies are currently issued.',
        )
        return redirect('library:book_list')

    title = book.title
    book.delete()
    messages.success(request, f'Book "{title}" was deleted.')
    return redirect('library:book_list')


def member_list(request):
    """List registered library members with active borrowed counts."""
    query = request.GET.get('q', '').strip()
    members = Member.objects.annotate(
        active_loans=Count(
            'issue_records',
            filter=Q(issue_records__status=IssueRecord.STATUS_ISSUED),
        )
    )
    if query:
        members = members.filter(
            Q(full_name__icontains=query)
            | Q(email__icontains=query)
            | Q(phone__icontains=query)
        )
    return render(
        request,
        'library/member_list.html',
        {'members': members, 'query': query},
    )


def member_create(request):
    """Register a new library member."""
    if request.method == 'POST':
        form = MemberForm(request.POST)
        if form.is_valid():
            member = form.save()
            messages.success(
                request,
                f'Member "{member.full_name}" was registered successfully.',
            )
            return redirect('library:member_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = MemberForm()
    return render(
        request,
        'library/member_form.html',
        {
            'form': form,
            'page_title': 'Register New Member',
            'submit_label': 'Register Member',
        },
    )


def member_update(request, pk):
    """Update an existing library member's details."""
    member = get_object_or_404(Member, pk=pk)
    if request.method == 'POST':
        form = MemberForm(request.POST, instance=member)
        if form.is_valid():
            member = form.save()
            messages.success(
                request,
                f'Member "{member.full_name}" was updated successfully.',
            )
            return redirect('library:member_list')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = MemberForm(instance=member)
    return render(
        request,
        'library/member_form.html',
        {
            'form': form,
            'member': member,
            'page_title': f'Edit Member: {member.full_name}',
            'submit_label': 'Update Member',
        },
    )


@require_POST
def member_delete(request, pk):
    """Delete a member if they have no unreturned books."""
    member = get_object_or_404(Member, pk=pk)
    if member.issue_records.filter(status=IssueRecord.STATUS_ISSUED).exists():
        messages.error(
            request,
            f'Cannot delete "{member.full_name}" because they still have unreturned books.',
        )
        return redirect('library:member_list')

    name = member.full_name
    member.delete()
    messages.success(request, f'Member "{name}" was deleted.')
    return redirect('library:member_list')


def issue_book(request):
    """Issue a book copy to a registered member and decrement available stock."""
    initial = {}
    book_id = request.GET.get('book')
    if book_id:
        initial['book'] = book_id

    if request.method == 'POST':
        form = IssueBookForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                book = Book.objects.select_for_update().get(
                    pk=form.cleaned_data['book'].pk
                )
                if book.available_quantity < 1:
                    messages.error(
                        request,
                        f'"{book.title}" has no available copies left to issue.',
                    )
                    return render(request, 'library/issue_form.html', {'form': form})

                book.available_quantity -= 1
                book.save(update_fields=['available_quantity'])

                record = form.save(commit=False)
                record.issue_date = timezone.localdate()
                record.status = IssueRecord.STATUS_ISSUED
                record.save()

            messages.success(
                request,
                f'Issued "{record.book.title}" to {record.member.full_name}.',
            )
            return redirect('library:issue_history')
        messages.error(request, 'Could not issue book. Please check the form errors.')
    else:
        form = IssueBookForm(initial=initial)

    return render(request, 'library/issue_form.html', {'form': form})


@require_POST
def return_book(request, pk):
    """Mark an issued book record as returned and increment available stock."""
    with transaction.atomic():
        record = get_object_or_404(
            IssueRecord.objects.select_for_update().select_related('book', 'member'),
            pk=pk,
        )
        if record.status == IssueRecord.STATUS_RETURNED:
            messages.error(
                request,
                f'"{record.book.title}" for {record.member.full_name} was already returned.',
            )
            return redirect('library:issue_history')

        book = Book.objects.select_for_update().get(pk=record.book_id)
        record.status = IssueRecord.STATUS_RETURNED
        record.return_date = timezone.localdate()
        record.save(update_fields=['status', 'return_date'])

        if book.available_quantity < book.quantity:
            book.available_quantity += 1
            book.save(update_fields=['available_quantity'])

    messages.success(
        request,
        f'Returned "{record.book.title}" from {record.member.full_name}.',
    )
    return redirect('library:issue_history')


def issue_history(request):
    """Display issue and return history with optional status and text filtering."""
    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

    records = IssueRecord.objects.select_related('book', 'member')
    if status_filter in (IssueRecord.STATUS_ISSUED, IssueRecord.STATUS_RETURNED):
        records = records.filter(status=status_filter)
    if query:
        records = records.filter(
            Q(book__title__icontains=query)
            | Q(book__isbn__icontains=query)
            | Q(member__full_name__icontains=query)
        )

    return render(
        request,
        'library/issue_history.html',
        {
            'records': records,
            'status_filter': status_filter,
            'query': query,
        },
    )
