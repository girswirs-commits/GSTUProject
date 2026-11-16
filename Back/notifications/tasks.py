"""Повторяемые фоновые переходы через общие транзакционные операции."""
from django.utils import timezone
from bookings.models import LoanJournal
from bookings.services import transition_booking


def expire_no_show_bookings():
    ids = LoanJournal.objects.filter(status='reserved', start_time__date__lt=timezone.localdate()).values_list('pk', flat=True)
    for pk in list(ids):
        transition_booking(pk, actor=None, action='auto_cancel')


def block_overdue_users():
    ids = LoanJournal.objects.filter(status='issued', due_time__lt=timezone.now()).values_list('pk', flat=True)
    for pk in list(ids):
        transition_booking(pk, actor=None, action='overdue')
