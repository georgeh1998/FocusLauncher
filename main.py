import csv
import os
import math
from src.calculator import TaxCalculator

def main():
    # Paths
    input_dir = 'input'
    output_dir = 'output'

    # Check for templates if real files don't exist
    def check_and_get_path(filename):
        real_path = os.path.join(input_dir, filename)
        if not os.path.exists(real_path):
            # Check for template
            template_path = real_path + '.template'
            if os.path.exists(template_path):
                # If template exists but real file doesn't, warn user but maybe use template for demo?
                # Better to fail and ask user to copy.
                print(f"Error: {filename} not found in input/ directory. Please copy {filename}.template to {filename} and edit it.")
                return None
            else:
                print(f"Error: {filename} and its template not found.")
                return None
        return real_path

    salary_csv = check_and_get_path('salary_history.csv')
    settings_csv = check_and_get_path('personal_settings.csv')
    rates_csv = check_and_get_path('rates.csv')

    if not (salary_csv and settings_csv and rates_csv):
        return

    # Initialize Calculator
    calc = TaxCalculator(settings_csv, rates_csv)

    # Load Salary Data
    salary_data = []
    with open(salary_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(filter(lambda row: not row.startswith('#'), f))
        for row in reader:
            salary_data.append(row)

    # --- Calculations ---

    report_lines = []
    report_lines.append(f"--- Tax & Insurance Simulation Report ---")
    report_lines.append(f"Target Year: {calc.settings.get('target_year')}")
    report_lines.append("")

    total_gross_pay_taxable = 0
    total_social_ins_actual = 0
    total_tax_actual = 0
    total_social_ins_calc = 0
    total_tax_withholding_calc = 0

    monthly_details = []

    last_standard_remuneration = 0
    # Keep track of previous month for bonus tax calc
    prev_month_taxable = 0 # This is Gross Taxable (before Social Ins)
    prev_month_social_ins = 0

    # Process each month
    for entry in salary_data:
        date = entry['payment_date']
        base = int(entry['base_salary'] or 0)
        overtime = int(entry['overtime_pay'] or 0)
        commute = int(entry['commuting_allowance'] or 0)
        housing = int(entry['housing_allowance'] or 0)
        other = int(entry['other_allowance'] or 0)
        bonus = int(entry['bonus'] or 0)

        # Gross including commute (for Social Ins)
        gross_with_commute = base + overtime + commute + housing + other
        # Gross excluding commute (for Tax, usually)
        gross_for_tax_monthly = base + overtime + housing + other

        # 1. Social Insurance (Monthly)
        ins_res_monthly = calc.calculate_social_insurance(gross_with_commute, is_bonus=False)
        last_standard_remuneration = ins_res_monthly.get('standard_monthly_remuneration', 0)

        total_monthly_ins_only = ins_res_monthly['total']

        # Bonus Insurance (if any)
        ins_res_bonus = {'total': 0, 'standard_remuneration_health': 0}
        total_ins_month = total_monthly_ins_only

        if bonus > 0:
            ins_res_bonus = calc.calculate_social_insurance(bonus, is_bonus=True)
            total_ins_month += ins_res_bonus['total']

        # Compare with actual
        actual_ins = entry.get('social_insurance_paid')
        actual_ins = int(actual_ins) if actual_ins else 0

        # 2. Income Tax (Monthly Withholding)
        # Taxable for withholding (Monthly Salary) = Gross(Monthly Taxable) - Monthly Social Ins
        taxable_base_monthly = gross_for_tax_monthly - total_monthly_ins_only
        if taxable_base_monthly < 0: taxable_base_monthly = 0

        # Calculate Monthly Withholding Tax
        withholding_tax_monthly = calc.calculate_income_tax_monthly(
            taxable_base_monthly,
            total_monthly_ins_only,
            calc.settings.get('dependents_count', 0)
        )

        # Calculate Bonus Withholding Tax
        withholding_tax_bonus = 0
        if bonus > 0:
            # Bonus Taxable Base
            # Need previous month's data. If first month is bonus month, might be inaccurate without history.
            # Fallback to current month if prev is 0 (approx)
            ref_taxable_gross = prev_month_taxable if prev_month_taxable > 0 else gross_for_tax_monthly
            ref_ins = prev_month_social_ins if prev_month_social_ins > 0 else total_monthly_ins_only

            # Bonus tax is based on Bonus Amount (minus bonus social ins)
            bonus_net = bonus - ins_res_bonus['total']

            # Pass Previous Month Gross and Previous Month Ins.
            # The function calculates Net (Gross - Ins) internally to find the rate.
            withholding_tax_bonus = calc.calculate_bonus_tax(
                bonus_net,
                ref_taxable_gross,
                ref_ins,
                calc.settings.get('dependents_count', 0)
            )

        total_withholding_tax = withholding_tax_monthly + withholding_tax_bonus

        actual_tax = entry.get('tax_paid')
        actual_tax = int(actual_tax) if actual_tax else 0

        # Update Globals
        total_gross_pay_taxable += (gross_for_tax_monthly + bonus)
        total_social_ins_actual += actual_ins
        total_tax_actual += actual_tax
        total_social_ins_calc += total_ins_month
        total_tax_withholding_calc += total_withholding_tax

        monthly_details.append({
            'date': date,
            'gross_total': gross_with_commute + bonus,
            'std_monthly_rem': ins_res_monthly.get('standard_monthly_remuneration', 0),
            'std_bonus_rem': ins_res_bonus.get('standard_remuneration_health', 0) if bonus > 0 else 0,
            'ins_calc': total_ins_month,
            'ins_actual': actual_ins,
            'tax_calc': total_withholding_tax,
            'tax_actual': actual_tax,
            'diff_ins': actual_ins - total_ins_month,
            'diff_tax': actual_tax - total_withholding_tax
        })

        # Set Previous Month Data for next loop
        prev_month_taxable = gross_for_tax_monthly # Gross Taxable
        prev_month_social_ins = total_monthly_ins_only

    # --- Annual Calculations ---

    annual_tax_res = calc.calculate_final_tax(total_gross_pay_taxable, total_social_ins_calc, calc.settings)

    # Next Year Residence Tax
    res_tax_next_year, res_tax_before_furusato = calc.calculate_residence_tax(total_gross_pay_taxable, total_social_ins_calc, calc.settings)

    # Furusato Limit
    furusato_limit = calc.calculate_furusato_limit(annual_tax_res, res_tax_before_furusato)

    # Next Year Estimated Insurance (Monthly * 12)
    # Using the last simulated standard remuneration
    if last_standard_remuneration > 0:
        next_year_monthly_ins = calc.calculate_social_insurance(last_standard_remuneration, is_bonus=False)
        next_year_annual_ins_est = next_year_monthly_ins['total'] * 12
    else:
        next_year_annual_ins_est = 0

    # Overtime Rate
    prescribed_hours = calc.settings.get('monthly_prescribed_hours', 160)
    # Most recent base pay for rate
    last_base = 0
    if salary_data:
        last_base = int(salary_data[-1]['base_salary'] or 0)
    overtime_rate = math.floor(last_base / prescribed_hours * 1.25)

    # --- Writing Output ---

    # 1. Summary Text
    report_lines.append("## Summary (Annual Estimates based on Input Data)")
    report_lines.append(f"Total Gross Income (Taxable Base): {total_gross_pay_taxable:,} JPY")
    report_lines.append(f"Total Social Insurance (Calc): {total_social_ins_calc:,} JPY")
    report_lines.append(f"Total Income Tax (Annual Liability): {annual_tax_res['total_income_tax']:,} JPY")
    report_lines.append(f"  (Withholding Total Calc: {total_tax_withholding_calc:,} JPY)")
    report_lines.append(f"  (Adjustment Refund/Payment: {total_tax_withholding_calc - annual_tax_res['total_income_tax']:,} JPY)")
    report_lines.append("")
    report_lines.append(f"## Next Year Estimates")
    report_lines.append(f"Residence Tax (Payable Next Year): {res_tax_next_year:,} JPY")
    report_lines.append(f"Estimated Annual Social Insurance (Based on current std remuneration): {next_year_annual_ins_est:,} JPY")
    report_lines.append(f"Furusato Nozei Max Limit (Estimate): {furusato_limit:,} JPY")
    report_lines.append("")
    report_lines.append(f"## Wages")
    report_lines.append(f"Estimated Overtime Hourly Rate: {overtime_rate:,} JPY")
    report_lines.append(f"Last Standard Monthly Remuneration: {last_standard_remuneration:,} JPY")
    report_lines.append("")
    report_lines.append("## Monthly Validation")
    report_lines.append("Date | Gross(Total) | Std.Mon.Rem | Std.Bonus.Rem | Ins(Calc) | Ins(Act) | Diff | Tax(Calc) | Tax(Act) | Diff")
    report_lines.append("--- | --- | --- | --- | --- | --- | --- | --- | --- | ---")
    for m in monthly_details:
        report_lines.append(f"{m['date']} | {m['gross_total']:,} | {m['std_monthly_rem']:,} | {m['std_bonus_rem']:,} | {m['ins_calc']:,} | {m['ins_actual']:,} | {m['diff_ins']:,} | {m['tax_calc']:,} | {m['tax_actual']:,} | {m['diff_tax']:,}")

    with open(os.path.join(output_dir, 'summary_report.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(report_lines))

    print(f"Calculation complete. Check {output_dir}/summary_report.md")

if __name__ == '__main__':
    main()
