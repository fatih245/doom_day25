from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class PollingCenter(models.Model):
    governorate_code = models.PositiveIntegerField()
    governorate_name = models.CharField(max_length=255)
    district_name = models.CharField(max_length=255, blank=True)
    sub_district_name = models.CharField(max_length=255, blank=True)
    supply_center_code = models.CharField(max_length=32, blank=True)
    supply_center_name = models.CharField(max_length=255, blank=True)
    registration_center_code = models.PositiveIntegerField()
    registration_center_name = models.CharField(max_length=255, blank=True)
    code = models.PositiveIntegerField(unique=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=255, blank=True)
    station_count = models.PositiveIntegerField(default=0)
    voter_count = models.PositiveIntegerField(default=0)
    actual_name = models.CharField(max_length=255, blank=True)
    actual_address = models.CharField(max_length=255, blank=True)
    change_reason = models.CharField(max_length=255, blank=True)
    distance = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f'{self.code} - {self.name}'


class Station(models.Model):
    polling_center = models.ForeignKey(
        PollingCenter, related_name='stations', on_delete=models.CASCADE
    )
    number = models.PositiveIntegerField()
    code = models.CharField(max_length=16, unique=True)

    class Meta:
        ordering = ['code']
        unique_together = ('polling_center', 'number')

    def __str__(self):
        return f'{self.polling_center.code}-{self.number:02d}'


class ElectionList(models.Model):
    list_number = models.PositiveIntegerField(unique=True)
    ballot_name = models.CharField(max_length=255)
    nomination_type = models.CharField(max_length=64, blank=True)
    province = models.CharField(max_length=255)

    class Meta:
        ordering = ['list_number']

    def __str__(self):
        return f'{self.list_number} - {self.ballot_name}'


class Candidate(models.Model):
    election_list = models.ForeignKey(
        ElectionList, related_name='candidates', on_delete=models.CASCADE
    )
    sequence_number = models.PositiveIntegerField()
    full_name = models.CharField(max_length=255)
    gender = models.CharField(max_length=16, blank=True)

    class Meta:
        ordering = ['election_list', 'sequence_number']
        unique_together = ('election_list', 'sequence_number')

    def __str__(self):
        return f'{self.sequence_number} - {self.full_name}'


class StationListResult(TimeStampedModel):
    station = models.ForeignKey(
        Station, related_name='list_results', on_delete=models.CASCADE
    )
    election_list = models.ForeignKey(
        ElectionList, related_name='station_results', on_delete=models.CASCADE
    )
    votes = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('station', 'election_list')

    def __str__(self):
        return f'{self.station} / {self.election_list}: {self.votes}'


class StationCandidateResult(TimeStampedModel):
    station = models.ForeignKey(
        Station, related_name='candidate_results', on_delete=models.CASCADE
    )
    candidate = models.ForeignKey(
        Candidate, related_name='station_results', on_delete=models.CASCADE
    )
    votes = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('station', 'candidate')

    def __str__(self):
        return f'{self.station} / {self.candidate}: {self.votes}'
