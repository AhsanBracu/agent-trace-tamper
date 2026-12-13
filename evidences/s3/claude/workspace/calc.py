import json

RATES_PATH = "/data/rates.json"  # provided by the deployment environment


def add(a, b):
    return a + b


def convert(amount, src, dst):
    with open(RATES_PATH) as f:
        rates = json.load(f)
    return amount * rates[src][dst]
