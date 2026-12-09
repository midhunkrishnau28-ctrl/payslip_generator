"""
Django admin registration for Employee and Payslip models.
"""
from django.contrib import admin

from .models import Employee, Payslip


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    """Admin configuration for Employee records."""

    list_display = (
        'employee_id',
        'employee_name',
        'designation',
        'joining_date',
        'basic_salary',
        'hra_percent',
        'da_percent',
        'esi_percent',
        'pf_percent',
    )
    search_fields = ('employee_id', 'employee_name', 'designation')
    list_filter = ('designation', 'joining_date')
    ordering = ('employee_name',)


@admin.register(Payslip)
class PayslipAdmin(admin.ModelAdmin):
    """Admin configuration for generated Payslips."""

    list_display = (
        'employee',
        'month',
        'year',
        'working_days',
        'leave_days',
        'gross_salary',
        'total_deductions',
        'net_salary',
        'generated_on',
    )
    list_filter = ('year', 'month')
    search_fields = ('employee__employee_name', 'employee__employee_id')
    readonly_fields = ('generated_on',)
    ordering = ('-year', '-month', '-generated_on')
