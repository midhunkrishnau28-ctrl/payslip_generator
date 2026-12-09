"""
Forms and validation logic for Employee management and Payslip generation.
"""
import calendar
from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import Employee, Payslip


class EmployeeForm(forms.ModelForm):
    """ModelForm for creating and editing Employee records with validation."""

    class Meta:
        model = Employee
        fields = [
            'employee_name',
            'employee_id',
            'designation',
            'joining_date',
            'basic_salary',
            'hra_percent',
            'da_percent',
            'other_allowances_percent',
            'esi_percent',
            'pf_percent',
        ]
        widgets = {
            'employee_name': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g. Ananya Sharma'}
            ),
            'employee_id': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g. EMP001'}
            ),
            'designation': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g. Senior Software Engineer'}
            ),
            'joining_date': forms.DateInput(
                attrs={'class': 'form-control', 'type': 'date'}
            ),
            'basic_salary': forms.NumberInput(
                attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}
            ),
            'hra_percent': forms.NumberInput(
                attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}
            ),
            'da_percent': forms.NumberInput(
                attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}
            ),
            'other_allowances_percent': forms.NumberInput(
                attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}
            ),
            'esi_percent': forms.NumberInput(
                attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}
            ),
            'pf_percent': forms.NumberInput(
                attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}
            ),
        }

    def clean_employee_id(self) -> str:
        """Normalize and enforce uniqueness on employee_id."""
        employee_id = self.cleaned_data['employee_id'].strip()
        queryset = Employee.objects.filter(employee_id__iexact=employee_id)
        if self.instance and self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise forms.ValidationError(
                'An employee with this Employee ID already exists.'
            )
        return employee_id

    def clean_joining_date(self):
        """Ensure joining_date is not in the future."""
        joining_date = self.cleaned_data['joining_date']
        if joining_date > timezone.localdate():
            raise forms.ValidationError('Joining date cannot be in the future.')
        return joining_date

    def clean_basic_salary(self) -> Decimal:
        """Ensure basic salary is non-negative."""
        basic_salary = self.cleaned_data['basic_salary']
        if basic_salary < Decimal('0.00'):
            raise forms.ValidationError('Basic salary cannot be negative.')
        return basic_salary

    def _clean_percentage(self, field_name: str, label: str) -> Decimal:
        """Validate that a percentage field lies between 0 and 100."""
        value = self.cleaned_data[field_name]
        if value < Decimal('0.00') or value > Decimal('100.00'):
            raise forms.ValidationError(
                f'{label} must be between 0 and 100.'
            )
        return value

    def clean_hra_percent(self) -> Decimal:
        return self._clean_percentage('hra_percent', 'HRA percentage')

    def clean_da_percent(self) -> Decimal:
        return self._clean_percentage('da_percent', 'DA percentage')

    def clean_other_allowances_percent(self) -> Decimal:
        return self._clean_percentage(
            'other_allowances_percent', 'Other allowances percentage'
        )

    def clean_esi_percent(self) -> Decimal:
        return self._clean_percentage('esi_percent', 'ESI percentage')

    def clean_pf_percent(self) -> Decimal:
        return self._clean_percentage('pf_percent', 'PF percentage')


class PayslipGenerateForm(forms.Form):
    """Form for selecting employee, pay period, and leave count to generate a payslip."""

    employee = forms.ModelChoiceField(
        queryset=Employee.objects.all(),
        empty_label='-- Select an Employee --',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    month = forms.ChoiceField(
        choices=Payslip.MONTH_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    year = forms.IntegerField(
        min_value=2000,
        max_value=2100,
        widget=forms.NumberInput(
            attrs={'class': 'form-control', 'min': '2000', 'max': '2100'}
        ),
    )
    leave_days = forms.DecimalField(
        min_value=Decimal('0.00'),
        max_digits=5,
        decimal_places=2,
        initial=Decimal('0.0'),
        widget=forms.NumberInput(
            attrs={'class': 'form-control', 'step': '0.5', 'min': '0'}
        ),
        help_text='Supports half-day leaves (e.g., 0, 1, 1.5).',
    )

    def clean_month(self) -> int:
        return int(self.cleaned_data['month'])

    def clean(self):
        """Validate that leave_days does not exceed total calendar days in month."""
        cleaned_data = super().clean()
        month = cleaned_data.get('month')
        year = cleaned_data.get('year')
        leave_days = cleaned_data.get('leave_days')

        if month is not None and year is not None and leave_days is not None:
            days_in_month = calendar.monthrange(year, month)[1]
            if leave_days < Decimal('0.00') or leave_days > Decimal(days_in_month):
                self.add_error(
                    'leave_days',
                    (
                        f'Leave days must be between 0 and {days_in_month} '
                        f'for {calendar.month_name[month]} {year}.'
                    ),
                )
        return cleaned_data
