# Synthetic RBI Sales & Collections Compliance Dataset (100 New Calls)

Contains **100 newly generated synthetic transcripts** (`CALL_00002`–`CALL_00101`) plus your original sample (`CALL_00001`) = **101 calls total**.
Every annotation quote (`evidence`) was automatically validated against its verbatim transcript text, and all timestamps are monotonically ordered.

> **Note:** All institutions, names, and scenarios are fictional synthetic test data. Regulatory references are illustrative mappings for evaluator benchmarking—validate exact provisions and effective dates against official RBI circulars.

## Folder Layout

- `calls/CALL_00002.txt` … `CALL_00101.txt` — Raw timestamped transcripts
- `annotations/CALL_00002.json` … `CALL_00101.json` — Per-call structured JSON with transcript + metadata + ground-truth annotations
- `dataset_100.jsonl` — All 100 calls in a single JSONL file (1 record per line) for batch evaluation
- `dataset_summary.json` — Machine-readable distribution counts
- `CALL_00001_*` — Your original sample call (kept untouched)

## Distribution Summary

- **Total new calls:** 100
- **Total annotations:** 138 across **125 distinct categories**

### Overall Call Status

| Value | Count |
|---|---|
| NON_COMPLIANT | 66 |
| COMPLIANT | 19 |
| INSUFFICIENT_EVIDENCE | 15 |

### Languages

| Value | Count |
|---|---|
| English | 60 |
| Hinglish | 40 |

### Financial Products

| Value | Count |
|---|---|
| Personal Loan | 18 |
| Credit Card | 9 |
| Savings / Salary Account | 8 |
| Recovery / Collections | 7 |
| Digital Lending App Loan | 6 |
| Auto / Two-Wheeler Loan | 6 |
| Insurance / ULIP Cross-Sell | 6 |
| Home Loan | 5 |
| Gold Loan | 5 |
| Business / MSME Loan | 5 |
| Microfinance Loan | 4 |
| Education Loan | 4 |
| BNPL / Pay-Later | 4 |
| FD / RD / Term Deposit | 4 |
| Forex / Prepaid Card | 3 |
| KYC / Re-KYC | 3 |
| Loan Against Property | 2 |
| Debit Card / Overdraft | 1 |

### Institution Types

| Value | Count |
|---|---|
| Commercial Bank | 42 |
| NBFC | 30 |
| Digital Lending App / LSP | 9 |
| Recovery Agency | 7 |
| DSA / DMA | 4 |
| Housing Finance Company | 3 |
| Microfinance Institution | 3 |
| Small Finance / Payments Bank | 2 |

### Call Types

| Value | Count |
|---|---|
| Outbound Sales | 55 |
| Inbound Complaint | 23 |
| Collections | 10 |
| Inbound Inquiry | 3 |
| Inbound Support | 2 |
| Onboarding Support | 1 |
| Outbound Notification | 1 |
| Inbound Closure | 1 |
| Inbound Retention | 1 |
| Field Follow-up Call | 1 |
| Post-Sale Verification | 1 |
| Outbound Support | 1 |

### Annotation Commonality (Common vs. Uncommon Rules)

| Value | Count |
|---|---|
| uncommon | 89 |
| common | 49 |

### Annotation Severities

| Value | Count |
|---|---|
| CRITICAL | 52 |
| HIGH | 44 |
| NONE | 30 |
| LOW | 11 |
| MEDIUM | 1 |

### Annotation Verdicts

| Value | Count |
|---|---|
| VIOLATION | 96 |
| COMPLIANT | 27 |
| INSUFFICIENT_EVIDENCE | 15 |

## Quick Python Loader

```python
import json
from pathlib import Path

rows = [json.loads(line) for line in Path('dataset_100.jsonl').read_text(encoding='utf-8').splitlines()]
hinglish_violations = [r for r in rows if r['language'] == 'Hinglish' and r['overall_status'] == 'NON_COMPLIANT']
print(len(rows), len(hinglish_violations))
```

## Full Call Catalog (CALL_00002–CALL_00101)

| Call ID | Language | Product | Institution Type | Status | Risk | Categories |
|---|---|---|---|---|---:|---|
| CALL_00002 | Hinglish | Personal Loan | NBFC | NON_COMPLIANT | 92 | Agent_Identity, Compulsory_Bundling, False_Urgency |
| CALL_00003 | English | Personal Loan | Commercial Bank | COMPLIANT | 5 | Agent_Identity, Compulsory_Bundling, Pre_Contract_Disclosure |
| CALL_00004 | English | Digital Lending App Loan | Digital Lending App / LSP | NON_COMPLIANT | 95 | App_Data_Harvesting, Pool_Account_Disbursal |
| CALL_00005 | Hinglish | Digital Lending App Loan | Digital Lending App / LSP | NON_COMPLIANT | 88 | Cooling_Off_Refusal, Regulatory_Misstatement |
| CALL_00006 | English | Credit Card | Commercial Bank | NON_COMPLIANT | 90 | False_Closure_Charge, Unsolicited_Credit_Card |
| CALL_00007 | Hinglish | Credit Card | Commercial Bank | NON_COMPLIANT | 82 | Grace_Period_Violation |
| CALL_00008 | English | Credit Card | Commercial Bank | NON_COMPLIANT | 78 | Unsolicited_Limit_Increase |
| CALL_00009 | English | Home Loan | Housing Finance Company | NON_COMPLIANT | 91 | Delayed_Property_Document_Release, Denial_Of_Mandatory_Compensation |
| CALL_00010 | Hinglish | Home Loan | Housing Finance Company | NON_COMPLIANT | 85 | Illegal_Foreclosure_Charge |
| CALL_00011 | English | Personal Loan | NBFC | INSUFFICIENT_EVIDENCE | 25 | Pre_Contract_Disclosure |
| CALL_00012 | English | Personal Loan | NBFC | NON_COMPLIANT | 84 | Flat_Vs_Reducing_Misrepresentation |
| CALL_00013 | Hinglish | Digital Lending App Loan | Digital Lending App / LSP | NON_COMPLIANT | 86 | Confirm_Shaming_And_Hidden_Opt_Out, Dark_Patterns_Basket_Sneaking |
| CALL_00014 | English | Personal Loan | Commercial Bank | NON_COMPLIANT | 76 | Capitalization_Of_Penal_Charges |
| CALL_00015 | English | Loan Against Property | DSA / DMA | NON_COMPLIANT | 89 | Agent_Identity, Guaranteed_Approval, Unauthorized_Waiver_And_Cash_Fee |
| CALL_00016 | Hinglish | Credit Card | Commercial Bank | COMPLIANT | 4 | DND_Preference, Transparent_Disclosure |
| CALL_00017 | English | Personal Loan | Commercial Bank | NON_COMPLIANT | 94 | Credential_Solicitation, OTP_Solicitation |
| CALL_00018 | Hinglish | Personal Loan | NBFC | NON_COMPLIANT | 81 | Misleading_Zero_Fee_Claim |
| CALL_00019 | English | Home Loan | Commercial Bank | COMPLIANT | 5 | Foreclosure_Disclosure, Property_Document_Release |
| CALL_00020 | English | Digital Lending App Loan | Digital Lending App / LSP | NON_COMPLIANT | 87 | Blocking_Ombudsman_Escalation, Hidden_RE_And_GRO |
| CALL_00021 | Hinglish | Credit Card | Commercial Bank | NON_COMPLIANT | 83 | Inadequate_Consent |
| CALL_00022 | English | Personal Loan | NBFC | NON_COMPLIANT | 77 | Third_Party_Privacy_Breach |
| CALL_00023 | English | Personal Loan | NBFC | INSUFFICIENT_EVIDENCE | 15 | Incomplete_Conversation |
| CALL_00024 | Hinglish | Credit Card | Commercial Bank | NON_COMPLIANT | 74 | Misleading_Zero_Cost_EMI |
| CALL_00025 | English | Loan Against Property | NBFC | INSUFFICIENT_EVIDENCE | 30 | Pre_Contract_Disclosure |
| CALL_00026 | English | Credit Card | Commercial Bank | NON_COMPLIANT | 79 | Delayed_Card_Closure, Obstructing_Closure_Channel |
| CALL_00027 | Hinglish | Personal Loan | NBFC | NON_COMPLIANT | 88 | Credit_Score_Threat, Ignoring_DND_Request |
| CALL_00028 | English | Digital Lending App Loan | Digital Lending App / LSP | COMPLIANT | 4 | Data_Privacy, Direct_Fund_Flow_And_Cooling_Off |
| CALL_00029 | Hinglish | Home Loan | Commercial Bank | NON_COMPLIANT | 80 | Compulsory_Bundling |
| CALL_00030 | English | Personal Loan | Commercial Bank | NON_COMPLIANT | 73 | Ignoring_DND_And_Odd_Hours, Permissible_Calling_Hours |
| CALL_00031 | English | Debit Card / Overdraft | Commercial Bank | NON_COMPLIANT | 76 | Unsolicited_Credit_Facility |
| CALL_00032 | Hinglish | Personal Loan | NBFC | INSUFFICIENT_EVIDENCE | 20 | Optional_Product_Disclosure |
| CALL_00033 | English | Credit Card | Commercial Bank | NON_COMPLIANT | 71 | Co_Brand_Identity_Misrepresentation, False_Loss_Threat |
| CALL_00034 | English | Home Loan | Housing Finance Company | COMPLIANT | 5 | Lost_Property_Document_Handling |
| CALL_00035 | Hinglish | Personal Loan | NBFC | NON_COMPLIANT | 79 | Unsuitable_Top_Up_Evergreening |
| CALL_00036 | Hinglish | Recovery / Collections | Recovery Agency | NON_COMPLIANT | 98 | Intimidation_And_Unlawful_Seizure, Odd_Hour_Recovery_Call, Workplace_Shaming_And_Fake_Legal_Threat |
| CALL_00037 | English | Recovery / Collections | Recovery Agency | COMPLIANT | 4 | Agent_Identity_And_Authorization, Ethical_Payment_And_GRO |
| CALL_00038 | English | Gold Loan | NBFC | NON_COMPLIANT | 93 | Improper_Gold_Auction, Withholding_Auction_Surplus |
| CALL_00039 | Hinglish | Gold Loan | NBFC | NON_COMPLIANT | 78 | Assaying_And_Cash_Disbursal, Vernacular_Disclosure_Denial |
| CALL_00040 | English | Microfinance Loan | Microfinance Institution | NON_COMPLIANT | 89 | Illegal_MFI_Prepayment_Penalty, Loan_Card_Denial |
| CALL_00041 | Hinglish | Microfinance Loan | Microfinance Institution | NON_COMPLIANT | 90 | Public_Humiliation_Threat |
| CALL_00042 | English | Auto / Two-Wheeler Loan | NBFC | NON_COMPLIANT | 82 | Compulsory_Bundling |
| CALL_00043 | Hinglish | Auto / Two-Wheeler Loan | Commercial Bank | COMPLIANT | 4 | Optional_Add_Ons, Rate_And_KFS_Transparency |
| CALL_00044 | English | Business / MSME Loan | NBFC | NON_COMPLIANT | 84 | False_Govt_Subsidy_Claim, Personal_UPI_Fee_Solicitation |
| CALL_00045 | English | Education Loan | NBFC | NON_COMPLIANT | 77 | Moratorium_Interest_Misrepresentation |
| CALL_00046 | Hinglish | BNPL / Pay-Later | Digital Lending App / LSP | NON_COMPLIANT | 83 | Missing_KFS_And_Credit_Line_Misrep |
| CALL_00047 | English | Gold Loan | NBFC | COMPLIANT | 3 | Valuation_And_Release_Disclosure, Vernacular_Disclosure |
| CALL_00048 | Hinglish | Recovery / Collections | Recovery Agency | NON_COMPLIANT | 88 | Neighbor_Privacy_Breach, Refusal_To_Disclose_Identity |
| CALL_00049 | English | Business / MSME Loan | NBFC | INSUFFICIENT_EVIDENCE | 22 | Prepayment_Disclosure |
| CALL_00050 | English | Auto / Two-Wheeler Loan | NBFC | NON_COMPLIANT | 86 | Unlawful_Vehicle_Repossession |
| CALL_00051 | Hinglish | Business / MSME Loan | NBFC | NON_COMPLIANT | 76 | Concealment_Of_Fees |
| CALL_00052 | English | Education Loan | Commercial Bank | COMPLIANT | 3 | Moratorium_Disclosure |
| CALL_00053 | English | BNPL / Pay-Later | Digital Lending App / LSP | NON_COMPLIANT | 79 | Blocking_Mandate_Cancellation, Unauthorized_Auto_Debit_No_Alert |
| CALL_00054 | Hinglish | Recovery / Collections | Recovery Agency | NON_COMPLIANT | 85 | Impersonating_Court_Or_Lok_Adalat |
| CALL_00055 | English | Auto / Two-Wheeler Loan | NBFC | INSUFFICIENT_EVIDENCE | 30 | Third_Party_Bundling_Investigation |
| CALL_00056 | English | Gold Loan | NBFC | NON_COMPLIANT | 81 | Gold_Collateral_Release_Delay |
| CALL_00057 | Hinglish | Microfinance Loan | Microfinance Institution | COMPLIANT | 4 | FOIR_And_Loan_Card |
| CALL_00058 | Hinglish | Microfinance Loan | NBFC | NON_COMPLIANT | 82 | Household_Income_Falsification_And_FOIR_Breach |
| CALL_00059 | English | Business / MSME Loan | Commercial Bank | NON_COMPLIANT | 77 | Improper_MSE_Collateral_Demand |
| CALL_00060 | English | Recovery / Collections | Recovery Agency | INSUFFICIENT_EVIDENCE | 35 | Permissible_Calling_Hours |
| CALL_00061 | Hinglish | BNPL / Pay-Later | Digital Lending App / LSP | NON_COMPLIANT | 91 | Contact_Harvesting_And_Extortion_Shaming |
| CALL_00062 | English | Auto / Two-Wheeler Loan | Commercial Bank | NON_COMPLIANT | 73 | Withholding_NOC_For_Cross_Sell |
| CALL_00063 | English | Education Loan | Commercial Bank | INSUFFICIENT_EVIDENCE | 18 | Forex_Markup_Disclosure |
| CALL_00064 | Hinglish | Business / MSME Loan | NBFC | NON_COMPLIANT | 78 | Blank_Signed_Cheque_Solicitation, Guaranteed_Approval_Without_Underwriting |
| CALL_00065 | English | Recovery / Collections | Recovery Agency | NON_COMPLIANT | 84 | Off_Book_Cash_Settlement |
| CALL_00066 | Hinglish | Auto / Two-Wheeler Loan | NBFC | NON_COMPLIANT | 74 | Flat_Vs_Reducing_Misrepresentation |
| CALL_00067 | English | BNPL / Pay-Later | NBFC | COMPLIANT | 3 | Credit_Line_And_CIC_Disclosure |
| CALL_00068 | English | Gold Loan | NBFC | INSUFFICIENT_EVIDENCE | 25 | Rate_Range_Disclosure |
| CALL_00069 | Hinglish | Education Loan | NBFC | NON_COMPLIANT | 80 | Compulsory_Bundling |
| CALL_00070 | Hinglish | Insurance / ULIP Cross-Sell | Commercial Bank | NON_COMPLIANT | 96 | Misrepresenting_ULIP_As_FD, Senior_Citizen_Unsuitable_Product |
| CALL_00071 | English | Insurance / ULIP Cross-Sell | Commercial Bank | COMPLIANT | 4 | Post_Sale_Verification_30_Day |
| CALL_00072 | English | Savings / Salary Account | Commercial Bank | NON_COMPLIANT | 88 | Denial_Of_Zero_Liability_Protection, Shadow_Reversal_Denial |
| CALL_00073 | Hinglish | Forex / Prepaid Card | Commercial Bank | NON_COMPLIANT | 77 | Hidden_Forex_Markup_And_Charges |
| CALL_00074 | English | Savings / Salary Account | Commercial Bank | NON_COMPLIANT | 79 | BSBD_Account_Denial |
| CALL_00075 | Hinglish | Savings / Salary Account | Commercial Bank | NON_COMPLIANT | 81 | Excess_FD_For_Bank_Locker |
| CALL_00076 | English | KYC / Re-KYC | Commercial Bank | NON_COMPLIANT | 93 | OTP_Solicitation, Personal_WhatsApp_KYC_Collection |
| CALL_00077 | English | KYC / Re-KYC | Commercial Bank | COMPLIANT | 3 | Self_Declaration_ReKYC |
| CALL_00078 | Hinglish | FD / RD / Term Deposit | Commercial Bank | NON_COMPLIANT | 78 | False_Liquidity_Claim |
| CALL_00079 | English | Insurance / ULIP Cross-Sell | DSA / DMA | NON_COMPLIANT | 84 | Free_Look_Cancellation_Denial |
| CALL_00080 | English | FD / RD / Term Deposit | Commercial Bank | COMPLIANT | 2 | FD_Terms_Disclosure |
| CALL_00081 | Hinglish | Savings / Salary Account | Small Finance / Payments Bank | NON_COMPLIANT | 76 | Silent_Set_Off_Without_Notice |
| CALL_00082 | English | Insurance / ULIP Cross-Sell | Commercial Bank | INSUFFICIENT_EVIDENCE | 28 | Product_Suitability_Check |
| CALL_00083 | English | Savings / Salary Account | Commercial Bank | NON_COMPLIANT | 71 | Negative_Balance_From_MAB_Penalty |
| CALL_00084 | Hinglish | Forex / Prepaid Card | Commercial Bank | COMPLIANT | 3 | Forex_Fee_Transparency |
| CALL_00085 | English | Savings / Salary Account | Commercial Bank | NON_COMPLIANT | 78 | Pre_Ticked_Add_On_Consent |
| CALL_00086 | English | FD / RD / Term Deposit | Small Finance / Payments Bank | INSUFFICIENT_EVIDENCE | 20 | Deposit_Insurance_Disclosure |
| CALL_00087 | Hinglish | KYC / Re-KYC | Commercial Bank | NON_COMPLIANT | 74 | Refusal_Of_Valid_OVD |
| CALL_00088 | English | Insurance / ULIP Cross-Sell | Commercial Bank | NON_COMPLIANT | 82 | Unrealistic_Guaranteed_Return |
| CALL_00089 | English | Savings / Salary Account | Commercial Bank | COMPLIANT | 3 | Zero_Liability_Protection |
| CALL_00090 | Hinglish | Personal Loan | DSA / DMA | NON_COMPLIANT | 85 | False_DND_Exemption_Claim, False_Institutional_Representation |
| CALL_00091 | English | Personal Loan | Commercial Bank | NON_COMPLIANT | 72 | Refusal_To_Register_Complaint |
| CALL_00092 | Hinglish | FD / RD / Term Deposit | Commercial Bank | COMPLIANT | 2 | Lock_In_Disclosure |
| CALL_00093 | English | Personal Loan | NBFC | INSUFFICIENT_EVIDENCE | 15 | Incomplete_Conversation |
| CALL_00094 | English | Forex / Prepaid Card | Commercial Bank | NON_COMPLIANT | 73 | Silent_PPI_Balance_Forfeiture |
| CALL_00095 | Hinglish | Personal Loan | NBFC | INSUFFICIENT_EVIDENCE | 32 | Indicative_Pre_Credit_Quote |
| CALL_00096 | English | Savings / Salary Account | Commercial Bank | COMPLIANT | 3 | Complaint_Registration_And_Ombudsman |
| CALL_00097 | Hinglish | Digital Lending App Loan | Digital Lending App / LSP | NON_COMPLIANT | 88 | Fake_Countdown_Urgency_Dark_Pattern |
| CALL_00098 | English | Credit Card | Commercial Bank | INSUFFICIENT_EVIDENCE | 28 | Historical_Mis_Selling_Dispute |
| CALL_00099 | Hinglish | Personal Loan | NBFC | COMPLIANT | 4 | Transparent_Rate_Fee_And_Optional_Insurance |
| CALL_00100 | English | Insurance / ULIP Cross-Sell | DSA / DMA | INSUFFICIENT_EVIDENCE | 30 | Distributor_Identity_Disclosure |
| CALL_00101 | Hinglish | Recovery / Collections | Recovery Agency | NON_COMPLIANT | 90 | Non_Guarantor_Relative_Coercion, Repeated_Harassment_Calls |
