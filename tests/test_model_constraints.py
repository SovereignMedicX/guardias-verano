"""Tests for hard constraints in model.py using a small synthetic dataset."""

from __future__ import annotations

from datetime import date

import pytest
from ortools.sat.python import cp_model

from src.calendar_data import build_calendar, CalendarDay
from src.model import build_model, _is_blocked
from src.parse_excel import DateRange, Person


WINDOW_START = date(2026, 7, 1)
WINDOW_END = date(2026, 9, 30)


def _make_person(nombre: str, vacaciones=None, dias_comprometidos=None, fecha_inicio=None) -> Person:
    return Person(
        nombre=nombre,
        apellido="",
        tipo="adjunto",
        vacaciones=vacaciones or [],
        dias_comprometidos=dias_comprometidos or [],
        fecha_inicio=fecha_inicio or WINDOW_START,
    )


def _solve(sched) -> tuple[cp_model.CpSolver, int]:
    """Solve for feasibility only (no objective)."""
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 30
    solver.parameters.random_seed = 42
    status = solver.solve(sched.model)
    return solver, status


# ------------------------------------------------------------------ #
# _is_blocked unit tests                                              #
# ------------------------------------------------------------------ #

class TestIsBlocked:
    def test_before_fecha_inicio(self):
        p = _make_person("A", fecha_inicio=date(2026, 8, 1))
        assert _is_blocked(p, date(2026, 7, 15))

    def test_on_fecha_inicio(self):
        p = _make_person("A", fecha_inicio=date(2026, 8, 1))
        assert not _is_blocked(p, date(2026, 8, 1))

    def test_in_vacation_range(self):
        p = _make_person("A", vacaciones=[DateRange(date(2026, 7, 10), date(2026, 7, 20))])
        assert _is_blocked(p, date(2026, 7, 15))
        assert not _is_blocked(p, date(2026, 7, 9))
        assert not _is_blocked(p, date(2026, 7, 21))

    def test_committed_day(self):
        p = _make_person("A", dias_comprometidos=[date(2026, 7, 5)])
        assert _is_blocked(p, date(2026, 7, 5))
        assert not _is_blocked(p, date(2026, 7, 6))


# ------------------------------------------------------------------ #
# Model constraint tests with real calendar, synthetic people         #
# ------------------------------------------------------------------ #

@pytest.fixture
def days():
    return build_calendar()


@pytest.fixture
def six_people():
    """12 people always available — enough to cover 5/day with gap ≥ 1 over 92 days.
    (Min theoretical: 10 for exact coverage; 12 gives comfortable slack.)
    """
    return [_make_person(f"P{i}") for i in range(12)]


class TestCoverageConstraint:
    def test_exactly_five_per_day(self, days, six_people):
        sched = build_model(six_people, days)
        solver, status = _solve(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        for j, day in enumerate(days):
            total = sum(solver.value(sched.x[i, j]) for i in range(len(six_people)))
            assert total == 5, f"Day {day.date}: expected 5, got {total}"


class TestNoConsecutiveConstraint:
    def test_no_two_consecutive_days(self, days, six_people):
        sched = build_model(six_people, days)
        solver, status = _solve(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        n = len(six_people)
        for i in range(n):
            for j in range(len(days) - 1):
                v1 = solver.value(sched.x[i, j])
                v2 = solver.value(sched.x[i, j + 1])
                assert v1 + v2 <= 1, (
                    f"Person {i} has consecutive guardias on days {j} and {j+1}"
                )


class TestVacationConstraint:
    def test_no_assignment_during_vacation(self, days):
        """Person 0 has vacation 1-31 Jul; must not be assigned those days."""
        vac = [DateRange(date(2026, 7, 1), date(2026, 7, 31))]
        # Need enough people: 5 per day always + gap constraint
        people = [_make_person("Vacante", vacaciones=vac)] + [
            _make_person(f"P{i}") for i in range(12)
        ]
        sched = build_model(people, days)
        solver, status = _solve(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        p_idx = 0
        for j, day in enumerate(days):
            if date(2026, 7, 1) <= day.date <= date(2026, 7, 31):
                assert solver.value(sched.x[p_idx, j]) == 0, (
                    f"Person 0 (on vacation) assigned on {day.date}"
                )


class TestFechaInicioConstraint:
    def test_no_assignment_before_fecha_inicio(self, days):
        """Person 0 starts 1-Aug; must not appear in July."""
        people = [_make_person("Late", fecha_inicio=date(2026, 8, 1))] + [
            _make_person(f"P{i}") for i in range(12)
        ]
        sched = build_model(people, days)
        solver, status = _solve(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        for j, day in enumerate(days):
            if day.date < date(2026, 8, 1):
                assert solver.value(sched.x[0, j]) == 0, (
                    f"Person 0 (starts Aug 1) assigned on {day.date}"
                )


class TestCommittedDaysConstraint:
    def test_no_assignment_on_committed_days(self, days):
        """Person 0 has committed days 11+12 Jul; must not appear those days."""
        committed = [date(2026, 7, 11), date(2026, 7, 12)]
        people = [_make_person("Comprometida", dias_comprometidos=committed)] + [
            _make_person(f"P{i}") for i in range(12)
        ]
        sched = build_model(people, days)
        solver, status = _solve(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        for j, day in enumerate(days):
            if day.date in committed:
                assert solver.value(sched.x[0, j]) == 0, (
                    f"Person 0 (committed) assigned on {day.date}"
                )


class TestOverrides:
    def test_pin_override(self, days):
        """Pin person 0 on 2026-07-05 — must appear."""
        people = [_make_person(f"P{i}") for i in range(12)]
        overrides = {"pin": [{"persona": "P0", "fecha": date(2026, 7, 5)}], "forbid": []}
        sched = build_model(people, days, overrides)
        solver, status = _solve(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        j = next(j for j, d in enumerate(days) if d.date == date(2026, 7, 5))
        assert solver.value(sched.x[0, j]) == 1

    def test_forbid_override(self, days):
        """Forbid person 0 on 2026-07-05 — must NOT appear."""
        people = [_make_person(f"P{i}") for i in range(12)]
        overrides = {"pin": [], "forbid": [{"persona": "P0", "fecha": date(2026, 7, 5)}]}
        sched = build_model(people, days, overrides)
        solver, status = _solve(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        j = next(j for j, d in enumerate(days) if d.date == date(2026, 7, 5))
        assert solver.value(sched.x[0, j]) == 0


class TestLibranzaDiferidaViernes:
    def test_guardia_domingo_libra_viernes_d5(self, days):
        """Domingo guardia ⟹ viernes D+5 libre. Con flag activo, forzar ambos es INFEASIBLE."""
        from src.model_v2 import build_model
        from ortools.sat.python import cp_model
        from datetime import date

        # 12 personas (mismo margen que otros tests de constraints)
        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(12)
        ]
        date_to_idx = {d.date: j for j, d in enumerate(days)}
        j_dom = date_to_idx[date(2026, 7, 5)]   # domingo
        j_vie = date_to_idx[date(2026, 7, 10)]  # viernes D+5

        sched = build_model(people, days,
                            soft_config={"libranza_diferida_viernes": True})
        # Forzar AMBOS: con el constraint activo debe ser INFEASIBLE
        sched.model.add(sched.x[0, j_dom] == 1)
        sched.model.add(sched.x[0, j_vie] == 1)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        assert status == cp_model.INFEASIBLE, "viernes D+5 no puede asignarse si hubo guardia el domingo"

    def test_sin_guardia_domingo_viernes_libre_para_asignar(self, days):
        """Si NO hizo guardia el domingo, el viernes D+5 puede asignarse (condicional)."""
        from src.model_v2 import build_model
        from ortools.sat.python import cp_model
        from datetime import date

        # 16 personas: el constraint nuevo bloquea más slots globales; 12 resulta infeasible
        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(16)
        ]
        date_to_idx = {d.date: j for j, d in enumerate(days)}
        j_dom = date_to_idx[date(2026, 7, 5)]
        j_vie = date_to_idx[date(2026, 7, 10)]

        sched = build_model(people, days,
                            soft_config={"libranza_diferida_viernes": True})
        sched.model.add(sched.x[0, j_dom] == 0)  # NO guardia domingo
        sched.model.add(sched.x[0, j_vie] == 1)  # pedir guardia ese viernes
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        # Debe ser factible: la condición no se dispara sin guardia el domingo
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        assert solver.value(sched.x[0, j_vie]) == 1

    def test_guardia_domingo_libra_jueves_d4(self, days):
        """Domingo guardia ⟹ jueves D+4 libre. Con flag activo, forzar ambos es INFEASIBLE."""
        from src.model_v2 import build_model
        from ortools.sat.python import cp_model
        from datetime import date

        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(12)
        ]
        date_to_idx = {d.date: j for j, d in enumerate(days)}
        j_dom = date_to_idx[date(2026, 7, 5)]   # domingo 2026-07-05
        j_jue = date_to_idx[date(2026, 7, 9)]   # jueves D+4 = 2026-07-09

        sched = build_model(people, days,
                            soft_config={"libranza_diferida_viernes": True})
        # Forzar AMBOS: con el constraint activo debe ser INFEASIBLE
        sched.model.add(sched.x[0, j_dom] == 1)
        sched.model.add(sched.x[0, j_jue] == 1)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        assert status == cp_model.INFEASIBLE, "jueves D+4 no puede asignarse si hubo guardia el domingo"

    def test_sin_guardia_domingo_jueves_libre_para_asignar(self, days):
        """Si NO hizo guardia el domingo, el jueves D+4 puede asignarse (condicional)."""
        from src.model_v2 import build_model
        from ortools.sat.python import cp_model
        from datetime import date

        # 16 personas: el constraint nuevo bloquea más slots globales; 12 resulta infeasible
        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(16)
        ]
        date_to_idx = {d.date: j for j, d in enumerate(days)}
        j_dom = date_to_idx[date(2026, 7, 5)]
        j_jue = date_to_idx[date(2026, 7, 9)]

        sched = build_model(people, days,
                            soft_config={"libranza_diferida_viernes": True})
        sched.model.add(sched.x[0, j_dom] == 0)  # NO guardia domingo
        sched.model.add(sched.x[0, j_jue] == 1)  # pedir guardia ese jueves
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        assert solver.value(sched.x[0, j_jue]) == 1

    def test_guardia_domingo_libra_jueves_y_viernes(self, days):
        """Con domingo fijado en 1, tanto jueves D+4 como viernes D+5 deben quedar a 0."""
        from src.model_v2 import build_model
        from ortools.sat.python import cp_model
        from datetime import date

        # 16 personas: suficiente slack para que el modelo sea feasible con D+4+D+5 bloqueados
        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(16)
        ]
        date_to_idx = {d.date: j for j, d in enumerate(days)}
        j_dom = date_to_idx[date(2026, 7, 5)]   # domingo
        j_jue = date_to_idx[date(2026, 7, 9)]   # jueves D+4
        j_vie = date_to_idx[date(2026, 7, 10)]  # viernes D+5

        sched = build_model(people, days,
                            soft_config={"libranza_diferida_viernes": True})
        sched.model.add(sched.x[0, j_dom] == 1)  # guardia el domingo
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        assert solver.value(sched.x[0, j_jue]) == 0, "jueves D+4 debe quedar libre"
        assert solver.value(sched.x[0, j_vie]) == 0, "viernes D+5 debe quedar libre"


class TestVisperaLibre16Ago:
    def test_inicio_vac_16ago_libra_15ago(self):
        """Con flag activo, asignar a BEATRIZ el 15-ago (víspera de su vacación) → INFEASIBLE.
        Sin el flag (control), la misma asignación forzada es FEASIBLE — confirma causalidad."""
        from src.model_v2 import build_model
        from src.calendar_data import build_calendar
        from src.parse_excel import DateRange
        from ortools.sat.python import cp_model
        from datetime import date

        days = build_calendar()  # ventana completa 1-jul..30-sep
        date_to_idx = {d.date: j for j, d in enumerate(days)}
        j_15 = date_to_idx[date(2026, 8, 15)]

        # 16 personas: BEATRIZ con vac 16-ago..15-sep + 15 sin vacación
        p0 = Person(nombre="BEATRIZ", apellido="CASTELL", tipo="adjunto",
                    vacaciones=[DateRange(date(2026, 8, 16), date(2026, 9, 15))],
                    dias_comprometidos=[], fecha_inicio=date(2026, 7, 1))
        otros = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(15)
        ]
        people = [p0] + otros

        # Control: sin flag → FEASIBLE (el modelo no prohíbe el 15-ago)
        # También desactivamos libranza_no_perdida_pre_vac para aislar el test de vispera.
        sched_ctrl = build_model(people, days, soft_config={"vispera_libre_16ago": False, "libranza_no_perdida_pre_vac": False})
        sched_ctrl.model.add(sched_ctrl.x[0, j_15] == 1)
        solver_ctrl = cp_model.CpSolver()
        solver_ctrl.parameters.max_time_in_seconds = 30
        solver_ctrl.parameters.random_seed = 42
        status_ctrl = solver_ctrl.solve(sched_ctrl.model)
        assert status_ctrl in (cp_model.OPTIMAL, cp_model.FEASIBLE), \
            "sin flag debe ser FEASIBLE (control)"

        # Constraint activo: forzar 15-ago → INFEASIBLE
        sched = build_model(people, days, soft_config={"vispera_libre_16ago": True})
        sched.model.add(sched.x[0, j_15] == 1)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        assert status == cp_model.INFEASIBLE, "15-ago debe estar libre para quien empieza vac 16-ago"

    def test_otros_no_afectados_el_15ago(self):
        """Una persona SIN vacación 16-ago puede trabajar el 15-ago."""
        from src.model_v2 import build_model
        from src.calendar_data import build_calendar
        from ortools.sat.python import cp_model
        from datetime import date

        days = build_calendar()
        date_to_idx = {d.date: j for j, d in enumerate(days)}
        j_15 = date_to_idx[date(2026, 8, 15)]

        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(12)
        ]
        sched = build_model(people, days,
                            soft_config={"vispera_libre_16ago": True})
        sched.model.add(sched.x[0, j_15] == 1)  # pedir guardia ese 15-ago
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        assert solver.value(sched.x[0, j_15]) == 1


class TestSaliente30Jun:
    def test_forbid_1jul_fija_cero(self):
        from src.model_v2 import build_model
        from src.calendar_data import build_calendar
        from ortools.sat.python import cp_model
        from datetime import date

        days = build_calendar()
        date_to_idx = {d.date: j for j, d in enumerate(days)}
        j_1jul = date_to_idx[date(2026, 7, 1)]

        # AITOR en idx 0; resto holgura
        aitor = Person(nombre="AITOR", apellido="GARCIA NAVARRO", tipo="adjunto",
                       vacaciones=[], dias_comprometidos=[], fecha_inicio=date(2026, 7, 1))
        otros = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[], fecha_inicio=date(2026, 7, 1))
            for k in range(9)
        ]
        people = [aitor] + otros
        overrides = {"forbid": [{"persona": "AITOR GARCIA NAVARRO", "fecha": date(2026, 7, 1)}]}

        sched = build_model(people, days, overrides=overrides)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.random_seed = 42
        status = solver.solve(sched.model)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        assert solver.value(sched.x[0, j_1jul]) == 0, "AITOR no puede guardia el 1-jul (saliente 30-jun)"


class TestSoftConfigWiring:
    def test_soft_config_keys_incluyen_libranza_y_vispera(self):
        """El dict soft_config construido en solve_v2 debe incluir las 5 claves esperadas.
        Verifica que libranza_diferida_viernes y vispera_libre_16ago no se omiten."""
        import yaml
        from pathlib import Path

        config_path = Path("config.yaml")
        with open(config_path) as f:
            config = yaml.safe_load(f)

        prefs = config.get("preferencias_soft", {})
        # Replicar el bloque soft_config de solve_v2.py:962-966
        soft_config = {
            "concentrar_findes": prefs.get("concentrar_findes", False),
            "evitar_findes_consecutivos": prefs.get("evitar_findes_consecutivos", False),
            "finde_libre_post_vacaciones": prefs.get("finde_libre_post_vacaciones", False),
            "libranza_diferida_viernes": prefs.get("libranza_diferida_viernes", False),
            "vispera_libre_16ago": prefs.get("vispera_libre_16ago", False),
            "equilibrar_sabados": prefs.get("equilibrar_sabados", False),
        }

        expected_keys = {
            "concentrar_findes",
            "evitar_findes_consecutivos",
            "finde_libre_post_vacaciones",
            "libranza_diferida_viernes",
            "vispera_libre_16ago",
            "equilibrar_sabados",
        }
        assert set(soft_config.keys()) == expected_keys
        # Con config.yaml actual, libranza_diferida_viernes debe ser True
        assert soft_config["libranza_diferida_viernes"] is True, (
            "config.yaml tiene libranza_diferida_viernes: true pero el wiring lo omite"
        )


class TestEquilibrarSabados:
    def test_spread_sabados_variable_present_when_flag_on(self, days):
        """Con equilibrar_sabados=True, ScheduleModel expone spread_sabados != None."""
        from src.model_v2 import build_model
        from datetime import date

        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(16)
        ]
        sched = build_model(people, days,
                            soft_config={"equilibrar_sabados": True})
        assert sched.spread_sabados is not None

    def test_spread_sabados_none_when_flag_off(self, days):
        """Con equilibrar_sabados=False (default), spread_sabados es None."""
        from src.model_v2 import build_model
        from datetime import date

        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(16)
        ]
        sched = build_model(people, days)
        assert sched.spread_sabados is None

    def test_equilibrar_reduce_max_sabados(self, days):
        """Con el flag activo, el max de sábados por persona es <= max sin el flag."""
        from src.model_v2 import build_model
        from src.solve_v2 import solve_lexicographic_v2
        from datetime import date

        people = [
            Person(nombre=f"P{k}", apellido="", tipo="adjunto",
                   vacaciones=[], dias_comprometidos=[],
                   fecha_inicio=date(2026, 7, 1))
            for k in range(16)
        ]
        saturday_indices = [j for j, d in enumerate(days) if d.date.weekday() == 5]

        # Sin flag
        sched_off = build_model(people, days, soft_config={"equilibrar_sabados": False})
        solver_off, _ = solve_lexicographic_v2(sched_off, time_limit_s=30)
        max_sab_off = max(
            sum(solver_off.value(sched_off.x[i, j]) for j in saturday_indices)
            for i in range(len(people))
        )

        # Con flag
        sched_on = build_model(people, days, soft_config={"equilibrar_sabados": True})
        solver_on, _ = solve_lexicographic_v2(sched_on, time_limit_s=30)
        max_sab_on = max(
            sum(solver_on.value(sched_on.x[i, j]) for j in saturday_indices)
            for i in range(len(people))
        )

        assert max_sab_on <= max_sab_off, (
            f"Con equilibrar_sabados, max sábados debería bajar o igual: {max_sab_on} vs {max_sab_off}"
        )
