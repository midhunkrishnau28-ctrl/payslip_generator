"""
Database models for employee records and monthly payslips.
"""
import calendar
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from .services import amount_to_words, round_currency

PERCENTAGE_VALIDATORS = [
    MinValueValidator(Decimal('0.00')),
    MaxValueValidator(Decimal('100.00')),
]


class Employee(models.Model):
    """Stores employee profile and salary structure percentages."""

    employee_name = models.CharField(max_length=150)
    employee_id = models.CharField(max_length=30, unique=True)
    designation = models.CharField(max_length=100)
    joining_date = models.DateField()
    basic_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    hra_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=PERCENTAGE_VALIDATORS,
        verbose_name='HRA (%)',
    )
    da_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=PERCENTAGE_VALIDATORS,
        verbose_name='DA (%)',
    )
    other_allowances_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=PERCENTAGE_VALIDATORS,
        verbose_name='Other Allowances (%)',
    )
    esi_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=PERCENTAGE_VALIDATORS,
        verbose_name='ESI (%)',
    )
    pf_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=PERCENTAGE_VALIDATORS,
        verbose_name='PF (%)',
    )

    class Meta:
        ordering = ['employee_name', 'employee_id']

    def __str__(self) -> str:
        return f'{self.employee_name} ({self.employee_id})'


class Payslip(models.Model):
    """Stores a generated monthly payslip snapshot for an employee."""

    MONTH_CHOICES = [(i, calendar.month_name[i]) for i in range(1, 13)]

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name='payslips',
    )
    month = models.PositiveSmallIntegerField(
        choices=MONTH_CHOICES,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    year = models.PositiveIntegerField(
        validators=[MinValueValidator(2000), MaxValueValidator(2100)],
    )
    leave_days = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    working_days = models.PositiveSmallIntegerField()
    per_day_salary = models.DecimalField(max_digits=12, decimal_places=2)
    loss_of_pay_amount = models.DecimalField(max_digits=12, decimal_places=2)
    basic = models.DecimalField(max_digits=12, decimal_places=2)
    hra = models.DecimalField(max_digits=12, decimal_places=2)
    da = models.DecimalField(max_digits=12, decimal_places=2)
    other_allowances = models.DecimalField(max_digits=12, decimal_places=2)
    gross_salary = models.DecimalField(max_digits=12, decimal_places=2)
    esi_deduction = models.DecimalField(max_digits=12, decimal_places=2)
    pf_deduction = models.DecimalField(max_digits=12, decimal_places=2)
    total_deductions = models.DecimalField(max_digits=12, decimal_places=2)
    net_salary = models.DecimalField(max_digits=12, decimal_places=2)
    generated_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-year', '-month', '-generated_on']
        constraints = [
            models.UniqueConstraint(
                fields=['employee', 'month', 'year'],
                name='unique_employee_month_year_payslip',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.employee.employee_id} - {self.month_name} {self.year}'

    @property
    def month_name(self) -> str:
        """Return the full month name for display."""
        return calendar.month_name[self.month]

    @property
    def earned_gross(self) -> Decimal:
        """Return gross salary after deducting Loss of Pay."""
        return round_currency(self.gross_salary - self.loss_of_pay_amount)

    @property
    def paid_days(self) -> Decimal:
        """Return effective paid days in the month."""
        return round_currency(Decimal(self.working_days) - self.leave_days)

    @property
    def net_salary_in_words(self) -> str:
        """Return the net salary expressed in words."""
        return amount_to_words(self.net_salary)
