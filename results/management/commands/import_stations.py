from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from results.models import PollingCenter, Station

try:
    import openpyxl
except ImportError as exc:
    openpyxl = None


class Command(BaseCommand):
    help = 'Import Kirkuk polling centers and stations from the official spreadsheet.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--path',
            default='stations.xlsx',
            help='Path to the stations Excel file.',
        )
        parser.add_argument(
            '--governorate',
            default='كركوك',
            help='Governorate name to import.',
        )

    def handle(self, *args, **options):
        if openpyxl is None:
            raise CommandError('openpyxl is required for this command.')

        path = Path(options['path'])
        if not path.exists():
            raise CommandError(f'File not found: {path}')

        workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
        sheet = workbook.active
        target_governorate = options['governorate']
        created_centers = 0
        created_stations = 0

        with transaction.atomic():
            for row in sheet.iter_rows(min_row=6, values_only=True):
                if not row or not row[1]:
                    continue
                governorate_name = str(row[1]).strip()
                if governorate_name != target_governorate:
                    continue
                center_code = row[8]
                if not center_code:
                    continue

                defaults = {
                    'governorate_code': row[0] or 0,
                    'governorate_name': governorate_name,
                    'district_name': row[2] or '',
                    'sub_district_name': row[3] or '',
                    'supply_center_code': str(row[4] or ''),
                    'supply_center_name': row[5] or '',
                    'registration_center_code': row[6] or 0,
                    'registration_center_name': row[7] or '',
                    'name': row[9] or '',
                    'address': row[10] or '',
                    'station_count': int(row[11] or 0),
                    'voter_count': int(row[12] or 0),
                    'actual_name': row[13] or '',
                    'actual_address': row[14] or '',
                    'change_reason': row[15] or '',
                    'distance': str(row[16] or ''),
                }
                center, created = PollingCenter.objects.update_or_create(
                    code=center_code, defaults=defaults
                )
                if created:
                    created_centers += 1

                for idx in range(1, center.station_count + 1):
                    station_code = f'{int(center.code):06d}{idx:02d}'
                    _, station_created = Station.objects.get_or_create(
                        polling_center=center,
                        number=idx,
                        defaults={'code': station_code},
                    )
                    if station_created:
                        created_stations += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Imported {created_centers} centers and {created_stations} stations for {target_governorate}.'
            )
        )
