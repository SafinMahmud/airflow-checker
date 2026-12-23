"""Everything inside the engine is cfm and ft2. Convert once, at the edge."""
FT2_PER_M2 = 10.763910
CFM_PER_LS = 2.118880

TO_FT2 = {"ft2": 1.0, "m2": FT2_PER_M2}
TO_CFM = {"cfm": 1.0, "L/s": CFM_PER_LS}


def area_to_ft2(value: float, unit: str) -> float:
    return value * TO_FT2[unit]


def airflow_to_cfm(value: float, unit: str) -> float:
    return value * TO_CFM[unit]
