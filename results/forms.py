import time

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.utils import OperationalError

from .models import Candidate, ElectionList, Station, StationCandidateResult, StationListResult

User = get_user_model()

LOCK_ERROR_SNIPPETS = ('database is locked', 'database table is locked')


def save_with_lock_retry(operation, retries=5, base_delay=0.05):
    """
    SQLite serializes writes; retry a few times when another request is writing.
    """
    for attempt in range(retries):
        try:
            with transaction.atomic():
                return operation()
        except OperationalError as exc:
            message = str(exc).lower()
            if not any(snippet in message for snippet in LOCK_ERROR_SNIPPETS):
                raise
            if attempt == retries - 1:
                raise
            time.sleep(base_delay * (attempt + 1))


class BaseResultForm(forms.Form):
    station_code = forms.CharField(
        label='Station Code',
        help_text='Example: 138101-05 or 138101 (center) + station number',
    )
    votes = forms.IntegerField(min_value=0)

    def clean_station_code(self):
        raw_code = self.cleaned_data['station_code'].strip()
        normalized = raw_code.replace('_', '-')
        digits_only = ''.join(ch for ch in normalized if ch.isdigit())
        center_code = ''
        suffix = ''
        if '-' in normalized:
            parts = normalized.split('-', 1)
            center_code = ''.join(ch for ch in parts[0] if ch.isdigit())
            suffix = ''.join(ch for ch in parts[1] if ch.isdigit())
        elif len(digits_only) > 6:
            center_code = digits_only[:6]
            suffix = digits_only[6:]
        if not center_code or not suffix:
            raise ValidationError('Please include a station suffix like 01.')
        composite = f'{int(center_code):06d}{int(suffix):02d}'
        station = (
            Station.objects.filter(code=composite)
            .select_related('polling_center')
            .first()
        )
        if not station:
            raise ValidationError('Unknown station code.')
        self.cleaned_data['station'] = station
        return station


class ListResultEntryForm(BaseResultForm):
    list_number = forms.IntegerField(label='List Number', min_value=1)

    def clean_list_number(self):
        number = self.cleaned_data['list_number']
        try:
            election_list = ElectionList.objects.get(list_number=number)
        except ElectionList.DoesNotExist as exc:
            raise ValidationError('Unknown list number for Kirkuk.') from exc
        self.cleaned_data['election_list'] = election_list
        return number

    def save(self):
        station = self.cleaned_data['station']
        election_list = self.cleaned_data['election_list']
        votes = self.cleaned_data['votes']

        def op():
            return StationListResult.objects.update_or_create(
                station=station, election_list=election_list, defaults={'votes': votes}
            )

        result, _ = save_with_lock_retry(op)
        return result


class CandidateResultEntryForm(BaseResultForm):
    list_number = forms.IntegerField(label='List Number', min_value=1)
    candidate_sequence = forms.IntegerField(label='Candidate Order', min_value=1)

    def clean(self):
        cleaned_data = super().clean()
        station = cleaned_data.get('station')
        list_number = cleaned_data.get('list_number')
        sequence = cleaned_data.get('candidate_sequence')
        if not all([station, list_number, sequence]):
            return cleaned_data
        try:
            election_list = ElectionList.objects.get(list_number=list_number)
        except ElectionList.DoesNotExist as exc:
            raise ValidationError('Unknown list number for Kirkuk.') from exc
        try:
            candidate = election_list.candidates.get(sequence_number=sequence)
        except Candidate.DoesNotExist as exc:
            raise ValidationError('Candidate number not found in that list.') from exc
        cleaned_data['candidate'] = candidate
        cleaned_data['election_list'] = election_list
        return cleaned_data

    def save(self):
        station = self.cleaned_data['station']
        candidate = self.cleaned_data['candidate']
        votes = self.cleaned_data['votes']

        def op():
            return StationCandidateResult.objects.update_or_create(
                station=station, candidate=candidate, defaults={'votes': votes}
            )

        result, _ = save_with_lock_retry(op)
        return result


class UserInviteForm(forms.Form):
    ROLE_CHOICES = (
        ('ADMIN', 'Admin (manage accounts & input)'),
        ('INPUTER', 'Inputer (add results)'),
        ('VIEWER', 'Viewer (view dashboards)'),
    )

    username = forms.CharField(max_length=150)
    password1 = forms.CharField(widget=forms.PasswordInput)
    password2 = forms.CharField(widget=forms.PasswordInput)
    role = forms.ChoiceField(choices=ROLE_CHOICES, initial='VIEWER')

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise ValidationError('Username already exists.')
        return username

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')
        if password1 and password2 and password1 != password2:
            raise ValidationError('Passwords do not match.')
        if password1:
            validate_password(password1)
        return cleaned_data

    ROLE_GROUP_MAP = {
        'ADMIN': 'Admin',
        'INPUTER': 'Inputer',
        'VIEWER': 'Viewer',
    }

    def save(self):
        user = User.objects.create_user(
            username=self.cleaned_data['username'],
            password=self.cleaned_data['password1'],
        )
        role = self.cleaned_data['role']
        group_name = self.ROLE_GROUP_MAP[role]
        group, _ = Group.objects.get_or_create(name=group_name)
        user.groups.add(group)
        if role == 'ADMIN':
            user.is_staff = True
            user.save(update_fields=['is_staff'])
        return user
