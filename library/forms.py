from datetime import timedelta

from django import forms
from django.utils import timezone

from .models import Book, IssueRecord, Member


def _apply_bootstrap_classes(fields):
    """Apply consistent Bootstrap 5 form classes to all fields in a form."""
    for field in fields.values():
        widget = field.widget
        if isinstance(widget, forms.Select):
            css_class = 'form-select'
        else:
            css_class = 'form-control'
        existing = widget.attrs.get('class', '')
        widget.attrs['class'] = f'{existing} {css_class}'.strip()


class BookForm(forms.ModelForm):
    """Form for creating and updating books with stock validation."""

    available_quantity = forms.IntegerField(
        min_value=0,
        required=False,
        help_text='Leave blank when adding a book to match total quantity.',
    )

    class Meta:
        model = Book
        fields = ['title', 'author', 'isbn', 'quantity', 'available_quantity']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Clean Code'}),
            'author': forms.TextInput(attrs={'placeholder': 'e.g. Robert C. Martin'}),
            'isbn': forms.TextInput(attrs={'placeholder': 'e.g. 9780132350884'}),
            'quantity': forms.NumberInput(attrs={'min': 0}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _apply_bootstrap_classes(self.fields)

    def clean_isbn(self):
        isbn = self.cleaned_data['isbn'].strip()
        if not isbn:
            raise forms.ValidationError('ISBN cannot be blank.')
        return isbn

    def clean(self):
        cleaned_data = super().clean()
        quantity = cleaned_data.get('quantity')
        available = cleaned_data.get('available_quantity')

        if quantity is None:
            return cleaned_data

        active_issued = 0
        if self.instance and self.instance.pk:
            active_issued = self.instance.issue_records.filter(
                status=IssueRecord.STATUS_ISSUED
            ).count()
            if quantity < active_issued:
                self.add_error(
                    'quantity',
                    f'Total quantity cannot be less than currently issued copies ({active_issued}).',
                )

        if available is None:
            available = max(quantity - active_issued, 0)
            cleaned_data['available_quantity'] = available
        elif available > quantity:
            self.add_error(
                'available_quantity',
                'Available quantity cannot exceed total quantity.',
            )

        return cleaned_data


class MemberForm(forms.ModelForm):
    """Form for registering and updating library members."""

    class Meta:
        model = Member
        fields = ['full_name', 'email', 'phone', 'address']
        widgets = {
            'full_name': forms.TextInput(attrs={'placeholder': 'e.g. Asha Verma'}),
            'email': forms.EmailInput(attrs={'placeholder': 'e.g. asha@example.com'}),
            'phone': forms.TextInput(attrs={'placeholder': 'e.g. +1 555-0142'}),
            'address': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Street, City, Postal Code'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _apply_bootstrap_classes(self.fields)

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        digits = [ch for ch in phone if ch.isdigit()]
        if len(digits) < 7:
            raise forms.ValidationError('Enter a valid phone number with at least 7 digits.')
        return phone


class BookChoiceField(forms.ModelChoiceField):
    """Displays stock availability directly inside the book dropdown."""

    def label_from_instance(self, obj):
        return f'{obj.title} — {obj.author} ({obj.available_quantity}/{obj.quantity} available)'


class IssueBookForm(forms.ModelForm):
    """Form for issuing a book to a registered library member."""

    book = BookChoiceField(queryset=Book.objects.order_by('title'))

    class Meta:
        model = IssueRecord
        fields = ['book', 'member', 'due_date']
        widgets = {
            'due_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['member'].queryset = Member.objects.order_by('full_name')
        if not self.initial.get('due_date') and not self.is_bound:
            self.initial['due_date'] = timezone.localdate() + timedelta(days=14)
        _apply_bootstrap_classes(self.fields)

    def clean_book(self):
        book = self.cleaned_data['book']
        if book.available_quantity < 1:
            raise forms.ValidationError(
                f'"{book.title}" has no copies available to issue right now.'
            )
        return book

    def clean_due_date(self):
        due_date = self.cleaned_data['due_date']
        if due_date < timezone.localdate():
            raise forms.ValidationError('Due date cannot be in the past.')
        return due_date
