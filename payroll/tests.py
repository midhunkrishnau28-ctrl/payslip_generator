"""
Unit and integration tests for payroll calculations, forms, views, and PDF export.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import EmployeeForm
from .models import Employee, Payslip
from .services import amount_to_words, calculate_salary_breakdown
from .views import payslip_detail, payslip_generate, payslip_history, payslip_pdf


def _attach_session_and_messages(request):
    """Attach session and message storage to a RequestFactory request."""
    SessionMiddleware(lambda req: None).process_request(request)
    request.session.save()
    MessageMiddleware(lambda req: None).process_request(request)
    return request


class SalaryCalculationTests(TestCase):
    """Tests for the salary breakdown and amount-to-words utilities."""

    def test_zero_leave_calculation(self):
        result = calculate_salary_breakdown(
            basic_salary=Decimal('30000.00'),
            hra_percent=Decimal('40.00'),
            da_percent=Decimal('10.00'),
            other_allowances_percent=Decimal('10.00'),
            esi_percent=Decimal('0.75'),
            pf_percent=Decimal('12.00'),
            month=4,
            year=2025,
            leave_days=Decimal('0.00'),
        )
        self.assertEqual(result['working_days'], 30)
        self.assertEqual(result['hra'], Decimal('12000.00'))
        self.assertEqual(result['da'], Decimal('3000.00'))
        self.assertEqual(result['other_allowances'], Decimal('3000.00'))
        self.assertEqual(result['gross_salary'], Decimal('48000.00'))
        self.assertEqual(result['per_day_salary'], Decimal('1600.00'))
        self.assertEqual(result['loss_of_pay_amount'], Decimal('0.00'))
        self.assertEqual(result['earned_gross'], Decimal('48000.00'))
        self.assertEqual(result['esi_deduction'], Decimal('360.00'))
        self.assertEqual(result['pf_deduction'], Decimal('3600.00'))
        self.assertEqual(result['total_deductions'], Decimal('3960.00'))
        self.assertEqual(result['net_salary'], Decimal('44040.00'))

    def test_half_day_leave_proportional_deductions(self):
        result = calculate_salary_breakdown(
            basic_salary=Decimal('30000.00'),
            hra_percent=Decimal('40.00'),
            da_percent=Decimal('10.00'),
            other_allowances_percent=Decimal('10.00'),
            esi_percent=Decimal('0.75'),
            pf_percent=Decimal('12.00'),
            month=4,
            year=2025,
            leave_days=Decimal('1.50'),
        )
        self.assertEqual(result['loss_of_pay_amount'], Decimal('2400.00'))
        self.assertEqual(result['earned_gross'], Decimal('45600.00'))
        self.assertEqual(result['esi_deduction'], Decimal('342.00'))
        # Proportional basic = 30000 * (28.5 / 30) = 28500; PF = 12% of 28500 = 3420.00
        self.assertEqual(result['pf_deduction'], Decimal('3420.00'))
        self.assertEqual(result['total_deductions'], Decimal('3762.00'))
        self.assertEqual(result['net_salary'], Decimal('41838.00'))

    def test_february_leap_and_non_leap_working_days(self):
        leap = calculate_salary_breakdown(
            basic_salary=Decimal('29000.00'),
            hra_percent=Decimal('0.00'),
            da_percent=Decimal('0.00'),
            other_allowances_percent=Decimal('0.00'),
            esi_percent=Decimal('0.00'),
            pf_percent=Decimal('0.00'),
            month=2,
            year=2024,
            leave_days=Decimal('1.00'),
        )
        non_leap = calculate_salary_breakdown(
            basic_salary=Decimal('28000.00'),
            hra_percent=Decimal('0.00'),
            da_percent=Decimal('0.00'),
            other_allowances_percent=Decimal('0.00'),
            esi_percent=Decimal('0.00'),
            pf_percent=Decimal('0.00'),
            month=2,
            year=2025,
            leave_days=Decimal('1.00'),
        )
        self.assertEqual(leap['working_days'], 29)
        self.assertEqual(leap['per_day_salary'], Decimal('1000.00'))
        self.assertEqual(non_leap['working_days'], 28)
        self.assertEqual(non_leap['per_day_salary'], Decimal('1000.00'))

    def test_full_month_leave_results_in_zero_net_salary(self):
        result = calculate_salary_breakdown(
            basic_salary=Decimal('50000.00'),
            hra_percent=Decimal('20.00'),
            da_percent=Decimal('10.00'),
            other_allowances_percent=Decimal('5.00'),
            esi_percent=Decimal('0.75'),
            pf_percent=Decimal('12.00'),
            month=6,
            year=2025,
            leave_days=Decimal('30.00'),
        )
        self.assertEqual(result['loss_of_pay_amount'], result['gross_salary'])
        self.assertEqual(result['earned_gross'], Decimal('0.00'))
        self.assertEqual(result['esi_deduction'], Decimal('0.00'))
        self.assertEqual(result['pf_deduction'], Decimal('0.00'))
        self.assertEqual(result['net_salary'], Decimal('0.00'))

    def test_invalid_inputs_raise_value_error(self):
        with self.assertRaises(ValueError):
            calculate_salary_breakdown(
                basic_salary=Decimal('30000.00'),
                hra_percent=Decimal('40.00'),
                da_percent=Decimal('10.00'),
                other_allowances_percent=Decimal('10.00'),
                esi_percent=Decimal('0.75'),
                pf_percent=Decimal('12.00'),
                month=4,
                year=2025,
                leave_days=Decimal('31.00'),
            )

        with self.assertRaises(ValueError):
            calculate_salary_breakdown(
                basic_salary=Decimal('-1000.00'),
                hra_percent=Decimal('40.00'),
                da_percent=Decimal('10.00'),
                other_allowances_percent=Decimal('10.00'),
                esi_percent=Decimal('0.75'),
                pf_percent=Decimal('12.00'),
                month=4,
                year=2025,
                leave_days=Decimal('0.00'),
            )

    def test_amount_to_words(self):
        self.assertEqual(
            amount_to_words(Decimal('41838.00')),
            'Forty One Thousand Eight Hundred Thirty Eight Rupees Only',
        )
        self.assertEqual(
            amount_to_words(Decimal('1250.50')),
            'One Thousand Two Hundred Fifty Rupees and Fifty Paise Only',
        )
        self.assertEqual(amount_to_words(Decimal('0.00')), 'Zero Rupees Only')


class EmployeeAndPayslipWorkflowTests(TestCase):
    """Tests for EmployeeForm validation, auth protection, duplicate handling, and PDF."""

    def setUp(self):
        self.factory = RequestFactory()
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username='hradmin',
            password='StrongPassword123!',
        )
        self.employee = Employee.objects.create(
            employee_name='Ananya Sharma',
            employee_id='EMP001',
            designation='Senior Software Engineer',
            joining_date=date(2023, 4, 15),
            basic_salary=Decimal('40000.00'),
            hra_percent=Decimal('40.00'),
            da_percent=Decimal('10.00'),
            other_allowances_percent=Decimal('15.00'),
            esi_percent=Decimal('0.75'),
            pf_percent=Decimal('12.00'),
        )

    def test_pages_require_login(self):
        protected_urls = [
            reverse('home'),
            reverse('employee_list'),
            reverse('employee_create'),
            reverse('payslip_generate'),
            reverse('payslip_history'),
        ]
        for url in protected_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse('login'), response['Location'])

    def test_employee_form_rejects_future_date_and_duplicate_id(self):
        future_date = timezone.localdate() + timedelta(days=5)
        form = EmployeeForm(
            data={
                'employee_name': 'Ravi Verma',
                'employee_id': 'emp001',
                'designation': 'Analyst',
                'joining_date': future_date.isoformat(),
                'basic_salary': '-100.00',
                'hra_percent': '120.00',
                'da_percent': '10.00',
                'other_allowances_percent': '5.00',
                'esi_percent': '0.75',
                'pf_percent': '12.00',
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn('employee_id', form.errors)
        self.assertIn('joining_date', form.errors)
        self.assertIn('basic_salary', form.errors)
        self.assertIn('hra_percent', form.errors)

    def test_payslip_generation_duplicate_and_pdf_export(self):
        # First generation succeeds and redirects to detail view.
        req_create = _attach_session_and_messages(
            self.factory.post(
                reverse('payslip_generate'),
                data={
                    'employee': self.employee.pk,
                    'month': 5,
                    'year': 2025,
                    'leave_days': '1.0',
                    'action': 'generate',
                },
            )
        )
        req_create.user = self.user
        response = payslip_generate(req_create)
        self.assertEqual(response.status_code, 302)

        payslip = Payslip.objects.get(employee=self.employee, month=5, year=2025)
        self.assertEqual(payslip.leave_days, Decimal('1.00'))

        # Duplicate submission without regenerate warns and stays on form.
        req_dup = _attach_session_and_messages(
            self.factory.post(
                reverse('payslip_generate'),
                data={
                    'employee': self.employee.pk,
                    'month': 5,
                    'year': 2025,
                    'leave_days': '2.0',
                    'action': 'generate',
                },
            )
        )
        req_dup.user = self.user
        dup_response = payslip_generate(req_dup)
        self.assertEqual(dup_response.status_code, 200)
        self.assertContains(dup_response, 'Duplicate Payslip Detected')
        payslip.refresh_from_db()
        self.assertEqual(payslip.leave_days, Decimal('1.00'))

        # Regenerating overwrites existing payslip cleanly.
        req_regen = _attach_session_and_messages(
            self.factory.post(
                reverse('payslip_generate'),
                data={
                    'employee': self.employee.pk,
                    'month': 5,
                    'year': 2025,
                    'leave_days': '2.0',
                    'action': 'regenerate',
                },
            )
        )
        req_regen.user = self.user
        regen_response = payslip_generate(req_regen)
        self.assertEqual(regen_response.status_code, 302)
        payslip.refresh_from_db()
        self.assertEqual(payslip.leave_days, Decimal('2.00'))

        # Detail and history views render cleanly.
        req_detail = _attach_session_and_messages(
            self.factory.get(reverse('payslip_detail', args=[payslip.pk]))
        )
        req_detail.user = self.user
        detail_response = payslip_detail(req_detail, pk=payslip.pk)
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, payslip.net_salary_in_words)

        req_history = _attach_session_and_messages(
            self.factory.get(reverse('payslip_history'), {'year': '2025'})
        )
        req_history.user = self.user
        history_response = payslip_history(req_history)
        self.assertEqual(history_response.status_code, 200)
        self.assertContains(history_response, 'Ananya Sharma')

        # PDF export returns valid PDF bytes.
        req_pdf = _attach_session_and_messages(
            self.factory.get(reverse('payslip_pdf', args=[payslip.pk]))
        )
        req_pdf.user = self.user
        pdf_response = payslip_pdf(req_pdf, pk=payslip.pk)
        self.assertEqual(pdf_response.status_code, 200)
        self.assertEqual(pdf_response['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_response.content.startswith(b'%PDF'))
