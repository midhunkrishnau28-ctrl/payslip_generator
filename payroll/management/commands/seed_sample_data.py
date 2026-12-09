"""
Management command to seed a sample employee and optional superuser for testing.
"""
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand

from payroll.models import Employee


class Command(BaseCommand):
    """Create a sample employee record for quick testing."""

    help = 'Seed a sample employee record for testing payslip generation.'

    def handle(self, *args, **options):
        employee, created = Employee.objects.get_or_create(
            employee_id='EMP001',
            defaults={
                'employee_name': 'Ananya Sharma',
                'designation': 'Senior Software Engineer',
                'joining_date': date(2023, 4, 15),
                'basic_salary': Decimal('40000.00'),
                'hra_percent': Decimal('40.00'),
                'da_percent': Decimal('10.00'),
                'other_allowances_percent': Decimal('15.00'),
                'esi_percent': Decimal('0.75'),
                'pf_percent': Decimal('12.00'),
            },
        )
        if created:
            self.stdout.write(
                self.style.SUCCESS(
                    f'Sample employee created: {employee.employee_name} ({employee.employee_id})'
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f'Sample employee already exists: {employee.employee_name} ({employee.employee_id})'
                )
            )
