from functools import reduce
from math import gcd


def gcd_many(values: list[int]) -> int:
    if not values:
        raise ValueError("values must not be empty")
    return reduce(gcd, values)
