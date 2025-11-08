from django.contrib import admin

from . import models


class StationInline(admin.TabularInline):
    model = models.Station
    extra = 0


@admin.register(models.PollingCenter)
class PollingCenterAdmin(admin.ModelAdmin):
    list_display = (
        'code',
        'name',
        'district_name',
        'sub_district_name',
        'station_count',
    )
    search_fields = ('code', 'name', 'district_name', 'sub_district_name')
    list_filter = ('district_name',)
    inlines = [StationInline]


@admin.register(models.ElectionList)
class ElectionListAdmin(admin.ModelAdmin):
    list_display = ('list_number', 'ballot_name', 'nomination_type', 'province')
    search_fields = ('list_number', 'ballot_name')
    list_filter = ('province', 'nomination_type')


@admin.register(models.Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'election_list', 'sequence_number', 'gender')
    search_fields = ('full_name',)
    list_filter = ('gender', 'election_list__ballot_name')


@admin.register(models.StationListResult)
class StationListResultAdmin(admin.ModelAdmin):
    list_display = ('station', 'election_list', 'votes', 'updated_at')
    search_fields = ('station__code', 'election_list__ballot_name')
    list_filter = ('election_list__ballot_name',)


@admin.register(models.StationCandidateResult)
class StationCandidateResultAdmin(admin.ModelAdmin):
    list_display = ('station', 'candidate', 'votes', 'updated_at')
    search_fields = ('station__code', 'candidate__full_name')
    list_filter = ('candidate__election_list__ballot_name',)
