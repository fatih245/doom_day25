from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from results.models import Candidate, ElectionList

try:
    import openpyxl
except ImportError as exc:
    openpyxl = None


class Command(BaseCommand):
    help = 'Import Kirkuk lists and candidates from the IEC spreadsheet.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--path',
            default='candidates.xlsx',
            help='Location of the candidates Excel file.',
        )
        parser.add_argument(
            '--province',
            default='كركوك',
            help='Province name to import (defaults to Kirkuk).',
        )

    def handle(self, *args, **options):
        if openpyxl is None:
            raise CommandError('openpyxl must be installed.')
        path = Path(options['path'])
        if not path.exists():
            raise CommandError(f'File not found: {path}')

        workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
        sheet = workbook.active
        target_province = options['province']
        created_lists = 0
        created_candidates = 0

        with transaction.atomic():
            for row in sheet.iter_rows(min_row=2, values_only=True):
                if not row or not row[2]:
                    continue
                province = str(row[2]).strip()
                if province != target_province:
                    continue

                list_number = row[6]
                sequence_number = row[4]
                if not list_number or sequence_number is None:
                    continue

                election_list, list_created = ElectionList.objects.update_or_create(
                    list_number=int(list_number),
                    defaults={
                        'ballot_name': (row[5] or '').strip(),
                        'nomination_type': (row[3] or '').strip(),
                        'province': province,
                    },
                )
                if list_created:
                    created_lists += 1

                candidate, candidate_created = Candidate.objects.update_or_create(
                    election_list=election_list,
                    sequence_number=int(sequence_number),
                    defaults={
                        'full_name': (row[1] or '').strip(),
                        'gender': (row[0] or '').strip(),
                    },
                )
                if candidate_created:
                    created_candidates += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Imported {created_lists} lists and {created_candidates} candidates for {target_province}.'
            )
        )
