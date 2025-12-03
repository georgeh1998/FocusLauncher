import csv
import math
from datetime import datetime

class TaxCalculator:
    def __init__(self, settings_path, rates_path):
        self.settings = self._load_settings(settings_path)
        self.rates = self._load_rates(rates_path)

    def _load_settings(self, path):
        settings = {}
        with open(path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(filter(lambda row: not row.startswith('#'), f))
            for row in reader:
                val = row['value']
                # Try to convert to int or float or bool
                if val.lower() == 'true': val = True
                elif val.lower() == 'false': val = False
                else:
                    try:
                        val = int(val)
                    except ValueError:
                        try:
                            val = float(val)
                        except ValueError:
                            pass # Keep as string
                settings[row['key']] = val
        return settings

    def _load_rates(self, path):
        rates = {}
        with open(path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(filter(lambda row: not row.startswith('#'), f))
            for row in reader:
                try:
                    rates[f"{row['category']}.{row['name']}"] = float(row['rate'])
                except ValueError:
                    pass
        return rates

    def calculate_social_insurance(self, gross_salary, is_bonus=False, age=None):
        if age is None:
            age = 2024 - self.settings.get('birth_year', 1990) # Simple age calc

        # Determine Standard Remuneration
        if is_bonus:
            # Standard Bonus Remuneration: Round down to nearest 1000
            # Cap: Health 5.73M (Annual cumulative), Pension 1.5M (Per payment)
            # For simplicity, we apply per-payment cap for Pension only here.
            standard_remuneration = math.floor(gross_salary / 1000) * 1000
            # Pension Cap
            if standard_remuneration > 1500000:
                pension_base = 1500000
            else:
                pension_base = standard_remuneration

            # Health Cap (Annual cumulative not tracked here, using per payment simplification or just raw)
            # Max annual is 5.73M. Let's assume it doesn't exceed for this single payment or user is rich.
            health_base = standard_remuneration
            if health_base > 5730000: health_base = 5730000

            # Employment Insurance is based on Gross, not Standard Remuneration
            employment_base = gross_salary

            return self._calc_ins_values(health_base, pension_base, employment_base, age)

        else:
            # Standard Monthly Remuneration (Monthly Salary)
            # Tokyu (Grade) system.
            # Simplified: Round to nearest distinct grade logic or just use gross approximation.
            # However, for correct "Validation", we should respect Commute inclusion.
            # Base = Gross (including commute).

            # Cap: Health 1.39M, Pension 650k
            standard_remuneration = self._round_to_nearest_thousand(gross_salary)

            pension_base = standard_remuneration
            if pension_base > 650000: pension_base = 650000

            health_base = standard_remuneration
            if health_base > 1390000: health_base = 1390000

            employment_base = gross_salary

            res = self._calc_ins_values(health_base, pension_base, employment_base, age)
            res['standard_monthly_remuneration'] = standard_remuneration # Though actual grade might differ slightly
            res['health_base'] = health_base
            res['pension_base'] = pension_base
            return res

    def _calc_ins_values(self, health_base, pension_base, employment_base, age):
        health_rate = self.rates.get('health_insurance.rate_employee', 0.0499)
        pension_rate = self.rates.get('welfare_pension.rate_employee', 0.0915)
        employment_rate = self.rates.get('employment_insurance.rate_employee', 0.006)
        kaigo_rate = self.rates.get('kaigo_insurance.rate_employee', 0.008)

        health_ins = math.floor(health_base * health_rate)
        welfare_pension = math.floor(pension_base * pension_rate)
        employment_ins = math.floor(employment_base * employment_rate)

        kaigo_ins = 0
        if 40 <= age < 65:
            kaigo_ins = math.floor(health_base * kaigo_rate)

        total_insurance = health_ins + welfare_pension + employment_ins + kaigo_ins

        return {
            'health': health_ins,
            'pension': welfare_pension,
            'employment': employment_ins,
            'kaigo': kaigo_ins,
            'total': total_insurance,
            'standard_remuneration_health': health_base,
            'standard_remuneration_pension': pension_base
        }

    def _round_to_nearest_thousand(self, amount):
        # Standard Remuneration roughly rounds, but let's just use exact for now or round down to thousands
        return (amount // 1000) * 1000

    def calculate_income_tax_monthly(self, monthly_gross_adjusted, monthly_social_ins, dependents):
        """
        Estimates monthly withholding tax by annualizing the income, calculating annual tax with minimal deductions,
        and dividing by 12. This is an approximation of the withholding tax table.

        monthly_gross_adjusted: Gross Salary - Non-taxable allowances (Commute)
        monthly_social_ins: Total Social Insurance amount
        """
        if monthly_gross_adjusted <= 0:
            return 0

        # Annualize
        annual_gross = monthly_gross_adjusted * 12
        annual_ins = monthly_social_ins * 12

        # Temp settings for monthly estimate (only dependents, no other special deductions usually applied at source)
        temp_settings = {
            'dependents_count': dependents,
            'has_spouse': self.settings.get('has_spouse', False),
            'ideco_monthly': 0,
            'life_insurance_yearly': 0,
            'earthquake_insurance_yearly': 0,
            'medical_expense_deduction': 0,
            'housing_loan_deduction': 0
        }

        res = self.calculate_final_tax(annual_gross, annual_ins, temp_settings)
        return math.floor(res['total_income_tax'] / 12)

    def calculate_bonus_tax(self, bonus_amount, prev_month_taxable_salary, prev_month_social_ins, dependents):
        """
        Calculates Withholding Tax for Bonus.
        Logic: Rate is based on (Previous Month Gross - Prev Month Social Ins).
        """
        if bonus_amount <= 0:
            return 0

        # Previous month salary after social insurance
        base_amount = prev_month_taxable_salary - prev_month_social_ins
        if base_amount < 0: base_amount = 0

        # Determine Rate (Simplified Table - based on 2024 approximation)
        # Table uses "Dependents" and "Salary after Social Ins" to find rate.
        # Rate is applied to (Bonus - Bonus Social Ins) <- Wait, usually rate applies to Bonus Amount AFTER Bonus Social Ins.
        # But this function argument 'bonus_amount' should be 'bonus_taxable' (after social ins).

        # Approximation of Rates (Kou-ran)
        # Rates vary from 0% to 45%
        # This is a VERY rough approximation of the "Bonus Withholding Tax Table"
        rate = 0

        # Rates are typically lower than annual marginal because it assumes standard distribution
        if base_amount < 68000:
            rate = 0
        elif base_amount < 79000:
            rate = 0.02
        elif base_amount < 252000:
            rate = 0.04 # Average of low brackets
        elif base_amount < 300000:
            rate = 0.06
        elif base_amount < 450000:
            rate = 0.08
        elif base_amount < 600000:
            rate = 0.10
        elif base_amount < 800000:
            rate = 0.14
        elif base_amount < 1000000:
            rate = 0.18
        else:
            rate = 0.24 # Goes up to 45%

        # Adjust for dependents (Roughly reduce rate bracket or rate)
        # Each dependent reduces tax liability.
        # Simplified: Reduce rate by 2% per dependent, min 0
        if dependents > 0:
            rate = max(0, rate - (dependents * 0.02))

        return math.floor(bonus_amount * rate)

    def calculate_employment_income_deduction(self, gross_salary_annual):
        # 2020 rules
        inc = gross_salary_annual
        deduction = 0
        if inc <= 550000:
            return inc # Deduction is full amount (min 550k usually but technically income is 0)
        elif inc <= 1625000:
            deduction = 550000
        elif inc <= 1800000:
            deduction = inc * 0.4 - 100000
        elif inc <= 3600000:
            deduction = inc * 0.3 + 80000
        elif inc <= 6600000:
            deduction = inc * 0.2 + 440000
        elif inc <= 8500000:
            deduction = inc * 0.1 + 1100000
        else:
            deduction = 1950000 # Cap at 8.5M+
        return math.floor(deduction)

    def _get_tax_brackets(self):
        # Try to load from rates if they exist in format 'income_tax.rate_bracket_1', etc.
        # This is a bit complex to parse dynamically unless strictly named.
        # For MVP, let's look for known keys.
        # Default brackets
        default_brackets = [
            (1950000, 0.05, 0),
            (3300000, 0.10, 97500),
            (6950000, 0.20, 427500),
            (9000000, 0.23, 636000),
            (18000000, 0.33, 1536000),
            (40000000, 0.40, 2796000),
            (float('inf'), 0.45, 4796000)
        ]

        # Check if rate_bracket_1 exists
        if 'income_tax.rate_bracket_1' in self.rates:
             # Construct from 7 brackets if available
             # Warning: This assumes limits are standard and only rates change, OR user provides a new way.
             # The CSV template only has rates. It doesn't have limits.
             # So we will update RATES only.
             new_brackets = []
             limits = [1950000, 3300000, 6950000, 9000000, 18000000, 40000000, float('inf')]
             deductions = [0, 97500, 427500, 636000, 1536000, 2796000, 4796000] # Deductions might change if rates change!
             # If user changes rates, deductions (which are purely mathematical smoothing) should change too.
             # This is too complex for simple rate swap.
             # For now, let's just update the rates in the existing tuple structure.

             for i, limit in enumerate(limits):
                 key = f'income_tax.rate_bracket_{i+1}'
                 rate = self.rates.get(key)
                 if rate is not None:
                     new_brackets.append((limit, rate, deductions[i]))
                 else:
                     # Fallback
                     new_brackets.append(default_brackets[i])
             return new_brackets

        return default_brackets

    def calculate_final_tax(self, annual_gross, annual_social_ins, settings):
        # 1. Employment Income Deduction
        emp_deduction = self.calculate_employment_income_deduction(annual_gross)
        employment_income = annual_gross - emp_deduction
        if employment_income < 0: employment_income = 0

        # 2. Basic Deduction (480,000 for most)
        basic_deduction = 480000

        # 3. Dependent Deduction (Example: 380,000 per dependent)
        dep_count = settings.get('dependents_count', 0)
        dep_deduction = dep_count * 380000

        spouse = settings.get('has_spouse', False)
        spouse_deduction = 380000 if spouse else 0 # Simplified

        # 4. Other Deductions (iDeCo, Insurance)
        ideco = settings.get('ideco_monthly', 0) * 12
        life_ins = settings.get('life_insurance_yearly', 0) # Simplification: use raw amount. Real calc has formula.
        earthquake = settings.get('earthquake_insurance_yearly', 0)
        medical = settings.get('medical_expense_deduction', 0)

        # Formula for Life Insurance Deduction (New system)
        # Simplified: max 40,000 for Income Tax
        life_ins_deduction = min(life_ins, 40000) # Very simplified

        total_deductions = (basic_deduction + dep_deduction + spouse_deduction +
                            annual_social_ins + ideco + life_ins_deduction + earthquake + medical)

        taxable_income = employment_income - total_deductions
        if taxable_income < 0: taxable_income = 0

        # Round down to nearest 1000
        taxable_income = math.floor(taxable_income / 1000) * 1000

        # Calculate Tax
        tax = 0
        brackets = self._get_tax_brackets()

        for limit, rate, deduction_amt in brackets:
            if taxable_income <= limit:
                tax = taxable_income * rate - deduction_amt
                break

        # Reconstruction Tax
        recon_tax = tax * 0.021

        total_tax = math.floor(tax + recon_tax)

        # Housing Loan Deduction (Tax Credit)
        housing_deduction = settings.get('housing_loan_deduction', 0)
        total_tax = max(0, total_tax - housing_deduction)

        return {
            'employment_income': employment_income,
            'taxable_income': taxable_income,
            'total_income_tax': total_tax,
            'deductions_detail': {
                'social_ins': annual_social_ins,
                'basic': basic_deduction,
                'ideco': ideco,
                'life_ins': life_ins_deduction
            }
        }

    def calculate_residence_tax(self, annual_gross, annual_social_ins, settings):
        # Based on previous year income, but for estimation we use current year simulation
        # 10% of taxable income (derived differently than Income Tax)

        # Employment Income Deduction (Same)
        emp_deduction = self.calculate_employment_income_deduction(annual_gross)
        employment_income = annual_gross - emp_deduction

        # Deductions for Residence Tax (Basic deduction is 430,000, not 480,000)
        basic_deduction = 430000

        dep_count = settings.get('dependents_count', 0)
        dep_deduction = dep_count * 330000 # Different from Income Tax (380k)

        spouse = settings.get('has_spouse', False)
        spouse_deduction = 330000 if spouse else 0

        ideco = settings.get('ideco_monthly', 0) * 12
        # Life ins deduction max is different (28,000)
        life_ins = settings.get('life_insurance_yearly', 0)
        life_ins_deduction = min(life_ins, 28000)

        total_deductions = (basic_deduction + dep_deduction + spouse_deduction +
                            annual_social_ins + ideco + life_ins_deduction)

        taxable_income = employment_income - total_deductions
        if taxable_income < 0: taxable_income = 0

        taxable_income = math.floor(taxable_income / 1000) * 1000

        residence_tax_rate = self.rates.get('residence_tax.rate_standard', 0.10)
        income_based_tax = math.floor(taxable_income * residence_tax_rate)

        # Per capita tax (Kintowari) - roughly 5000 yen
        per_capita = 5000

        # Furusato Nozei Deduction
        # Simplified: (Contribution - 2000) * Rate... it's complex.
        # It subtracts from the calculated tax.
        furusato = settings.get('furusato_nozei_planned', 0)
        furusato_deduction = 0
        if furusato > 2000:
            # Very rough estimate of deduction
            furusato_deduction = furusato - 2000

        total_tax = max(0, income_based_tax + per_capita - furusato_deduction)

        return total_tax, income_based_tax + per_capita # Return (After Furusato, Before Furusato)

    def calculate_furusato_limit(self, income_tax_data, residence_tax_before_furusato):
        # Limit is roughly 20% of Residence Tax Income Share?
        # Actually: (Residence Tax Income Share * 20%) / (100% - 10% - Income Tax Rate * 1.021) + 2000
        # This is the "Special Deduction" limit formula.

        # Need marginal income tax rate
        taxable = income_tax_data['taxable_income']
        brackets = [(l, r) for l, r, d in self._get_tax_brackets()] # Simplify for just limits/rates

        marginal_rate = 0.05
        for limit, rate in brackets:
            if taxable <= limit:
                marginal_rate = rate
                break
            # If > limit, keep checking next bracket.
            # If it's the last one, it stays 0.45
            marginal_rate = rate

        residence_tax_income_share = residence_tax_before_furusato - 5000 # Subtract per capita

        # Formula:
        # Limit ~= ResidenceTaxIncomeShare * 0.2 / (0.9 - MarginalRate*1.021) + 2000
        denominator = (0.9 - marginal_rate * 1.021)
        if denominator <= 0: denominator = 0.01 # Safety

        limit = (residence_tax_income_share * 0.2) / denominator + 2000
        return math.floor(limit)
