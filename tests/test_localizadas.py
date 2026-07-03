"""Tests para el feature de guardias localizadas (HSA / DIVAS) de fin de semana.

Feature paralelo y aislado: post-procesa el cuadrante presencial ya fijado.
Plan: ~/.claude/plans/tenemos-que-a-adir-un-refactored-rain.md
"""

from __future__ import annotations

from datetime import date

from src.calendar_data import build_calendar
from src.localizadas_data import (
    DIVAS,
    HSA,
    LISTED_HSA_DAYS,
    Slot,
    Weekend,
    build_slots,
    build_weekends,
    is_localizada_weekend_day,
)
from src.model_localizada import (
    MODO_INTERNO,
    MODO_OFICIAL,
    compute_eligibility,
    solve_localizada,
)
from src.model_v2 import _person_id
from src.parse_excel import DateRange, Person
from src.presencial_input import (
    PresencialSchedule,
    cohorts_for_weekend,
    fds_presencial_counts,
    load_presencial,
)

JUL3, JUL4, JUL5 = date(2026, 7, 3), date(2026, 7, 4), date(2026, 7, 5)
WEEKEND_JUL3 = Weekend(JUL3, JUL4, JUL5)
JUL17, JUL18, JUL19 = date(2026, 7, 17), date(2026, 7, 18), date(2026, 7, 19)
WEEKEND_JUL17 = Weekend(JUL17, JUL18, JUL19)


def _make_sched(assign: dict[str, set]) -> PresencialSchedule:
    """Construye un PresencialSchedule directo (sin CSV) desde {pid: {fechas}}."""
    from collections import defaultdict

    by_person = {pid: set(ds) for pid, ds in assign.items()}
    by_day: dict = defaultdict(set)
    for pid, ds in assign.items():
        for d in ds:
            by_day[d].add(pid)
    dates = sorted({d for ds in assign.values() for d in ds})
    return PresencialSchedule(dates=dates, by_person=by_person, by_day=dict(by_day))


def _slots_for(dates: set) -> list:
    return [s for s in build_slots(build_calendar()) if s.fecha in dates]


def _people(ids: list[str]) -> list:
    """Crea Person para cada id 'NOMBRE APELLIDO' (apellido = resto)."""
    out = []
    for pid in ids:
        parts = pid.split(" ", 1)
        nombre = parts[0]
        apellido = parts[1] if len(parts) > 1 else ""
        out.append(Person(nombre, apellido, "adjunto"))
    return out


# --------------------------------------------------------------------------- #
# Helpers de test                                                             #
# --------------------------------------------------------------------------- #
def _write_csv(path, pool, assignments, dates):
    """Escribe un CSV presencial sintético (display names + columnas ISO 0/1).

    assignments: dict[person_id, set[date]].  dates: lista de columnas a emitir.
    """
    from src.display import display_name

    header = ["Persona"] + [d.isoformat() for d in dates]
    lines = [",".join(header)]
    for p in pool:
        pid = _person_id(p)
        label = display_name(pid)
        cells = ["1" if d in assignments.get(pid, set()) else "0" for d in dates]
        lines.append(",".join([label] + cells))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Paso 1: build_slots — generación de slots de fin de semana                  #
# --------------------------------------------------------------------------- #
class TestBuildSlots:
    def setup_method(self):
        self.days = build_calendar()
        self.slots = build_slots(self.days)

    def test_total_slot_count(self):
        # 39 días de finde (cada V/S/D) con DIVAS + 20 días listados con HSA = 59.
        assert len(self.slots) == 59

    def test_divas_count(self):
        divas = [s for s in self.slots if s.servicio == DIVAS]
        assert len(divas) == 39

    def test_hsa_count(self):
        hsa = [s for s in self.slots if s.servicio == HSA]
        assert len(hsa) == 20

    def test_listed_day_has_both_services(self):
        # 2026-07-03 (viernes listado) lleva DIVAS y HSA.
        servicios = {s.servicio for s in self.slots if s.fecha == date(2026, 7, 3)}
        assert servicios == {DIVAS, HSA}

    def test_unlisted_weekend_day_is_divas_only(self):
        # 2026-07-17 (viernes NO listado) lleva solo DIVAS.
        servicios = {s.servicio for s in self.slots if s.fecha == date(2026, 7, 17)}
        assert servicios == {DIVAS}

    def test_16_ago_is_divas_only(self):
        # El domingo del finde del festivo (16-ago) lleva DIVAS pero NO HSA.
        servicios = {s.servicio for s in self.slots if s.fecha == date(2026, 8, 16)}
        assert servicios == {DIVAS}

    def test_no_weekday_slots(self):
        # 2026-07-06 es lunes: ninguna localizada de finde (las DIVAS L-J son fuera de alcance).
        servicios = {s.servicio for s in self.slots if s.fecha == date(2026, 7, 6)}
        assert servicios == set()

    def test_every_slot_is_a_weekend_day(self):
        assert all(is_localizada_weekend_day(s.fecha) for s in self.slots)

    def test_slots_within_window(self):
        assert all(date(2026, 7, 1) <= s.fecha <= date(2026, 9, 30) for s in self.slots)


class TestListedHsaDays:
    def test_has_20_days(self):
        assert len(LISTED_HSA_DAYS) == 20

    def test_all_are_weekend_days(self):
        # Los 14 paréntesis del fichero alinean V/S/D; aquí cubrimos los 20 días-servicio.
        assert all(is_localizada_weekend_day(d) for d in LISTED_HSA_DAYS)

    def test_excludes_16_ago(self):
        assert date(2026, 8, 16) not in LISTED_HSA_DAYS

    def test_includes_15_ago(self):
        # El sábado festivo sí lleva HSA.
        assert date(2026, 8, 15) in LISTED_HSA_DAYS


class TestIsLocalizadaWeekendDay:
    def test_friday(self):
        assert is_localizada_weekend_day(date(2026, 7, 3))  # viernes

    def test_saturday(self):
        assert is_localizada_weekend_day(date(2026, 7, 4))  # sábado

    def test_sunday(self):
        assert is_localizada_weekend_day(date(2026, 7, 5))  # domingo

    def test_monday_is_not(self):
        assert not is_localizada_weekend_day(date(2026, 7, 6))  # lunes

    def test_thursday_is_not(self):
        assert not is_localizada_weekend_day(date(2026, 7, 2))  # jueves


class TestSlotDataclass:
    def test_slot_is_hashable_and_has_fields(self):
        s = Slot(fecha=date(2026, 7, 3), servicio=DIVAS)
        assert s.fecha == date(2026, 7, 3)
        assert s.servicio == DIVAS
        # Frozen → usable en sets/dicts (índices del modelo).
        assert s in {s}


# --------------------------------------------------------------------------- #
# Paso 2a: build_weekends — agrupación V/S/D                                  #
# --------------------------------------------------------------------------- #
class TestBuildWeekends:
    def setup_method(self):
        self.weekends = build_weekends(build_calendar())

    def test_thirteen_complete_weekends(self):
        assert len(self.weekends) == 13

    def test_first_weekend(self):
        assert self.weekends[0].dias == [date(2026, 7, 3), date(2026, 7, 4), date(2026, 7, 5)]

    def test_last_weekend(self):
        assert self.weekends[-1].dias == [date(2026, 9, 25), date(2026, 9, 26), date(2026, 9, 27)]

    def test_all_days_are_weekend_days_in_order(self):
        for w in self.weekends:
            assert w.vie.weekday() == 4
            assert w.sab.weekday() == 5
            assert w.dom.weekday() == 6
            assert w.vie < w.sab < w.dom

    def test_festivo_weekend_present(self):
        # El finde del festivo (14-15-16 ago) existe completo como Weekend.
        match = [w for w in self.weekends if w.sab == date(2026, 8, 15)]
        assert len(match) == 1
        assert match[0].dias == [date(2026, 8, 14), date(2026, 8, 15), date(2026, 8, 16)]


# --------------------------------------------------------------------------- #
# Paso 2b: presencial_input — lectura CSV + inversión + cohortes              #
# --------------------------------------------------------------------------- #
def _toy_pool():
    return [
        Person("AAA", "UNO", "adjunto"),
        Person("BBB", "DOS", "adjunto"),
        Person("CCC", "TRES", "adjunto"),
        Person("DDD", "CUATRO", "adjunto"),
        Person("A1", "", "aspirante"),  # display → "A1 MIKI VARGAS"
    ]


class TestLoadPresencial:
    def setup_method(self, tmp_path=None):
        self.pool = _toy_pool()
        self.dates = [date(2026, 7, 3), date(2026, 7, 4), date(2026, 7, 5), date(2026, 7, 6)]
        self.assign = {
            "AAA UNO": {date(2026, 7, 3)},                       # vie
            "BBB DOS": {date(2026, 7, 3), date(2026, 7, 4)},     # vie + sab
            "CCC TRES": {date(2026, 7, 4), date(2026, 7, 5)},    # sab + dom
            "DDD CUATRO": {date(2026, 7, 5)},                    # dom
            "A1": {date(2026, 7, 6)},                            # lunes
        }

    def _load(self, tmp_path):
        csv = tmp_path / "presencial.csv"
        _write_csv(csv, self.pool, self.assign, self.dates)
        return load_presencial(csv, self.pool)

    def test_returns_schedule(self, tmp_path):
        sched = self._load(tmp_path)
        assert isinstance(sched, PresencialSchedule)

    def test_people_on_day(self, tmp_path):
        sched = self._load(tmp_path)
        assert sched.people_on(date(2026, 7, 3)) == {"AAA UNO", "BBB DOS"}
        assert sched.people_on(date(2026, 7, 5)) == {"CCC TRES", "DDD CUATRO"}

    def test_on_presencial(self, tmp_path):
        sched = self._load(tmp_path)
        assert sched.on_presencial("AAA UNO", date(2026, 7, 3))
        assert not sched.on_presencial("AAA UNO", date(2026, 7, 4))

    def test_inverts_a_code_display_name(self, tmp_path):
        # El CSV trae "A1 MIKI VARGAS"; debe mapear de vuelta al id interno "A1".
        sched = self._load(tmp_path)
        assert sched.on_presencial("A1", date(2026, 7, 6))

    def test_unknown_csv_label_raises(self, tmp_path):
        csv = tmp_path / "bad.csv"
        csv.write_text("Persona,2026-07-03\nFULANO DESCONOCIDO,1\n", encoding="utf-8")
        try:
            load_presencial(csv, self.pool)
            assert False, "esperado ValueError por etiqueta no reconocida"
        except ValueError:
            pass


class TestCohortsAndFds:
    def setup_method(self):
        self.pool = _toy_pool()
        self.dates = [date(2026, 7, 3), date(2026, 7, 4), date(2026, 7, 5)]
        self.assign = {
            "AAA UNO": {date(2026, 7, 3)},
            "BBB DOS": {date(2026, 7, 3), date(2026, 7, 4)},
            "CCC TRES": {date(2026, 7, 4), date(2026, 7, 5)},
            "DDD CUATRO": {date(2026, 7, 5)},
        }

    def _sched(self, tmp_path):
        csv = tmp_path / "p.csv"
        _write_csv(csv, self.pool, self.assign, self.dates)
        return load_presencial(csv, self.pool)

    def test_cohorts_for_weekend(self, tmp_path):
        sched = self._sched(tmp_path)
        w = Weekend(date(2026, 7, 3), date(2026, 7, 4), date(2026, 7, 5))
        c = cohorts_for_weekend(sched, w)
        assert c["vie"] == {"AAA UNO", "BBB DOS"}
        assert c["sab"] == {"BBB DOS", "CCC TRES"}
        assert c["dom"] == {"CCC TRES", "DDD CUATRO"}
        assert c["finde"] == {"AAA UNO", "BBB DOS", "CCC TRES", "DDD CUATRO"}

    def test_fds_presencial_counts_saturday_and_sunday_only(self, tmp_path):
        sched = self._sched(tmp_path)
        counts = fds_presencial_counts(sched, self.pool)
        assert counts["AAA UNO"] == 0   # solo viernes
        assert counts["BBB DOS"] == 1   # sábado
        assert counts["CCC TRES"] == 2  # sábado + domingo
        assert counts["DDD CUATRO"] == 1  # domingo


class TestLoadPresencialRealCsv:
    """Smoke contra el CSV presencial real (skip si no existe)."""

    def test_real_csv_loads_and_covers_pool(self):
        import glob

        from src.parse_excel import apply_vacaciones_override, parse_pool_extended

        csvs = sorted(glob.glob("output-v2/cuadrante-final-por-persona-*.csv"))
        if not csvs:
            import pytest
            pytest.skip("no hay CSV presencial real")
        pool = parse_pool_extended(
            "input/VACACIONES 2026 PARA GUARDIAS.xlsx", "nuevos-integrantes.yaml"
        )
        sched = load_presencial(csvs[-1], pool)
        # 5 personas de presencial cada día de la ventana.
        for d in [date(2026, 7, 1), date(2026, 8, 15), date(2026, 9, 30)]:
            assert len(sched.people_on(d)) == 5


# --------------------------------------------------------------------------- #
# Paso 3: restricciones duras universales (cobertura, no-mismo-día,           #
# disponibilidad, ≤1 servicio/día) — vía un escenario interno controlado.     #
# --------------------------------------------------------------------------- #
def _interno_scenario():
    """Un finde (Jul 3-5), 15 personas de cohorte, P06 de vacaciones el viernes."""
    ids = [f"P{n:02d}" for n in range(1, 16)]
    pool = _people(ids)
    for p in pool:
        if _person_id(p) == "P06":
            p.vacaciones = [DateRange(JUL3, JUL3)]
    assign = {}
    for n in range(1, 6):
        assign[f"P{n:02d}"] = {JUL3}
    for n in range(6, 11):
        assign[f"P{n:02d}"] = {JUL4}
    for n in range(11, 16):
        assign[f"P{n:02d}"] = {JUL5}
    sched = _make_sched(assign)
    slots = _slots_for({JUL3, JUL4, JUL5})
    return pool, sched, slots, [WEEKEND_JUL3]


class TestHardConstraints:
    def setup_method(self):
        self.pool, self.sched, self.slots, self.weekends = _interno_scenario()
        self.res = solve_localizada(self.slots, self.pool, self.sched, self.weekends, MODO_INTERNO)
        self.a = self.res.assignment

    def test_every_slot_covered_exactly_once(self):
        assert set(self.a.keys()) == set(self.slots)
        assert len(self.a) == 6  # 3 días listados × 2 servicios

    def test_assignees_are_real_people(self):
        valid = {_person_id(p) for p in self.pool}
        assert all(pid in valid for pid in self.a.values())

    def test_at_most_one_service_per_person_per_day(self):
        for d in (JUL3, JUL4, JUL5):
            day_assignees = [pid for s, pid in self.a.items() if s.fecha == d]
            assert len(day_assignees) == len(set(day_assignees))  # sin repetidos → ≤1 servicio

    def test_no_presencial_and_localizada_same_day(self):
        for slot, pid in self.a.items():
            assert not self.sched.on_presencial(pid, slot.fecha)

    def test_availability_respected(self):
        # P06 está de vacaciones el viernes → no puede cubrir ningún slot del Jul 3.
        jul3_assignees = {pid for s, pid in self.a.items() if s.fecha == JUL3}
        assert "P06" not in jul3_assignees

    def test_interno_assignees_in_weekend_cohort(self):
        cohort = (
            self.sched.people_on(JUL3) | self.sched.people_on(JUL4) | self.sched.people_on(JUL5)
        )
        assert all(pid in cohort for pid in self.a.values())


# --------------------------------------------------------------------------- #
# Paso 4: elegibilidad por modo (oficial) + degradación                       #
# --------------------------------------------------------------------------- #
def _oficial_scenario(with_outside=True, saliente_thursday=False):
    """Un finde Jul 3-5 con cohortes disjuntas vie/sáb/dom + 'outside' opcional."""
    F = [f"F{n}" for n in range(1, 6)]  # presencial viernes
    S = [f"S{n}" for n in range(1, 6)]  # presencial sábado
    D = [f"D{n}" for n in range(1, 6)]  # presencial domingo
    O = [f"O{n}" for n in range(1, 6)] if with_outside else []  # sin guardia el finde
    pool = _people(F + S + D + O)
    assign: dict[str, set] = {}
    for x in F:
        assign[x] = {JUL3}
    for x in S:
        assign[x] = {JUL4}
    for x in D:
        assign[x] = {JUL5}
    if saliente_thursday:
        assign["S1"] = {date(2026, 7, 2), JUL4}  # S1 saliente el viernes
    sched = _make_sched(assign)
    slots = _slots_for({JUL3, JUL4, JUL5})
    return pool, sched, slots, [WEEKEND_JUL3]


def _idx(pool, pid):
    return next(i for i, p in enumerate(pool) if _person_id(p) == pid)


def _slot(slots, fecha, servicio):
    return next(s for s in slots if s.fecha == fecha and s.servicio == servicio)


class TestOficialEligibility:
    def setup_method(self):
        self.pool, self.sched, self.slots, self.weekends = _oficial_scenario()
        self.elig = compute_eligibility(
            self.slots, self.pool, self.sched, self.weekends, MODO_OFICIAL
        )

    def test_friday_slot_eligible_is_saturday_cohort(self):
        fri = _slot(self.slots, JUL3, DIVAS)
        assert self.elig[(_idx(self.pool, "S1"), fri)] is True   # presencial sábado
        assert self.elig[(_idx(self.pool, "F1"), fri)] is False  # presencial viernes, no Sat-cohorte
        assert self.elig[(_idx(self.pool, "O1"), fri)] is False  # fuera de Sat-cohorte

    def test_saturday_slot_eligible_is_sunday_cohort(self):
        sab = _slot(self.slots, JUL4, DIVAS)
        assert self.elig[(_idx(self.pool, "D1"), sab)] is True   # presencial domingo
        assert self.elig[(_idx(self.pool, "S1"), sab)] is False  # presencial sábado (mismo día)

    def test_sunday_slot_excludes_weekend_cohort(self):
        dom = _slot(self.slots, JUL5, DIVAS)
        assert self.elig[(_idx(self.pool, "O1"), dom)] is True   # sin guardia el finde
        assert self.elig[(_idx(self.pool, "F1"), dom)] is False  # en cohorte del finde
        assert self.elig[(_idx(self.pool, "D1"), dom)] is False  # presencial domingo (cohorte)

    def test_no_saliente(self):
        pool, sched, slots, weekends = _oficial_scenario(saliente_thursday=True)
        elig = compute_eligibility(slots, pool, sched, weekends, MODO_OFICIAL)
        fri = _slot(slots, JUL3, DIVAS)
        # S1 es presencial el jueves → saliente el viernes → NO elegible pese a ser Sat-cohorte.
        assert elig[(_idx(pool, "S1"), fri)] is False
        assert elig[(_idx(pool, "S2"), fri)] is True


class TestOficialSolveSubsets:
    def setup_method(self):
        self.pool, self.sched, self.slots, self.weekends = _oficial_scenario()
        self.res = solve_localizada(
            self.slots, self.pool, self.sched, self.weekends, MODO_OFICIAL
        )
        self.a = self.res.assignment

    def test_feasible_no_degradation(self):
        assert len(self.a) == 6
        assert self.res.degradations == []

    def test_friday_assignees_in_saturday_cohort(self):
        for s, pid in self.a.items():
            if s.fecha == JUL3:
                assert pid in self.sched.people_on(JUL4)

    def test_saturday_assignees_in_sunday_cohort(self):
        for s, pid in self.a.items():
            if s.fecha == JUL4:
                assert pid in self.sched.people_on(JUL5)

    def test_sunday_assignees_outside_weekend_cohort(self):
        cohort = (
            self.sched.people_on(JUL3) | self.sched.people_on(JUL4) | self.sched.people_on(JUL5)
        )
        for s, pid in self.a.items():
            if s.fecha == JUL5:
                assert pid not in cohort


class TestDegradation:
    def setup_method(self):
        # Sin 'outside': el domingo oficial no tiene candidatos → debe degradar.
        self.pool, self.sched, self.slots, self.weekends = _oficial_scenario(with_outside=False)
        self.res = solve_localizada(
            self.slots, self.pool, self.sched, self.weekends, MODO_OFICIAL
        )
        self.a = self.res.assignment

    def test_still_feasible(self):
        assert len(self.a) == 6

    def test_degradation_logged_for_sunday(self):
        assert self.res.degradations, "se esperaba al menos una degradación"
        fechas = {d["fecha"] for d in self.res.degradations}
        assert JUL5 in fechas

    def test_friday_saturday_not_degraded(self):
        fechas = {d["fecha"] for d in self.res.degradations}
        assert JUL3 not in fechas
        assert JUL4 not in fechas

    def test_sunday_assignees_now_from_cohort(self):
        cohort = (
            self.sched.people_on(JUL3) | self.sched.people_on(JUL4) | self.sched.people_on(JUL5)
        )
        for s, pid in self.a.items():
            if s.fecha == JUL5:
                assert pid in cohort  # tras degradar, salen de la cohorte del finde


# --------------------------------------------------------------------------- #
# Paso 5: objetivos lexicográficos (spread, alivio, distancia-a-oficial)      #
# --------------------------------------------------------------------------- #
class TestEquitySpread:
    def test_load_is_balanced_over_two_slots(self):
        # 2 slots en días distintos, 2 personas elegibles para ambos → 1 cada una (spread 0).
        pool = _people(["A", "B"])
        sched = _make_sched({"A": {JUL19}, "B": {JUL19}})  # ambas en cohorte, libres V y S
        slots = [Slot(JUL17, DIVAS), Slot(JUL18, DIVAS)]
        res = solve_localizada(slots, pool, sched, [WEEKEND_JUL17], MODO_INTERNO)
        assert sorted(res.assignment.values()) == ["A", "B"]  # cada una exactamente una


class TestAlivio:
    # Dos órdenes opuestos: solo el objetivo de alivio (no un pick arbitrario)
    # puede satisfacer AMBOS. La persona con más findes de presencial cede la localizada.
    def test_relief_gives_slot_to_b_when_a_is_heavier(self):
        pool = _people(["A", "B"])
        sched = _make_sched({"A": {JUL18, date(2026, 7, 25)}, "B": {JUL19}})  # fds: A=2, B=1
        res = solve_localizada([Slot(JUL17, DIVAS)], pool, sched, [WEEKEND_JUL17], MODO_INTERNO)
        assert res.assignment[Slot(JUL17, DIVAS)] == "B"

    def test_relief_gives_slot_to_a_when_b_is_heavier(self):
        pool = _people(["A", "B"])
        sched = _make_sched({"A": {JUL18}, "B": {JUL19, date(2026, 7, 26)}})  # fds: A=1, B=2
        res = solve_localizada([Slot(JUL17, DIVAS)], pool, sched, [WEEKEND_JUL17], MODO_INTERNO)
        assert res.assignment[Slot(JUL17, DIVAS)] == "A"


class TestDistanceToAnchor:
    def test_anchoring_to_own_solution_reproduces_it(self):
        # Anclar interno a una de sus propias soluciones óptimas → idéntica (distancia 0).
        pool, sched, slots, weekends = _interno_scenario()
        base = solve_localizada(slots, pool, sched, weekends, MODO_INTERNO)
        anchored = solve_localizada(
            slots, pool, sched, weekends, MODO_INTERNO, anchor=base.assignment
        )
        assert anchored.assignment == base.assignment


# --------------------------------------------------------------------------- #
# Paso 6: delta, writers (xlsx/csv/md)                                        #
# --------------------------------------------------------------------------- #
from src.export_localizada import (  # noqa: E402
    build_localizada_report,
    compute_delta,
    write_localizada_csv,
    write_localizada_xlsx,
)


class TestComputeDelta:
    def test_identical_assignments_no_delta(self):
        a = {Slot(JUL3, DIVAS): "X", Slot(JUL3, HSA): "Y"}
        assert compute_delta(a, dict(a)) == []

    def test_differing_slot_reported(self):
        ofi = {Slot(JUL3, DIVAS): "X", Slot(JUL4, DIVAS): "Y"}
        inte = {Slot(JUL3, DIVAS): "X", Slot(JUL4, DIVAS): "Z"}
        delta = compute_delta(ofi, inte)
        assert len(delta) == 1
        assert delta[0]["slot"] == Slot(JUL4, DIVAS)
        assert delta[0]["oficial"] == "Y"
        assert delta[0]["interno"] == "Z"


class TestOficialInternoDelta:
    def test_sunday_differs_between_modes(self):
        pool, sched, slots, weekends = _oficial_scenario(with_outside=True)
        ofi = solve_localizada(slots, pool, sched, weekends, MODO_OFICIAL)
        inte = solve_localizada(
            slots, pool, sched, weekends, MODO_INTERNO, anchor=ofi.assignment
        )
        delta = compute_delta(ofi.assignment, inte.assignment)
        # El domingo oficial sale de 'outside'; el interno, de la cohorte → difieren.
        assert JUL5 in {d["slot"].fecha for d in delta}


class TestWriters:
    def setup_method(self):
        self.pool, self.sched, self.slots, self.weekends = _interno_scenario()
        self.res = solve_localizada(self.slots, self.pool, self.sched, self.weekends, MODO_INTERNO)

    def test_csv_shape_and_sums(self, tmp_path):
        path = tmp_path / "loc.csv"
        write_localizada_csv(self.res.assignment, self.slots, self.pool, path)
        import csv as _csv

        with open(path, encoding="utf-8") as f:
            rows = list(_csv.reader(f))
        header = rows[0]
        assert header[0] == "Persona"
        assert len(header) == 1 + len(self.slots)  # una columna por slot
        # Cada slot (columna) suma exactamente 1 (cobertura).
        body = rows[1:]
        for col in range(1, len(header)):
            col_sum = sum(int(r[col]) for r in body)
            assert col_sum == 1

    def test_xlsx_created_with_sheets(self, tmp_path):
        path = tmp_path / "loc.xlsx"
        write_localizada_xlsx(self.res.assignment, self.slots, path, sched=self.sched)
        import openpyxl

        wb = openpyxl.load_workbook(path)
        assert "Cuadrante" in wb.sheetnames
        assert "Por persona" in wb.sheetnames

    def test_cuadrante_sheet_shows_localizada_and_presencial(self, tmp_path):
        path = tmp_path / "loc.xlsx"
        write_localizada_xlsx(self.res.assignment, self.slots, path, sched=self.sched)
        import openpyxl

        ws = openpyxl.load_workbook(path)["Cuadrante"]
        headers = [c.value for c in ws[1]]
        assert headers[:4] == ["Fecha", "Día", "DIVAS", "HSA"]
        assert "Presencial 1" in headers and "Presencial 5" in headers

        # Localiza la fila del viernes 03/07/2026 y comprueba localizada + presencial.
        jul3_row = None
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] == "03/07/2026":
                jul3_row = row
                break
        assert jul3_row is not None
        # DIVAS (col 3) = quien tenga el slot DIVAS del Jul 3.
        assert jul3_row[2] == self.res.assignment[Slot(JUL3, DIVAS)]
        # Las 5 columnas de presencial (índices 4..8) = los presenciales de ese día.
        presencial_cells = {c for c in jul3_row[4:9] if c}
        assert presencial_cells == self.sched.people_on(JUL3)


class TestReport:
    def test_report_has_sections_and_degradation(self):
        pool, sched, slots, weekends = _oficial_scenario(with_outside=False)
        ofi = solve_localizada(slots, pool, sched, weekends, MODO_OFICIAL)
        inte = solve_localizada(slots, pool, sched, weekends, MODO_INTERNO, anchor=ofi.assignment)
        delta = compute_delta(ofi.assignment, inte.assignment)
        md = build_localizada_report(ofi, inte, delta, sched, pool, slots)
        assert "# " in md  # título
        assert "Delta" in md or "delta" in md
        assert "Degrada" in md  # sección de degradación
        assert "localizada" in md.lower()
        # La degradación del domingo (sin outside) debe aparecer listada.
        assert "2026-07-05" in md


# --------------------------------------------------------------------------- #
# Paso 7: end-to-end contra el CSV presencial real                            #
# --------------------------------------------------------------------------- #
class TestEndToEnd:
    def _has_real_csv(self):
        import glob
        return bool(glob.glob("output-v2/cuadrante-final-por-persona-*.csv"))

    def test_run_produces_all_artifacts_and_is_consistent(self, tmp_path):
        import csv as _csv

        import pytest

        from src.solve_localizada import run

        if not self._has_real_csv():
            pytest.skip("no hay CSV presencial real")

        result = run(out_dir=str(tmp_path), stamp="test", time_limit=60)

        # Los 5 artefactos existen.
        for key in ("xlsx_oficial", "xlsx_interno", "csv_oficial", "csv_interno", "reporte"):
            assert result.paths[key].exists(), key

        # 59 slots de finde.
        assert len(result.slots) == 59

        # Cobertura: cada slot exactamente 1 persona en ambos modos.
        assert len(result.oficial.assignment) == 59
        assert len(result.interno.assignment) == 59

        # CSV oficial: cada columna de slot suma 1.
        with open(result.paths["csv_oficial"], encoding="utf-8") as f:
            rows = list(_csv.reader(f))
        for col in range(1, len(rows[0])):
            assert sum(int(r[col]) for r in rows[1:]) == 1

        # Invariante dura: nadie presencial + localizada el mismo día (ambos modos).
        for res in (result.oficial, result.interno):
            for slot, pid in res.assignment.items():
                assert not result.sched.on_presencial(pid, slot.fecha)

    def test_interno_assignees_in_weekend_cohort(self, tmp_path):
        import pytest

        from src.localizadas_data import build_weekends
        from src.presencial_input import cohorts_for_weekend
        from src.solve_localizada import run

        if not self._has_real_csv():
            pytest.skip("no hay CSV presencial real")

        result = run(out_dir=str(tmp_path), stamp="test", time_limit=60)
        weekends = build_weekends(__import__("src.calendar_data", fromlist=["build_calendar"]).build_calendar())
        d2w = {d: w for w in weekends for d in w.dias}
        for slot, pid in result.interno.assignment.items():
            cohort = cohorts_for_weekend(result.sched, d2w[slot.fecha])["finde"]
            assert pid in cohort  # interno siempre reparte dentro de la cohorte del finde
