from django.db.models import Sum

from .models import Candidate, ElectionList, StationCandidateResult, StationListResult


def annotate_shares(records):
    grand_total = sum(item['total_votes'] for item in records)
    for item in records:
        item['share'] = (item['total_votes'] / grand_total * 100) if grand_total else 0
    return records


def list_totals():
    totals = (
        StationListResult.objects.values(
            'election_list__list_number',
            'election_list__ballot_name',
            'election_list__nomination_type',
        )
        .annotate(total_votes=Sum('votes'))
        .order_by('-total_votes', 'election_list__list_number')
    )
    data = [
        {
            'list_number': item['election_list__list_number'],
            'name': item['election_list__ballot_name'],
            'nomination_type': item['election_list__nomination_type'],
            'total_votes': item['total_votes'] or 0,
        }
        for item in totals
    ]
    return annotate_shares(data)


def candidate_totals():
    totals = (
        StationCandidateResult.objects.values(
            'candidate__id',
            'candidate__full_name',
            'candidate__sequence_number',
            'candidate__election_list__ballot_name',
            'candidate__election_list__list_number',
        )
        .annotate(total_votes=Sum('votes'))
        .order_by('-total_votes', 'candidate__sequence_number')
    )
    data = [
        {
            'candidate_id': item['candidate__id'],
            'full_name': item['candidate__full_name'],
            'sequence_number': item['candidate__sequence_number'],
            'list_name': item['candidate__election_list__ballot_name'],
            'list_number': item['candidate__election_list__list_number'],
            'total_votes': item['total_votes'] or 0,
        }
        for item in totals
    ]
    return annotate_shares(data)


def totals_snapshot():
    list_data = list_totals()
    candidate_data = candidate_totals()
    total_votes = sum(item['total_votes'] for item in list_data)
    return {
        'list_totals': list_data,
        'candidate_totals': candidate_data,
        'grand_total': total_votes,
    }
