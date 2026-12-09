"""
Views for employee management, payslip generation, history, and PDF export.
"""
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from xhtml2pdf import pisa

from .forms import EmployeeForm, PayslipGenerateForm
from .models import Employee, Payslip
from .services import calculate_salary_breakdown


@login_required
def home(request):
    """Render the payroll dashboard with summary metrics and recent payslips."""
    today = timezone.localdate()
    total_employees = Employee.objects.count()
    total_payslips = Payslip.objects.count()
    current_month_payslips = Payslip.objects.filter(
        month=today.month,
        year=today.year,
    ).count()
    recent_payslips = Payslip.objects.select_related('employee')[:5]

    context = {
        'total_employees': total_employees,
        'total_payslips': total_payslips,
        'current_month_payslips': current_month_payslips,
        'current_month_label': today.strftime('%B %Y'),
        'recent_payslips': recent_payslips,
    }
    return render(request, 'payroll/home.html', context)


@login_required
def employee_list(request):
    """List employees with optional search by name, ID, or designation."""
    query = request.GET.get('q', '').strip()
    employees = Employee.objects.all()
    if query:
        employees = employees.filter(
            Q(employee_name__icontains=query)
            | Q(employee_id__icontains=query)
            | Q(designation__icontains=query)
        )

    context = {
        'employees': employees,
        'query': query,
    }
    return render(request, 'payroll/employee_list.html', context)


@login_required
def employee_create(request):
    """Create a new employee record."""
    if request.method == 'POST':
        form = EmployeeForm(request.POST)
        if form.is_valid():
            employee = form.save()
            messages.success(
                request,
                f'Employee "{employee.employee_name}" ({employee.employee_id}) created successfully.',
            )
            return redirect('employee_detail', pk=employee.pk)
        messages.error(request, 'Please fix the validation errors below.')
    else:
        form = EmployeeForm()

    return render(
        request,
        'payroll/employee_form.html',
        {'form': form, 'is_edit': False},
    )


@login_required
def employee_detail(request, pk):
    """Display an employee's details, salary preview, and payslip history."""
    employee = get_object_or_404(Employee, pk=pk)
    today = timezone.localdate()
    preview = calculate_salary_breakdown(
        basic_salary=employee.basic_salary,
        hra_percent=employee.hra_percent,
        da_percent=employee.da_percent,
        other_allowances_percent=employee.other_allowances_percent,
        esi_percent=employee.esi_percent,
        pf_percent=employee.pf_percent,
        month=today.month,
        year=today.year,
        leave_days=Decimal('0.00'),
    )
    payslips = employee.payslips.all()[:12]

    context = {
        'employee': employee,
        'preview': preview,
        'payslips': payslips,
    }
    return render(request, 'payroll/employee_detail.html', context)


@login_required
def employee_update(request, pk):
    """Edit an existing employee record."""
    employee = get_object_or_404(Employee, pk=pk)
    if request.method == 'POST':
        form = EmployeeForm(request.POST, instance=employee)
        if form.is_valid():
            updated_employee = form.save()
            messages.success(
                request,
                f'Employee "{updated_employee.employee_name}" updated successfully.',
            )
            return redirect('employee_detail', pk=updated_employee.pk)
        messages.error(request, 'Please fix the validation errors below.')
    else:
        form = EmployeeForm(instance=employee)

    return render(
        request,
        'payroll/employee_form.html',
        {'form': form, 'employee': employee, 'is_edit': True},
    )


@login_required
def employee_delete(request, pk):
    """Confirm and delete an employee record."""
    employee = get_object_or_404(Employee, pk=pk)
    if request.method == 'POST':
        employee_label = str(employee)
        employee.delete()
        messages.success(
            request,
            f'Employee {employee_label} and associated payslips were deleted.',
        )
        return redirect('employee_list')

    return render(
        request,
        'payroll/employee_confirm_delete.html',
        {'employee': employee},
    )


@login_required
def payslip_generate(request):
    """Generate a monthly payslip with leave-adjusted salary calculation."""
    employees_exist = Employee.objects.exists()
    today = timezone.localdate()
    duplicate_payslip = None

    initial_data = {
        'month': today.month,
        'year': today.year,
        'leave_days': Decimal('0.0'),
    }
    preselected_employee_id = request.GET.get('employee')
    if preselected_employee_id and Employee.objects.filter(pk=preselected_employee_id).exists():
        initial_data['employee'] = preselected_employee_id

    if request.method == 'POST':
        form = PayslipGenerateForm(request.POST)
        if form.is_valid():
            employee = form.cleaned_data['employee']
            month = form.cleaned_data['month']
            year = form.cleaned_data['year']
            leave_days = form.cleaned_data['leave_days']
            action = request.POST.get('action', 'generate')

            existing = Payslip.objects.filter(
                employee=employee,
                month=month,
                year=year,
            ).first()

            if existing and action != 'regenerate':
                duplicate_payslip = existing
                messages.warning(
                    request,
                    (
                        f'A payslip for {employee.employee_name} for '
                        f'{existing.month_name} {year} already exists. '
                        'You can view the existing payslip or regenerate it.'
                    ),
                )
            else:
                breakdown = calculate_salary_breakdown(
                    basic_salary=employee.basic_salary,
                    hra_percent=employee.hra_percent,
                    da_percent=employee.da_percent,
                    other_allowances_percent=employee.other_allowances_percent,
                    esi_percent=employee.esi_percent,
                    pf_percent=employee.pf_percent,
                    month=month,
                    year=year,
                    leave_days=leave_days,
                )

                with transaction.atomic():
                    payslip, created = Payslip.objects.update_or_create(
                        employee=employee,
                        month=month,
                        year=year,
                        defaults={
                            'leave_days': breakdown['leave_days'],
                            'working_days': breakdown['working_days'],
                            'per_day_salary': breakdown['per_day_salary'],
                            'loss_of_pay_amount': breakdown['loss_of_pay_amount'],
                            'basic': breakdown['basic'],
                            'hra': breakdown['hra'],
                            'da': breakdown['da'],
                            'other_allowances': breakdown['other_allowances'],
                            'gross_salary': breakdown['gross_salary'],
                            'esi_deduction': breakdown['esi_deduction'],
                            'pf_deduction': breakdown['pf_deduction'],
                            'total_deductions': breakdown['total_deductions'],
                            'net_salary': breakdown['net_salary'],
                            'generated_on': timezone.now(),
                        },
                    )

                verb = 'generated' if created else 'regenerated'
                messages.success(
                    request,
                    (
                        f'Payslip for {employee.employee_name} '
                        f'({payslip.month_name} {year}) {verb} successfully.'
                    ),
                )
                return redirect('payslip_detail', pk=payslip.pk)
        else:
            messages.error(request, 'Please correct the errors in the form.')
    else:
        form = PayslipGenerateForm(initial=initial_data)

    context = {
        'form': form,
        'employees_exist': employees_exist,
        'duplicate_payslip': duplicate_payslip,
    }
    return render(request, 'payroll/payslip_generate.html', context)


@login_required
def payslip_detail(request, pk):
    """Display a printable payslip sheet for a generated payslip."""
    payslip = get_object_or_404(
        Payslip.objects.select_related('employee'),
        pk=pk,
    )
    context = {
        'payslip': payslip,
        'company_name': getattr(settings, 'COMPANY_NAME', 'Company Name'),
        'company_address': getattr(settings, 'COMPANY_ADDRESS', ''),
        'company_email': getattr(settings, 'COMPANY_EMAIL', ''),
        'auto_print': request.GET.get('print') == '1',
    }
    return render(request, 'payroll/payslip_detail.html', context)


@login_required
def payslip_history(request):
    """List generated payslips with filters by employee, month, and year."""
    payslips = Payslip.objects.select_related('employee')

    employee_id = request.GET.get('employee', '').strip()
    month = request.GET.get('month', '').strip()
    year = request.GET.get('year', '').strip()

    if employee_id.isdigit():
        payslips = payslips.filter(employee_id=int(employee_id))
    if month.isdigit() and 1 <= int(month) <= 12:
        payslips = payslips.filter(month=int(month))
    if year.isdigit():
        payslips = payslips.filter(year=int(year))

    available_years = (
        Payslip.objects.values_list('year', flat=True)
        .distinct()
        .order_by('-year')
    )

    context = {
        'payslips': payslips,
        'employees': Employee.objects.all(),
        'months': Payslip.MONTH_CHOICES,
        'available_years': available_years,
        'selected_employee': employee_id,
        'selected_month': month,
        'selected_year': year,
    }
    return render(request, 'payroll/payslip_history.html', context)


@login_required
def payslip_pdf(request, pk):
    """Generate and return a downloadable PDF version of a payslip."""
    payslip = get_object_or_404(
        Payslip.objects.select_related('employee'),
        pk=pk,
    )
    html_content = render_to_string(
        'payroll/payslip_pdf.html',
        {
            'payslip': payslip,
            'company_name': getattr(settings, 'COMPANY_NAME', 'Company Name'),
            'company_address': getattr(settings, 'COMPANY_ADDRESS', ''),
            'company_email': getattr(settings, 'COMPANY_EMAIL', ''),
        },
        request=request,
    )

    pdf_buffer = BytesIO()
    pisa_status = pisa.CreatePDF(html_content, dest=pdf_buffer, encoding='utf-8')
    if pisa_status.err:
        messages.error(request, 'Unable to generate PDF for this payslip.')
        return redirect('payslip_detail', pk=payslip.pk)

    filename = (
        f'payslip_{payslip.employee.employee_id}_'
        f'{payslip.year}_{payslip.month:02d}.pdf'
    )
    response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
