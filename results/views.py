from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Prefetch
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.template.response import TemplateResponse
from django.views.generic import TemplateView, View

from .forms import CandidateResultEntryForm, ListResultEntryForm, UserInviteForm
from django.db.models import Count, Sum

from .models import (
    Candidate,
    ElectionList,
    PollingCenter,
    Station,
    StationCandidateResult,
    StationListResult,
)
from .utils import totals_snapshot


def resolve_station_from_input(raw_code: str):
    if not raw_code:
        return None
    digits = ''.join(ch for ch in raw_code if ch.isdigit())
    if not digits:
        return None
    return (
        Station.objects.filter(code=digits)
        .select_related('polling_center')
        .first()
    )


class GroupRequiredMixin(UserPassesTestMixin):
    required_groups = ()
    raise_exception = True

    def test_func(self):
        user = self.request.user
        if not user.is_authenticated:
            return False
        if user.is_superuser:
            return True
        return user.groups.filter(name__in=self.required_groups).exists()


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'results/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        summary = totals_snapshot()
        recent_list = (
            StationListResult.objects.select_related('station', 'election_list')
            .order_by('-updated_at')[:8]
        )
        recent_candidate = (
            StationCandidateResult.objects.select_related('station', 'candidate')
            .order_by('-updated_at')[:8]
        )
        total_stations = Station.objects.count()
        stations_reporting = (
            StationListResult.objects.values('station').distinct().count()
            if total_stations
            else 0
        )
        list_leaderboard = []
        for row in summary['list_totals']:
            data = row.copy()
            data['chairs'] = '—'
            list_leaderboard.append(data)
        list_leaderboard = list_leaderboard[:15]

        candidate_leaderboard = (
            StationCandidateResult.objects.values(
                'candidate__full_name',
                'candidate__sequence_number',
                'candidate__election_list__list_number',
                'candidate__election_list__ballot_name',
            )
            .annotate(total_votes=Sum('votes'))
            .order_by('-total_votes')[:15]
        )

        schools_breakdown = (
            PollingCenter.objects.annotate(
                total_stations=Count('stations', distinct=True),
                reported_stations=Count(
                    'stations__list_results__id', distinct=True
                ),
            )
            .order_by('-reported_stations', '-total_stations')[:15]
        )

        context.update(
            {
                'summary': summary,
                'recent_list': recent_list,
                'recent_candidate': recent_candidate,
                'total_stations': total_stations,
                'stations_reporting': stations_reporting,
                'progress_pct': round(
                    stations_reporting / total_stations * 100, 1
                )
                if total_stations
                else 0,
                'list_leaderboard': list_leaderboard,
                'candidate_leaderboard': candidate_leaderboard,
                'schools_breakdown': schools_breakdown,
            }
        )
        return context


class ResultsPartialView(LoginRequiredMixin, TemplateView):
    template_name = 'results/partials/results_snapshot.html'

    def get_context_data(self, **kwargs):
        return {'summary': totals_snapshot()}


class InputerAccessMixin(GroupRequiredMixin):
    required_groups = ('Admin', 'Inputer')


class ResultEntryView(LoginRequiredMixin, InputerAccessMixin, TemplateView):
    template_name = 'results/entry.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['recent_updates'] = (
            StationListResult.objects.select_related('station', 'election_list')
            .order_by('-updated_at')[:10]
        )
        context['recent_candidate_updates'] = (
            StationCandidateResult.objects.select_related('station', 'candidate')
            .order_by('-updated_at')[:10]
        )
        return context


class UserManagementView(LoginRequiredMixin, GroupRequiredMixin, TemplateView):
    template_name = 'results/user_management.html'
    required_groups = ('Admin',)

    def get_context_data(self, **kwargs):
        from django.contrib.auth import get_user_model

        context = super().get_context_data(**kwargs)
        User = get_user_model()
        context['users'] = (
            User.objects.all()
            .prefetch_related('groups')
            .order_by('-is_superuser', 'username')
        )
        context.setdefault('form', UserInviteForm())
        return context

    def post(self, request, *args, **kwargs):
        form = UserInviteForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'Created user {user.username}.')
            return redirect('user-management')
        context = self.get_context_data(form=form)
        return self.render_to_response(context)


class ListPanelMixin:
    list_panel_template = 'results/partials/list_panel.html'

    def template_name_list_panel(self):
        return self.list_panel_template

    def build_list_context(
        self,
        station,
        election_list,
        status_message=None,
        errors=None,
        list_result=None,
        preview_candidate=None,
        preview_sequence='',
        draft_candidate_votes='',
        preview_error=None,
    ):
        if station and election_list and list_result is None:
            list_result = (
                StationListResult.objects.filter(
                    station=station, election_list=election_list
                )
                .select_related('station__polling_center', 'election_list')
                .first()
            )
        saved_candidates = (
            StationCandidateResult.objects.filter(
                station=station, candidate__election_list=election_list
            )
            .select_related('candidate')
            .order_by('candidate__sequence_number')
            if station and election_list
            else []
        )
        context = {
            'station': station,
            'election_list': election_list,
            'result': list_result,
            'status_message': status_message,
            'errors': errors,
            'saved_candidates': saved_candidates,
            'preview_candidate': preview_candidate,
            'preview_sequence': preview_sequence,
            'draft_candidate_votes': draft_candidate_votes,
            'preview_error': preview_error,
        }
        return context

    def render_list_panel(
        self, request, station, election_list, status_message=None, errors=None
    ):
        context = self.build_list_context(
            station, election_list, status_message=status_message, errors=errors
        )
        return TemplateResponse(
            request,
            self.template_name_list_panel(),
            context,
        )

    def render_list_errors(
        self, request, errors, station=None, election_list=None
    ):
        return self.render_list_panel(
            request, station, election_list, errors=errors
        )


class StationLookupView(LoginRequiredMixin, View):
    template_name = 'results/partials/station_card.html'

    def get(self, request, *args, **kwargs):
        code = request.GET.get('station_code', '').strip()
        station = self._find_station(code)
        center = station.polling_center if station else self._find_center(code)
        station_options_html = ''
        if center:
            stations = (
                Station.objects.filter(polling_center=center)
                .select_related('polling_center')
                .annotate(reported=Count('list_results', distinct=True))
                .order_by('number')
            )
            station_options_html = render_to_string(
                'results/partials/station_select_options.html',
                {'stations': stations, 'active_station': station},
                request=request,
            )
        error = None
        if not station and not center:
            error = 'أدخل رمز المدرسة (مثال: 138101) أو رمز المحطة الكامل.' if not code else 'لم يتم العثور على المدرسة أو المحطة المطلوبة.'
        list_panels_html = ''
        return TemplateResponse(
            request,
            self.template_name,
            {
                'station': station,
                'center': center,
                'error': error,
                'list_panels_html': list_panels_html,
                'station_options_html': station_options_html,
            },
        )

    def _find_station(self, code):
        if not code:
            return None
        normalized = code.replace('_', '-')
        digits_only = ''.join(ch for ch in normalized if ch.isdigit())
        center = ''
        suffix = ''
        if '-' in normalized:
            parts = normalized.split('-', 1)
            center = ''.join(ch for ch in parts[0] if ch.isdigit())
            suffix = ''.join(ch for ch in parts[1] if ch.isdigit())
        elif len(digits_only) > 6:
            center = digits_only[:6]
            suffix = digits_only[6:]
        if not center or not suffix:
            return None
        composite = f'{int(center):06d}{int(suffix):02d}'
        return (
            Station.objects.filter(code=composite)
            .select_related('polling_center')
            .first()
        )

    def _find_center(self, code):
        if not code:
            return None
        digits = ''.join(ch for ch in code if ch.isdigit())
        if len(digits) < 6:
            return None
        try:
            center_code = int(digits[:6])
        except ValueError:
            return None
        return (
            PollingCenter.objects.filter(code=center_code)
            .prefetch_related('stations')
            .first()
        )


class RegistrationLookupView(LoginRequiredMixin, InputerAccessMixin, TemplateView):
    template_name = 'results/partials/registration_stations.html'

    def get_context_data(self, **kwargs):
        registration_code = self.request.GET.get('registration_code', '').strip()
        centers = []
        if registration_code:
            station_qs = Station.objects.order_by('code')
            centers = (
                PollingCenter.objects.filter(registration_center_code=registration_code)
                .prefetch_related(Prefetch('stations', queryset=station_qs))
                .order_by('code')
            )
        return {
            'registration_code': registration_code,
            'centers': centers,
        }


class ListPanelAddView(LoginRequiredMixin, InputerAccessMixin, ListPanelMixin, View):
    def _error_response(self, message):
        html = (
            f'<div hx-swap-oob="innerHTML:#list-add-errors" '
            f'class="text-sm text-rose-600">{message}</div>'
        )
        return HttpResponse(html)

    def post(self, request, *args, **kwargs):
        station_code = request.POST.get('station_code', '').strip()
        list_number = request.POST.get('list_number', '').strip()
        if not station_code or not list_number:
            return self._error_response('اختر المحطة وأدخل رقم القائمة.')

        station = resolve_station_from_input(station_code)
        if not station:
            return self._error_response('رمز المحطة غير معروف.')

        try:
            list_number_int = int(list_number)
        except ValueError:
            return self._error_response('رقم القائمة يجب أن يكون رقماً.')

        try:
            election_list = (
                ElectionList.objects.prefetch_related('candidates')
                .get(list_number=list_number_int)
            )
        except ElectionList.DoesNotExist:
            return self._error_response('رقم القائمة غير صحيح لكركوك.')

        html = render_to_string(
            self.template_name_list_panel(),
            self.build_list_context(station, election_list),
            request=request,
        )
        response_html = (
            '<div hx-swap-oob="innerHTML:#list-add-errors"></div>'
            f'<div hx-swap-oob="delete:#list-panel-{list_number_int}"></div>'
            f'{html}'
        )
        return HttpResponse(response_html)


class CandidatePreviewView(LoginRequiredMixin, InputerAccessMixin, ListPanelMixin, View):
    def post(self, request, *args, **kwargs):
        station_code = request.POST.get('station_code', '').strip()
        list_number = request.POST.get('list_number', '').strip()
        candidate_sequence = request.POST.get('candidate_sequence', '').strip()
        draft_votes = request.POST.get('votes', '').strip()

        station = resolve_station_from_input(station_code)
        if not station:
            return HttpResponseBadRequest('رمز المحطة غير معروف.')

        try:
            election_list = ElectionList.objects.get(list_number=int(list_number))
        except (ValueError, ElectionList.DoesNotExist):
            return HttpResponseBadRequest('رقم القائمة غير صحيح.')

        preview_candidate = None
        preview_error = None
        if candidate_sequence:
            try:
                preview_candidate = election_list.candidates.get(
                    sequence_number=int(candidate_sequence)
                )
            except (ValueError, Candidate.DoesNotExist):
                preview_error = 'لا يوجد مرشح بهذا الرقم في هذه القائمة.'
            else:
                exists = StationCandidateResult.objects.filter(
                    station=station, candidate=preview_candidate
                ).exists()
                if exists:
                    preview_error = 'هذا المرشح محفوظ بالفعل، عدل قيمته من الجدول أعلاه.'
                    preview_candidate = None

        context = self.build_list_context(
            station,
            election_list,
            preview_candidate=preview_candidate,
            preview_sequence=candidate_sequence,
            draft_candidate_votes=draft_votes,
            preview_error=preview_error,
        )
        html = render_to_string(
            self.template_name_list_panel(), context, request=request
        )
        return HttpResponse(html)


class ListResultSaveView(LoginRequiredMixin, InputerAccessMixin, ListPanelMixin, View):
    def post(self, request, *args, **kwargs):
        form = ListResultEntryForm(request.POST)
        if form.is_valid():
            record = form.save()
            return self.render_list_panel(
                request,
                record.station,
                record.election_list,
                status_message='تم حفظ أصوات القائمة.',
            )
        station = form.cleaned_data.get('station')
        election_list = form.cleaned_data.get('election_list')
        return self.render_list_errors(request, form.errors, station, election_list)


class CandidateResultSaveView(
    LoginRequiredMixin, InputerAccessMixin, ListPanelMixin, View
):
    def post(self, request, *args, **kwargs):
        form = CandidateResultEntryForm(request.POST)
        if form.is_valid():
            record = form.save()
            return self.render_list_panel(
                request,
                record.station,
                record.candidate.election_list,
                status_message='تم حفظ أصوات المرشح.',
            )
        cleaned = getattr(form, 'cleaned_data', {})
        station = cleaned.get('station')
        election_list = cleaned.get('election_list')
        return self.render_list_errors(request, form.errors, station, election_list)
