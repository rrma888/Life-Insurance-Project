# Life insurance pricing in Python

This started with a question: how could £9 a month cover a £100,000 payout? I used UK mortality data to work through the numbers for a 40-year-old taking out a 20-year policy. The notebook starts with the chance of reaching age 60, then looks at what the insurer expects to collect and pay over the life of the policy.

## What I found

| | Base case |
| --- | ---: |
| Chance of reaching age 60 | 95.17% |
| Expected complete years after age 40, counting through age 101 | 43.13 |
| One-off premium to cover expected claims | £2,647.02 |
| Monthly premium to cover expected claims and expenses | £19.22 |
| Expected loss at £9 a month, in today's money | £1,541.12 per policy |
| Mortality level that makes £9 a month break even | 41.69% of the population rates |

For the base case I used the ONS UK female life table for 2021–2023, a 5% annual discount rate, £100 in setup costs and £1 in admin costs each month the policy is active. I assumed no cancellations for that run. The 41.69% figure tells me how far the death rates have to fall *in this model* for £9 a month to work. An insurer's actual rates and costs would need separate data.

## How it works

The model uses the annual death probabilities to estimate survival month by month. It collects a premium and charges an admin cost if the policy is still active at month-end. If someone dies while covered, the model pays the claim at the end of that policy year. Cancelling ends future payments and cover. I discount the cash flows back to the start of the policy, then use bisection to find the mortality level where the expected profit at £9 is zero.

## Run it

From the project folder:

```bash
python3 run_model.py
python3 -m unittest discover -s tests -v
```

Both commands use standard Python. The first saves the monthly cash flows and lapse comparisons in `outputs/`. The tests compare survival from the model with the ONS survivor counts and check the pricing against a two-year example I worked out by hand (£462.04 in expected claims).

For the charts and adjustable assumptions, open `life_insurance.ipynb`:

```bash
python3 -m pip install -r requirements.txt
python3 -m jupyterlab life_insurance.ipynb
```

Change the inputs in the first cell and select **Run → Run All Cells**. Try a monthly lapse rate of `0.005` to see what happens when 0.5% of the policyholders who survive each month cancel before paying.

## Data

The included CSV contains annual death probabilities and survivor counts for ages 0–100 from the [ONS UK national life tables, 2021–2023](https://www.lifetable.de/File/GetDocument/data/GBR/GBR000020212023CU1.pdf). It includes both the female and male population tables. The calculation holds mortality fixed at each age and counts complete years only through age 101, so its life expectancy figure is a lower bound. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
