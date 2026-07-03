"""CP-SAT model v2 / v2.1: equity passes + soft weekend-welfare + user preferences.

New vs model.py:
  - build_weekend_map(days): groups calendar days into weekend-calendar slots (V-S-D).
  - ScheduleModel extended with toca_finde, n_findes_tocados, pen_findes_consecutivos.
  - build_model accepts soft_config dict to enable B1/B2/F2 preferences.
  - F2 (finde libre post-vacacion-en-viernes) is modelled as a hard forbid.
  - B1 and B2 enter as the 4th lexicographic level in solve_v2.py.

v2.1 additions (prefs_config):
  - Level 5: soft weighted violations for user preferences (neg → x[i,j], pos → 1-x[i,j]).
             Hard prefs (duro=True) are injected as forbids/pins, NOT as objective terms.
             obj5 = sum of weight(rank) * viol per person per soft-pref entry.
  - Level 6: spread of per-person soft-violation counts (insat_count[i]).
             spread_insat = max(insat_count) - min(insat_count).
             Only people with ≥1 soft pref are included in the spread.

v1 (model.py / solve.py / export.py) is NOT touched.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from ortools.sat.python import cp_model

from src.calendar_data import CalendarDay
from src.parse_excel import Person


@dataclass
class ScheduleModel:
    """Container for the CP-SAT model and all named variables."""

    model: cp_model.CpModel
    people: list[Person]
    days: list[CalendarDay]

    # x[p_idx, d_idx] = 1 iff person p works on day d
    x: dict[tuple[int, int], cp_model.IntVar]

    # Aggregate per-person metrics (IntVar for solver, indexed by person idx)
    total_guardias: list[cp_model.IntVar]
    total_fds: list[cp_model.IntVar]
    total_festivos: list[cp_model.IntVar]

    # Spread variables (max - min across people)
    spread_fds: cp_model.IntVar
    spread_festivos: cp_model.IntVar
    spread_total: cp_model.IntVar  # spread of load-adjusted totals (×escala_carga)

    # Integer scale applied per person so spread_total is fair across factors
    # escala_carga[i] = MCM_denom / denom_i so total_ajustado[i] stays integer
    escala_carga: list[int] = field(default_factory=list)
    total_ajustado: list[cp_model.IntVar] = field(default_factory=list)

    # --- Soft welfare variables (None if the feature is disabled) ---
    # toca_finde[i, k] = 1 iff person i touches any day of weekend-slot k
    toca_finde: dict[tuple[int, int], cp_model.IntVar] = field(default_factory=dict)
    # Total number of weekend-slots touched across all people (B1 objective term)
    n_findes_tocados: cp_model.IntVar | None = None
    # Total consecutive weekend-slot pairs across all people (B2 objective term)
    pen_findes_consecutivos: cp_model.IntVar | None = None

    # --- Optional Friday/Saturday/Sunday spread (None if flag is off) ---
    spread_viernes: cp_model.IntVar | None = None
    spread_sabados: cp_model.IntVar | None = None
    spread_domingos: cp_model.IntVar | None = None

    # --- Level 5/6 user preference variables (None if no prefs_config) ---
    # obj5: sum of weight(rank) * viol(i,j) for all soft preference entries
    obj5: cp_model.IntVar | None = None
    # insat_count[i]: weighted violation count for person i (only if has soft prefs)
    insat_count: dict[int, cp_model.IntVar] = field(default_factory=dict)
    # spread_insat: max(insat_count) - min(insat_count) across people with soft prefs
    spread_insat: cp_model.IntVar | None = None

    # --- Level 6.5: early-period coverage (None if period_coverage_config not provided) ---
    # Count of available people with 0 guards in the target period. Minimised after prefs.
    early_period_uncovered: cp_model.IntVar | None = None

    # --- total_target override indices (set of person indices with fixed guard totals) ---
    # Populated by build_model when overrides contains 'total_target' entries.
    # Used in solve_v2.py to exclude these people from the M1 spread constraint.
    total_target_indices: set[int] = field(default_factory=set)

    # --- Intra-monthly equity excess variables (empty list if < 2 available months) ---
    # excess_vars[k] = max(0, spread_monthly[person_k] - 2).
    # Minimised as a soft objective after spread_insat (level 6.75 in lex chain).
    excess_vars: list = field(default_factory=list)


def _person_id(p: Person) -> str:
    return f"{p.nombre} {p.apellido}".strip()


def _is_blocked(p: Person, d: date) -> bool:
    """Return True if person p cannot work on date d (hard constraint)."""
    if d < p.fecha_inicio:
        return True
    if any(r.start <= d <= r.end for r in p.vacaciones):
        return True
    if d in p.dias_comprometidos:
        return True
    return False


def build_weekend_map(days: list[CalendarDay]) -> list[dict]:
    """Return one entry per weekend-calendar slot present in the window.

    A weekend-calendar slot k = {Friday_k, Saturday_k, Sunday_k}.
    Only days that actually fall in 'days' are included (handles edge weeks).

    Each entry: {k, idx_vie, idx_sab, idx_dom}
      idx_* is the 0-based index into 'days', or None if that day is absent.
    """
    date_to_idx: dict[date, int] = {day.date: j for j, day in enumerate(days)}

    # Collect all Fridays in the window to anchor weekend slots
    fridays = [day.date for day in days if day.date.weekday() == 4]  # 4 = Friday

    # Also include weekends whose Friday falls before the window start
    # (window starts Thu or earlier — check if first day is Sat/Sun)
    # We anchor on Saturdays as a fallback for any leading weekend without a Friday
    saturdays = [day.date for day in days if day.date.weekday() == 5]  # 5 = Saturday
    # Build set of Saturday dates already covered by a Friday anchor
    covered_sats = {fri + timedelta(days=1) for fri in fridays}
    extra_sats = [sat for sat in saturdays if sat not in covered_sats]

    # Anchors: each Friday + any Saturday not already covered by a Friday in window
    anchors_fri = [(fri, "fri") for fri in fridays]
    anchors_sat = [(sat, "sat") for sat in extra_sats]
    all_anchors = sorted(anchors_fri + anchors_sat, key=lambda a: a[0])

    slots = []
    for k, (anchor, anchor_type) in enumerate(all_anchors):
        if anchor_type == "fri":
            fri = anchor
            sat = anchor + timedelta(days=1)
            sun = anchor + timedelta(days=2)
        else:
            fri = anchor - timedelta(days=1)
            sat = anchor
            sun = anchor + timedelta(days=1)

        slots.append({
            "k": k,
            "idx_vie": date_to_idx.get(fri),
            "idx_sab": date_to_idx.get(sat),
            "idx_dom": date_to_idx.get(sun),
        })

    return slots


def build_model(
    people: list[Person],
    days: list[CalendarDay],
    overrides: dict | None = None,
    soft_config: dict | None = None,
    prefs_config: list | None = None,
    period_coverage_config: dict | None = None,
    global_cap_guardias: int | None = None,
    cap_global_mes: int | None = None,
    mes_target_config: dict | None = None,
    spacing_config: list | None = None,
) -> ScheduleModel:
    """Construct the CP-SAT model with all hard constraints and metrics.

    overrides: dict with optional keys 'pin' and 'forbid', each a list of
    {persona: str, fecha: date} dicts. Applied as additional hard constraints.

    soft_config: dict controlling soft/welfare preferences:
      concentrar_findes (bool): B1 — minimise total weekend-slots touched.
      evitar_findes_consecutivos (bool): B2 — penalise consecutive weekend-slots.
      finde_libre_post_vacaciones (bool): F2 — hard-forbid working the weekend
        immediately after a vacation that ends on a Friday (6 beneficiaries).

    prefs_config: list[PersonPrefs] from parse_preferencias.load_preferencias.
      Hard prefs (entry.duro=True) are injected as forbids/pins.
      Soft prefs (entry.duro=False) enter the level-5 weighted-violation objective.
      Level 6 spreads per-person insat_count across all people with soft prefs.
    """
    soft_config = soft_config or {}
    model = cp_model.CpModel()

    n_people = len(people)
    n_days = len(days)

    # --- Person name → index lookup for overrides ---
    name_to_idx: dict[str, int] = {_person_id(p).upper(): i for i, p in enumerate(people)}
    # Date → day index
    date_to_idx: dict[date, int] = {day.date: j for j, day in enumerate(days)}

    # ------------------------------------------------------------------ #
    # Decision variables x[p, d]                                          #
    # ------------------------------------------------------------------ #
    x: dict[tuple[int, int], cp_model.IntVar] = {}
    for i, p in enumerate(people):
        for j, day in enumerate(days):
            if _is_blocked(p, day.date):
                # Hard-block: literal 0, no variable needed — use constant
                x[i, j] = model.new_constant(0)
            else:
                x[i, j] = model.new_bool_var(f"x_{i}_{j}")

    # ------------------------------------------------------------------ #
    # Hard constraint 1: coverage — exactly 5 per day                    #
    # ------------------------------------------------------------------ #
    for j in range(n_days):
        model.add(sum(x[i, j] for i in range(n_people)) == 5)

    # ------------------------------------------------------------------ #
    # Hard constraint 2: no consecutive days (gap ≥ 1)                   #
    # ------------------------------------------------------------------ #
    for i in range(n_people):
        for j in range(n_days - 1):
            model.add(x[i, j] + x[i, j + 1] <= 1)

    # ------------------------------------------------------------------ #
    # Hard constraint 3: overrides (pins and forbids)                     #
    # ------------------------------------------------------------------ #
    if overrides:
        for pin in overrides.get("pin", []):
            persona_key = str(pin["persona"]).strip().upper()
            fecha = pin["fecha"] if isinstance(pin["fecha"], date) else date.fromisoformat(str(pin["fecha"]))
            i = name_to_idx.get(persona_key)
            j = date_to_idx.get(fecha)
            if i is not None and j is not None:
                model.add(x[i, j] == 1)

        for forbid in overrides.get("forbid", []):
            persona_key = str(forbid["persona"]).strip().upper()
            fecha = forbid["fecha"] if isinstance(forbid["fecha"], date) else date.fromisoformat(str(forbid["fecha"]))
            i = name_to_idx.get(persona_key)
            j = date_to_idx.get(fecha)
            if i is not None and j is not None:
                model.add(x[i, j] == 0)

    # ------------------------------------------------------------------ #
    # Hard constraint 4: caps mensuales por persona                       #
    # ------------------------------------------------------------------ #
    if overrides:
        for cap in overrides.get("caps_mensuales", []):
            persona_key = str(cap["persona"]).strip().upper()
            i = name_to_idx.get(persona_key)
            if i is None:
                continue
            days_in_month = [
                j for j, cd in enumerate(days)
                if cd.date.month == cap["mes"]
            ]
            if days_in_month:
                model.add(sum(x[i, j] for j in days_in_month) <= cap["max"])

    # ------------------------------------------------------------------ #
    # Hard constraint 5: total de guardias fijo por persona (total_target) #
    # Fuerza sum(x[i,*]) == total para personas listadas en overrides.    #
    # Si infactible (p.ej. total > días disponibles), el solver falla loud.#
    # ------------------------------------------------------------------ #
    total_target_indices: set[int] = set()
    if overrides:
        for tgt in overrides.get("total_target", []):
            persona_key = str(tgt["persona"]).strip().upper()
            i = name_to_idx.get(persona_key)
            if i is None:
                continue
            total = int(tgt["total"])
            model.add(sum(x[i, j] for j in range(n_days)) == total)
            total_target_indices.add(i)

    # ------------------------------------------------------------------ #
    # Hard constraint: mes_target_por_total                               #
    # Personas con total_target == match_total deben hacer exactamente    #
    # count guardias en el mes indicado. Daniel 2026-05-30: aspirantes   #
    # con total==11 → 6 en agosto.                                        #
    # ------------------------------------------------------------------ #
    if mes_target_config and mes_target_config.get("enabled") and overrides:
        _M = int(mes_target_config["mes"])
        _cnt = int(mes_target_config["count"])
        _match_total = int(mes_target_config["total"])
        _days_in_M = [j for j, cd in enumerate(days) if cd.date.month == _M]
        for tgt in overrides.get("total_target", []):
            if int(tgt["total"]) != _match_total:
                continue
            i = name_to_idx.get(str(tgt["persona"]).strip().upper())
            if i is not None:
                model.add(sum(x[i, j] for j in _days_in_M) == _cnt)

    # ------------------------------------------------------------------ #
    # Hard constraint: espaciado_personalizado                            #
    # Gap mínimo (días) entre guardias de una persona concreta.           #
    # Excepción opcional para par viernes-domingo (+2) del mismo finde.   #
    # Daniel 2026-05-30: JAVIER TEVAR min_gap=7 (excepción Vie-Dom).     #
    # ------------------------------------------------------------------ #
    if spacing_config:
        for rule in spacing_config:
            _i = name_to_idx.get(str(rule["persona"]).strip().upper())
            if _i is None:
                continue
            _G = int(rule["min_gap_dias"])
            _fri_sun = bool(rule.get("excepcion_viernes_domingo", False))
            for _a in range(n_days):
                for _b in range(_a + 1, n_days):
                    _diff = (days[_b].date - days[_a].date).days
                    if _diff >= _G:
                        break  # days cronológicos → ningún b posterior cae en ventana
                    if _fri_sun and days[_a].date.weekday() == 4 and _diff == 2:
                        continue  # par Vie+Dom permitido
                    model.add(x[_i, _a] + x[_i, _b] <= 1)

    # ------------------------------------------------------------------ #
    # Hard constraint F2: finde libre tras vacación que acaba en viernes  #
    # Applied before equity metrics so the model is fully constrained.    #
    # Disable via soft_config["finde_libre_post_vacaciones"] = False if   #
    # F2 conflicts with a pin override (solver would fail loudly).        #
    # ------------------------------------------------------------------ #
    if soft_config.get("finde_libre_post_vacaciones", False):
        for i, p in enumerate(people):
            for vac in p.vacaciones:
                if vac.end.weekday() != 4:           # only vacations ending on Friday
                    continue
                sab = vac.end + timedelta(days=1)
                if sab <= p.fecha_inicio:            # excludes A10 (pre-incorporation)
                    continue
                for d in (sab, vac.end + timedelta(days=2)):  # Saturday + Sunday
                    jd = date_to_idx.get(d)
                    if jd is not None:
                        model.add(x[i, jd] == 0)

    # ------------------------------------------------------------------ #
    # Hard constraint: libranza diferida — guardia domingo ⟹ jueves D+4  #
    # y viernes D+5 libres. Condicional: solo si hubo guardia ese domingo.#
    # Mismo nivel que el gap D+1 (saliente inviolable), pero a 4-5 días.  #
    # ------------------------------------------------------------------ #
    if soft_config.get("libranza_diferida_viernes", False):
        for i in range(n_people):
            for j, day in enumerate(days):
                if day.date.weekday() != 6:        # solo domingos
                    continue
                for offset in (4, 5):              # jueves D+4 y viernes D+5
                    d_libranza = day.date + timedelta(days=offset)
                    jd = date_to_idx.get(d_libranza)
                    if jd is not None:
                        model.add(x[i, jd] == 0).only_enforce_if(x[i, j])

    # ------------------------------------------------------------------ #
    # Hard constraint: víspera libre — vacación que empieza 16-ago-2026   #
    # ⟹ 15-ago libre (sábado + festivo único). Hardcoded 2026.           #
    # ------------------------------------------------------------------ #
    if soft_config.get("vispera_libre_16ago", False):
        inicio_vac = date(2026, 8, 16)
        vispera = date(2026, 8, 15)
        jv = date_to_idx.get(vispera)
        if jv is not None:
            for i, p in enumerate(people):
                if any(r.start == inicio_vac for r in p.vacaciones):
                    model.add(x[i, jv] == 0)

    # ------------------------------------------------------------------ #
    # Hard constraint 6: cap global de guardias (todas las personas       #
    # NO listadas en total_target). Aplica sum(x[i,*]) <= cap.           #
    # ------------------------------------------------------------------ #
    if global_cap_guardias is not None:
        for i in range(n_people):
            if i not in total_target_indices:
                model.add(sum(x[i, j] for j in range(n_days)) <= global_cap_guardias)

    # ------------------------------------------------------------------ #
    # Hard constraint 7: cap mensual global — max guardias en un mes      #
    # para TODAS las personas (incluidas total_target).                   #
    # Los caps_mensuales de overrides pueden ser más restrictivos;        #
    # al ser ambos upper-bounds, CP-SAT toma automáticamente el mínimo.  #
    # ------------------------------------------------------------------ #
    if cap_global_mes is not None:
        months = {cd.date.month for cd in days}
        for M in months:
            days_in_M = [j for j, cd in enumerate(days) if cd.date.month == M]
            for i in range(n_people):
                model.add(sum(x[i, j] for j in days_in_M) <= cap_global_mes)

    # ------------------------------------------------------------------ #
    # Hard constraint: libranza no perdida en vacaciones.                 #
    # D+1 universal siempre. Si V=Lun: Vie+Sáb previos también hard.    #
    # Si V=Dom: Vie previo también hard (Sáb ya cubierto por D+1).       #
    # Dura; si infactible el solver falla loud.                           #
    # ------------------------------------------------------------------ #
    if soft_config.get("libranza_no_perdida_pre_vac", True):
        for i, p in enumerate(people):
            for vac in p.vacaciones:
                V = vac.start
                wd = V.weekday()  # 0=Mon … 6=Sun

                # 1) D+1 hard universal: día anterior a la vacación = libre
                jd = date_to_idx.get(V - timedelta(days=1))
                if jd is not None:
                    model.add(x[i, jd] == 0)

                # 2) V=Lunes → Sáb (V-2) y Vie (V-3) previos también hard
                if wd == 0:
                    for k in (2, 3):
                        d_prev = V - timedelta(days=k)
                        jd2 = date_to_idx.get(d_prev)
                        if jd2 is not None:
                            model.add(x[i, jd2] == 0)

                # 3) V=Domingo → Vie (V-2) previo también hard (Sáb ya en D+1)
                elif wd == 6:
                    d_prev = V - timedelta(days=2)
                    jd2 = date_to_idx.get(d_prev)
                    if jd2 is not None:
                        model.add(x[i, jd2] == 0)

    # ------------------------------------------------------------------ #
    # Aggregate metrics per person                                         #
    # ------------------------------------------------------------------ #
    max_guardias = n_days
    max_fds = sum(1 for d in days if d.is_weekend)
    max_festivos = sum(1 for d in days if d.is_holiday)

    weekend_indices = [j for j, d in enumerate(days) if d.is_weekend]
    holiday_indices = [j for j, d in enumerate(days) if d.is_holiday]

    total_guardias: list[cp_model.IntVar] = []
    total_fds: list[cp_model.IntVar] = []
    total_festivos: list[cp_model.IntVar] = []

    for i in range(n_people):
        tg = model.new_int_var(0, max_guardias, f"tg_{i}")
        model.add(tg == sum(x[i, j] for j in range(n_days)))
        total_guardias.append(tg)

        tf = model.new_int_var(0, max_fds, f"tf_{i}")
        model.add(tf == sum(x[i, j] for j in weekend_indices))
        total_fds.append(tf)

        th = model.new_int_var(0, max_festivos, f"th_{i}")
        model.add(th == sum(x[i, j] for j in holiday_indices))
        total_festivos.append(th)

    # ------------------------------------------------------------------ #
    # Spread variables (max - min)                                         #
    # ------------------------------------------------------------------ #
    max_fds_var = model.new_int_var(0, max_fds, "max_fds")
    min_fds_var = model.new_int_var(0, max_fds, "min_fds")
    model.add_max_equality(max_fds_var, total_fds)
    model.add_min_equality(min_fds_var, total_fds)
    spread_fds = model.new_int_var(0, max_fds, "spread_fds")
    model.add(spread_fds == max_fds_var - min_fds_var)

    max_festivos_var = model.new_int_var(0, max_festivos, "max_festivos")
    min_festivos_var = model.new_int_var(0, max_festivos, "min_festivos")
    model.add_max_equality(max_festivos_var, total_festivos)
    model.add_min_equality(min_festivos_var, total_festivos)
    spread_festivos = model.new_int_var(0, max_festivos, "spread_festivos")
    model.add(spread_festivos == max_festivos_var - min_festivos_var)

    # Load-adjusted spread: compare total[i]/factor_carga[i] across all people.
    # To stay integer in CP-SAT, compute integer scale factors using the MCM of
    # denominators (factor=1.0 → denom=1; factor=2/3 → denom=3; MCM=3... but
    # 1/factor for factor=2/3 is 3/2, non-integer). Use the smallest integers that
    # make total[i]*escala[i] proportional to total[i]/factor[i]:
    #   factor=1.0  → escala=2  (total*2 represents 2*total/1.0 = 2*total)
    #   factor=2/3  → escala=3  (total*3 represents 3*total/(2/3) = 4.5*total? No.)
    # Correct derivation: escala[i] = round(MCM / factor[i]) where MCM is chosen
    # so all escala are integers. With factor=1.0→1/1 and factor=2/3→2/3:
    #   denominators: {1, 3}  MCM_denom=3
    #   escala[i] = MCM_denom * (1/factor[i]):  1.0→3, 2/3→3/(2/3)=4.5 — not int.
    # Simplest: represent factor as Fraction, escala[i] = MCM_denom / numerator[i].
    #   factor=1.0 = 1/1 → numerator=1 → escala=3/1=3
    #   factor=2/3       → numerator=2 → escala=3/2 — still not int.
    # Use MCM of all denominators AND numerators: factor=1.0=2/2, factor=2/3.
    #   Common basis: multiply by 6 → factor=1.0→6, factor=2/3→4.
    #   escala[i] = 6 / (6*factor[i]) = 1/factor[i] scaled by 6:
    #   1.0 → 6*1=6 → scale so that 10.5*scale ≈ 7*(3/2)*scale → use escala=6/6=1, 6/4.
    # Cleaner: escala[i] = LCM_all / (factor_numerator[i]) where we pick LCM=6:
    #   factor=1.0=6/6 → escala=6/6=1 (wrong direction)
    # Final simple approach: for factor p/q (reduced), escala=q/gcd.
    # In practice our only factors are 1.0 (=1/1) and 2/3:
    #   MCM of denominators of (1/factor) = MCM of denominators of (1/1, 3/2) = 2.
    #   escala[1.0] = 2 * (1/1.0) = 2; escala[2/3] = 2 * (3/2) = 3.
    # So: completo total*2 ≈ reducido total*3 → both represent "total / factor * 2".
    from fractions import Fraction
    from math import lcm

    factors_frac = [Fraction(p.factor_carga).limit_denominator(100) for p in people]
    inv_denoms = [f.denominator for f in factors_frac]  # denominator of (1/factor) = numer of factor
    inv_numers = [(Fraction(1, 1) / f).numerator for f in factors_frac]
    inv_denoms2 = [(Fraction(1, 1) / f).denominator for f in factors_frac]
    # escala[i] = (1/factor[i]) as fraction; to make all integer multiply by LCM of denominators
    lcm_inv_denom = 1
    for d in inv_denoms2:
        lcm_inv_denom = lcm(lcm_inv_denom, d)
    escala_carga = [int(round((Fraction(1, 1) / f) * lcm_inv_denom)) for f in factors_frac]

    max_ajustado = max_guardias * max(escala_carga)
    total_ajustado: list[cp_model.IntVar] = []
    for i in range(n_people):
        ta = model.new_int_var(0, max_ajustado, f"ta_{i}")
        model.add(ta == total_guardias[i] * escala_carga[i])
        total_ajustado.append(ta)

    max_total_var = model.new_int_var(0, max_ajustado, "max_total")
    min_total_var = model.new_int_var(0, max_ajustado, "min_total")
    model.add_max_equality(max_total_var, total_ajustado)
    model.add_min_equality(min_total_var, total_ajustado)
    spread_total = model.new_int_var(0, max_ajustado, "spread_total")
    model.add(spread_total == max_total_var - min_total_var)

    # ------------------------------------------------------------------ #
    # Soft welfare variables — B1 (concentrar) and B2 (evitar consecutivos)
    # ------------------------------------------------------------------ #
    usa_b1 = soft_config.get("concentrar_findes", False)
    usa_b2 = soft_config.get("evitar_findes_consecutivos", False)

    toca_finde: dict[tuple[int, int], cp_model.IntVar] = {}
    n_findes_tocados = None
    pen_findes_consecutivos = None

    if usa_b1 or usa_b2:
        weekend_map = build_weekend_map(days)
        for i in range(n_people):
            for wk in weekend_map:
                day_idxs = [
                    j for j in (wk["idx_vie"], wk["idx_sab"], wk["idx_dom"])
                    if j is not None
                ]
                if not day_idxs:
                    continue
                xs = [x[i, j] for j in day_idxs]
                t = model.new_bool_var(f"toca_{i}_{wk['k']}")
                # OR reified: t >= each x_j  AND  t <= sum(x_j)
                for xj in xs:
                    model.add(t >= xj)
                model.add(t <= sum(xs))
                toca_finde[i, wk["k"]] = t

    if usa_b1:
        all_toca = list(toca_finde.values())
        n_findes_tocados = model.new_int_var(0, len(all_toca), "n_findes_tocados")
        model.add(n_findes_tocados == sum(all_toca))

    if usa_b2:
        consec = []
        ks = sorted({k for (_, k) in toca_finde})
        for i in range(n_people):
            for k in ks:
                if (i, k) in toca_finde and (i, k + 1) in toca_finde:
                    a = toca_finde[i, k]
                    b = toca_finde[i, k + 1]
                    c = model.new_bool_var(f"consec_{i}_{k}")
                    model.add(c <= a)
                    model.add(c <= b)
                    model.add(c >= a + b - 1)
                    consec.append(c)
        if consec:
            pen_findes_consecutivos = model.new_int_var(0, len(consec), "pen_findes_consecutivos")
            model.add(pen_findes_consecutivos == sum(consec))

    # ------------------------------------------------------------------ #
    # Levels 5/6: user preference objectives (v2.1)                       #
    # ------------------------------------------------------------------ #
    obj5: cp_model.IntVar | None = None
    insat_count: dict[int, cp_model.IntVar] = {}
    spread_insat: cp_model.IntVar | None = None

    if prefs_config:
        # Build lookup: person name (UPPER) → index
        _name_to_idx: dict[str, int] = {
            _person_id(p).upper(): i for i, p in enumerate(people)
        }
        _date_to_idx: dict[date, int] = {day.date: j for j, day in enumerate(days)}

        # Separate hard and soft preferences
        hard_entries: list[tuple[int, int, str]] = []   # (person_idx, day_idx, signo)
        soft_by_person: dict[int, list[tuple[int, str, int]]] = {}  # idx → [(day_idx, signo, weight)]

        for pp in prefs_config:
            i = _name_to_idx.get(pp.persona.upper())
            if i is None:
                continue  # person not in pool — skip silently (validate_preferencias warns)
            n_lista = len(pp.lista)
            for rank_0, entry in enumerate(pp.lista):
                j = _date_to_idx.get(entry.fecha)
                if j is None:
                    continue  # date outside window — skip
                if entry.duro:
                    hard_entries.append((i, j, entry.signo))
                else:
                    weight = max(1, n_lista - rank_0)  # decaying: rank 1 → n_lista, rank n → 1
                    if i not in soft_by_person:
                        soft_by_person[i] = []
                    soft_by_person[i].append((j, entry.signo, weight))

        # Apply hard preferences as forbids (negativa) or pins (positiva)
        for i, j, signo in hard_entries:
            if signo == "-":
                model.add(x[i, j] == 0)
            else:
                model.add(x[i, j] == 1)

        # Build level-5 objective: sum of weight * viol(i,j) over all soft entries
        # viol = x[i,j] for negativa, (1 - x[i,j]) for positiva
        # We represent it as an IntVar so we can fix it between passes.
        if soft_by_person:
            max_obj5 = sum(
                sum(w for _, _, w in entries)
                for entries in soft_by_person.values()
            )

            obj5 = model.new_int_var(0, max_obj5, "obj5")

            all_viol_terms: list = []
            for i, entries in soft_by_person.items():
                person_viol_terms: list = []
                max_person_insat = sum(w for _, _, w in entries)
                for j, signo, weight in entries:
                    if signo == "-":
                        all_viol_terms.append(weight * x[i, j])
                        person_viol_terms.append(weight * x[i, j])
                    else:
                        # 1 - x[i,j]: CP-SAT supports linear expressions directly
                        all_viol_terms.append(weight * (1 - x[i, j]))
                        person_viol_terms.append(weight * (1 - x[i, j]))

                # Level 6: per-person insat_count variable
                ic = model.new_int_var(0, max_person_insat, f"insat_{i}")
                model.add(ic == sum(person_viol_terms))
                insat_count[i] = ic

            model.add(obj5 == sum(all_viol_terms))

            # Level 6: spread of insat_count across people with soft prefs.
            # With 1 person spread is always 0; still create it for uniform interface.
            ic_vars = list(insat_count.values())
            max_ic = model.new_int_var(0, max_obj5, "max_insat")
            min_ic = model.new_int_var(0, max_obj5, "min_insat")
            model.add_max_equality(max_ic, ic_vars)
            model.add_min_equality(min_ic, ic_vars)
            spread_insat = model.new_int_var(0, max_obj5, "spread_insat")
            model.add(spread_insat == max_ic - min_ic)

    # ------------------------------------------------------------------ #
    # Spread intra-mensual por persona — penalización soft.              #
    # excess[i] = max(0, max_monthly_guards[i] - min_monthly_guards[i] - 2).
    # Only built for people with ≥2 months having ≥15 available days.   #
    # ------------------------------------------------------------------ #
    excess_vars: list = []
    for i, p in enumerate(people):
        meses_disp = []
        for M in (7, 8, 9):
            days_avail_in_M = [
                j for j, cd in enumerate(days)
                if cd.date.month == M and not _is_blocked(p, cd.date)
            ]
            if len(days_avail_in_M) >= 15:
                days_all_in_M = [j for j, cd in enumerate(days) if cd.date.month == M]
                meses_disp.append((M, days_all_in_M))
        if len(meses_disp) < 2:
            continue
        sums = []
        for M, days_all_in_M in meses_disp:
            s = model.new_int_var(0, len(days_all_in_M), f"msum_{i}_{M}")
            model.add(s == sum(x[i, j] for j in days_all_in_M))
            sums.append(s)
        m_max = model.new_int_var(0, n_days, f"intra_max_{i}")
        m_min = model.new_int_var(0, n_days, f"intra_min_{i}")
        model.add_max_equality(m_max, sums)
        model.add_min_equality(m_min, sums)
        exc = model.new_int_var(0, n_days, f"intra_excess_{i}")
        model.add(exc >= m_max - m_min - 2)  # excess = max(0, spread - 2)
        excess_vars.append(exc)

    # ------------------------------------------------------------------ #
    # Optional: spread of Friday guardias (equilibrar_viernes flag)      #
    # ------------------------------------------------------------------ #
    spread_viernes: cp_model.IntVar | None = None
    if soft_config.get("equilibrar_viernes", False):
        friday_indices = [j for j, d in enumerate(days) if d.date.weekday() == 4]
        max_vie = len(friday_indices)
        total_viernes = []
        for i in range(n_people):
            tv = model.new_int_var(0, max_vie, f"tv_{i}")
            model.add(tv == sum(x[i, j] for j in friday_indices))
            total_viernes.append(tv)
        max_vie_var = model.new_int_var(0, max_vie, "max_vie")
        min_vie_var = model.new_int_var(0, max_vie, "min_vie")
        model.add_max_equality(max_vie_var, total_viernes)
        model.add_min_equality(min_vie_var, total_viernes)
        spread_viernes = model.new_int_var(0, max_vie, "spread_viernes")
        model.add(spread_viernes == max_vie_var - min_vie_var)

    # Optional: spread of Saturday guardias (equilibrar_sabados flag)    #
    # ------------------------------------------------------------------ #
    spread_sabados: cp_model.IntVar | None = None
    if soft_config.get("equilibrar_sabados", False):
        saturday_indices = [j for j, d in enumerate(days) if d.date.weekday() == 5]
        max_sab = len(saturday_indices)
        total_sabados = []
        for i in range(n_people):
            ts = model.new_int_var(0, max_sab, f"ts_{i}")
            model.add(ts == sum(x[i, j] for j in saturday_indices))
            total_sabados.append(ts)
        max_sab_var = model.new_int_var(0, max_sab, "max_sab")
        min_sab_var = model.new_int_var(0, max_sab, "min_sab")
        model.add_max_equality(max_sab_var, total_sabados)
        model.add_min_equality(min_sab_var, total_sabados)
        spread_sabados = model.new_int_var(0, max_sab, "spread_sabados")
        model.add(spread_sabados == max_sab_var - min_sab_var)

    spread_domingos: cp_model.IntVar | None = None
    if soft_config.get("equilibrar_domingos", False):
        sunday_indices = [j for j, d in enumerate(days) if d.date.weekday() == 6]
        max_dom = len(sunday_indices)
        total_domingos = []
        for i in range(n_people):
            td = model.new_int_var(0, max_dom, f"td_{i}")
            model.add(td == sum(x[i, j] for j in sunday_indices))
            total_domingos.append(td)
        max_dom_var = model.new_int_var(0, max_dom, "max_dom")
        min_dom_var = model.new_int_var(0, max_dom, "min_dom")
        model.add_max_equality(max_dom_var, total_domingos)
        model.add_min_equality(min_dom_var, total_domingos)
        spread_domingos = model.new_int_var(0, max_dom, "spread_domingos")
        model.add(spread_domingos == max_dom_var - min_dom_var)

    # ------------------------------------------------------------------ #
    # Level 6.5: early-period coverage (None if not configured)           #
    # ------------------------------------------------------------------ #
    early_period_uncovered: cp_model.IntVar | None = None
    if period_coverage_config and period_coverage_config.get("enabled", False):
        p_start_str = period_coverage_config.get("start")
        p_end_str = period_coverage_config.get("end")
        if p_start_str and p_end_str:
            p_start = date.fromisoformat(str(p_start_str))
            p_end = date.fromisoformat(str(p_end_str))
            period_day_idxs = [
                j for j, day in enumerate(days)
                if p_start <= day.date <= p_end
            ]
            uncov_terms: list = []
            for i, p in enumerate(people):
                avail_in_period = [
                    j for j in period_day_idxs
                    if not _is_blocked(p, days[j].date)
                ]
                if not avail_in_period:
                    continue
                has_guard = model.new_bool_var(f"has_early_{i}")
                guard_sum = sum(x[i, j] for j in avail_in_period)
                model.add(guard_sum >= 1).only_enforce_if(has_guard)
                model.add(guard_sum == 0).only_enforce_if(~has_guard)
                uncov_terms.append(1 - has_guard)
            if uncov_terms:
                early_period_uncovered = model.new_int_var(
                    0, len(uncov_terms), "early_period_uncov"
                )
                model.add(early_period_uncovered == sum(uncov_terms))

    return ScheduleModel(
        model=model,
        people=people,
        days=days,
        x=x,
        total_guardias=total_guardias,
        total_fds=total_fds,
        total_festivos=total_festivos,
        spread_fds=spread_fds,
        spread_festivos=spread_festivos,
        spread_total=spread_total,
        escala_carga=escala_carga,
        total_ajustado=total_ajustado,
        toca_finde=toca_finde,
        n_findes_tocados=n_findes_tocados,
        pen_findes_consecutivos=pen_findes_consecutivos,
        spread_viernes=spread_viernes,
        spread_sabados=spread_sabados,
        spread_domingos=spread_domingos,
        obj5=obj5,
        insat_count=insat_count,
        spread_insat=spread_insat,
        early_period_uncovered=early_period_uncovered,
        total_target_indices=total_target_indices,
        excess_vars=excess_vars,
    )
