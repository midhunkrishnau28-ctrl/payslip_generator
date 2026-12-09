"""
Payroll calculation utilities and helper services.
"""
import calendar
from decimal import Decimal, ROUND_HALF_UP

TWO_PLACES = Decimal('0.01')
HUNDRED = Decimal('100')


def round_currency(value: Decimal) -> Decimal:
    """Round a Decimal monetary value to 2 decimal places using half-up rounding."""
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def calculate_salary_breakdown(
    basic_salary: Decimal,
    hra_percent: Decimal,
    da_percent: Decimal,
    other_allowances_percent: Decimal,
    esi_percent: Decimal,
    pf_percent: Decimal,
    month: int,
    year: int,
    leave_days: Decimal,
) -> dict[str, Decimal | int]:
    """
    Calculate monthly salary earnings, leave deductions, statutory deductions,
    and net pay for an employee.

    All monetary figures are returned as Decimal values rounded to 2 decimal places.
    """
    if not 1 <= month <= 12:
        raise ValueError('Month must be between 1 and 12.')
    if year < 1900 or year > 2100:
        raise ValueError('Year must be between 1900 and 2100.')

    basic = round_currency(Decimal(basic_salary))
    hra_pct = Decimal(hra_percent)
    da_pct = Decimal(da_percent)
    other_pct = Decimal(other_allowances_percent)
    esi_pct = Decimal(esi_percent)
    pf_pct = Decimal(pf_percent)
    leaves = Decimal(leave_days)

    if basic < Decimal('0.00'):
        raise ValueError('Basic salary cannot be negative.')

    for label, pct in (
        ('HRA', hra_pct),
        ('DA', da_pct),
        ('Other Allowances', other_pct),
        ('ESI', esi_pct),
        ('PF', pf_pct),
    ):
        if pct < Decimal('0') or pct > HUNDRED:
            raise ValueError(f'{label} percentage must be between 0 and 100.')

    # Total calendar days in the selected month represent the working days base.
    working_days = calendar.monthrange(year, month)[1]
    working_days_dec = Decimal(working_days)

    if leaves < Decimal('0') or leaves > working_days_dec:
        raise ValueError(
            f'Leave days must be between 0 and {working_days} for the selected month.'
        )

    # Calculate monthly allowances as percentages of basic salary.
    hra = round_currency(basic * hra_pct / HUNDRED)
    da = round_currency(basic * da_pct / HUNDRED)
    other_allowances = round_currency(basic * other_pct / HUNDRED)

    # Gross salary before leave deductions.
    gross_salary = round_currency(basic + hra + da + other_allowances)

    # Daily pay rate based on total calendar days in the month.
    per_day_salary = round_currency(gross_salary / working_days_dec)

    # Loss of Pay (LOP) for leave taken; cap at gross_salary on full-month leave
    # to prevent rounding drift from producing a negative earned gross.
    if leaves == working_days_dec:
        loss_of_pay_amount = gross_salary
    else:
        loss_of_pay_amount = min(
            gross_salary,
            round_currency(per_day_salary * leaves),
        )

    # Earned gross after deducting Loss of Pay.
    earned_gross = round_currency(gross_salary - loss_of_pay_amount)

    # ESI is computed on earned gross.
    esi_deduction = round_currency(earned_gross * esi_pct / HUNDRED)

    # PF is computed on basic salary proportionally adjusted for leave taken.
    if leaves > Decimal('0'):
        paid_ratio = (working_days_dec - leaves) / working_days_dec
        adjusted_basic = basic * paid_ratio
    else:
        adjusted_basic = basic

    pf_deduction = round_currency(adjusted_basic * pf_pct / HUNDRED)

    # Total deductions and final net payable salary.
    total_deductions = round_currency(esi_deduction + pf_deduction)
    net_salary = round_currency(earned_gross - total_deductions)

    return {
        'working_days': working_days,
        'leave_days': round_currency(leaves),
        'per_day_salary': per_day_salary,
        'loss_of_pay_amount': loss_of_pay_amount,
        'basic': basic,
        'hra': hra,
        'da': da,
        'other_allowances': other_allowances,
        'gross_salary': gross_salary,
        'earned_gross': earned_gross,
        'esi_deduction': esi_deduction,
        'pf_deduction': pf_deduction,
        'total_deductions': total_deductions,
        'net_salary': net_salary,
    }


def _two_digit_words(number: int) -> str:
    """Convert an integer between 0 and 99 into English words."""
    ones = (
        '', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight',
        'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen',
        'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen',
    )
    tens = (
        '', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy',
        'Eighty', 'Ninety',
    )
    if number < 20:
        return ones[number]
    ten_part = tens[number // 10]
    one_part = ones[number % 10]
    return f'{ten_part} {one_part}'.strip()


def _integer_to_indian_words(number: int) -> str:
    """Convert a non-negative integer into English words (Indian numbering)."""
    if number == 0:
        return 'Zero'

    parts = []
    crores = number // 10_000_000
    number %= 10_000_000
    if crores:
        parts.append(f'{_integer_to_indian_words(crores)} Crore')

    lakhs = number // 100_000
    number %= 100_000
    if lakhs:
        parts.append(f'{_two_digit_words(lakhs)} Lakh')

    thousands = number // 1_000
    number %= 1_000
    if thousands:
        parts.append(f'{_two_digit_words(thousands)} Thousand')

    hundreds = number // 100
    number %= 100
    if hundreds:
        parts.append(f'{_two_digit_words(hundreds)} Hundred')

    if number:
        parts.append(_two_digit_words(number))

    return ' '.join(parts)


def amount_to_words(amount: Decimal) -> str:
    """Convert a monetary Decimal amount into human-readable currency words."""
    rounded = round_currency(Decimal(amount))
    prefix = 'Minus ' if rounded < Decimal('0.00') else ''
    absolute = abs(rounded)

    rupees = int(absolute)
    paise = int((absolute - Decimal(rupees)) * 100)

    rupee_words = _integer_to_indian_words(rupees)
    rupee_label = 'Rupee' if rupees == 1 else 'Rupees'

    if paise:
        paise_words = _integer_to_indian_words(paise)
        paise_label = 'Paise'
        return f'{prefix}{rupee_words} {rupee_label} and {paise_words} {paise_label} Only'

    return f'{prefix}{rupee_words} {rupee_label} Only'
