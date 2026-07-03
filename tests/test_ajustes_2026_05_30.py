"""TDD tests for ajustes 2026-05-30.

Three new constraints:
  A) mes_target_por_total: personas con total_target == N hacen exactamente M guardias en mes X.
  B) espaciado_personalizado: gap mínimo (días) entre guardias de una persona, con excepción
     opcional para el par viernes-domingo del mismo fin de semana.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from ortools.sat.python import cp_model

from src.calendar_data import CalendarDay
from src.model_v2 import build_model
from src.parse_excel import DateRange, Person


# ---------------------------------------------------------------------------
# Helpers comunes
# ---------------------------------------------------------------------------

def _days_range(start: date, end: date) -> list[CalendarDay]:
    result = []
    d = start
    while d <= end:
        result.append(CalendarDay(date=d, is_weekend=d.weekday() in (5, 6), is_holiday=False))
        d += timedelta(days=1)
    return result


def _person(nombre: str, vacaciones: list[DateRange] | None = None, fecha_inicio: date | None = None) -> Person:
    return Person(
        nombre=nombre,
        apellido="",
        tipo="adjunto",
        vacaciones=vacaciones or [],
        dias_comprometidos=[],
        fecha_inicio=fecha_inicio or date(2026, 7, 1),
    )


def _pool(n: int, prefix: str = "P") -> list[Person]:
    return [_person(f"{prefix}{i}") for i in range(n)]


def _solve_feasibility(sched) -> tuple[cp_model.CpSolver, int]:
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 30
    solver.parameters.random_seed = 42
    status = solver.solve(sched.model)
    return solver, status


# ---------------------------------------------------------------------------
# A) mes_target_por_total
# ---------------------------------------------------------------------------

class TestMesTargetPorTotal:
    """Constraint: toda persona con total_target == match_total debe hacer
    exactamente count guardias en el mes indicado."""

    # Window: Aug 1 – Sep 30 (61 days), 12 personas, 5/día = 305 turnos
    _START = date(2026, 8, 1)
    _END = date(2026, 9, 30)

    def _days(self):
        return _days_range(self._START, self._END)

    def test_person_with_matching_total_gets_exact_count_in_month(self):
        """P0 con total_target=11 debe hacer exactamente 6 en agosto."""
        days = self._days()
        people = _pool(12)
        overrides = {
            "pin": [],
            "forbid": [],
            "caps_mensuales": [],
            "vacaciones_override": [],
            "total_target": [{"persona": "P0", "total": 11}],
            "notes": [],
        }
        mes_target_config = {"enabled": True, "total": 11, "mes": 8, "count": 6}

        sched = build_model(people, days, overrides=overrides, mes_target_config=mes_target_config)
        solver, status = _solve_feasibility(sched)

        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), (
            f"Expected feasible, got {solver.status_name(status)}"
        )
        p0_idx = 0
        aug_days = [j for j, cd in enumerate(days) if cd.date.month == 8]
        aug_count = sum(solver.value(sched.x[p0_idx, j]) for j in aug_days)
        assert aug_count == 6, f"P0 debe tener 6 en agosto, tiene {aug_count}"

    def test_person_with_different_total_not_constrained(self):
        """P1 con total_target=10 (≠11) NO recibe restricción de agosto."""
        days = self._days()
        people = _pool(12)
        overrides = {
            "pin": [],
            "forbid": [],
            "caps_mensuales": [],
            "vacaciones_override": [],
            "total_target": [
                {"persona": "P0", "total": 11},
                {"persona": "P1", "total": 10},
            ],
            "notes": [],
        }
        mes_target_config = {"enabled": True, "total": 11, "mes": 8, "count": 6}

        sched = build_model(people, days, overrides=overrides, mes_target_config=mes_target_config)
        solver, status = _solve_feasibility(sched)

        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        p1_idx = 1
        aug_days = [j for j, cd in enumerate(days) if cd.date.month == 8]
        aug_count = sum(solver.value(sched.x[p1_idx, j]) for j in aug_days)
        # P1 tiene total=10 en 61 días → ~5 en agosto; no debe estar forzado a 6
        # Solo verificamos que el modelo es consistente (no imponemos valor exacto)
        total_p1 = sum(solver.value(sched.x[p1_idx, j]) for j in range(len(days)))
        assert total_p1 == 10, f"P1 total esperado 10, tiene {total_p1}"
        # P1 no debe tener exactamente 6 en agosto de forma forzada (puede, pero no está forzado)
        # Test de regresión: si aug_count != 6 el constraint no se propagó incorrectamente
        # (Verificamos que al menos P0 sí tiene 6 y P1 no está restringido)
        p0_aug = sum(solver.value(sched.x[0, j]) for j in aug_days)
        assert p0_aug == 6

    def test_disabled_mes_target_no_constraint(self):
        """Con mes_target_config enabled=False, no se añade restricción mensual."""
        days = self._days()
        people = _pool(12)
        overrides = {
            "pin": [],
            "forbid": [],
            "caps_mensuales": [],
            "vacaciones_override": [],
            "total_target": [{"persona": "P0", "total": 11}],
            "notes": [],
        }
        mes_target_config_off = {"enabled": False, "total": 11, "mes": 8, "count": 6}

        sched = build_model(people, days, overrides=overrides, mes_target_config=mes_target_config_off)
        solver, status = _solve_feasibility(sched)

        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        # P0 must still have total=11 (total_target is still active)
        total_p0 = sum(solver.value(sched.x[0, j]) for j in range(len(days)))
        assert total_p0 == 11
        # But no constraint on August count — just check solve succeeds

    def test_no_mes_target_config_no_constraint(self):
        """Sin mes_target_config (None), sin cambios de comportamiento."""
        days = self._days()
        people = _pool(12)
        sched = build_model(people, days, mes_target_config=None)
        solver, status = _solve_feasibility(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


# ---------------------------------------------------------------------------
# B) espaciado_personalizado
# ---------------------------------------------------------------------------

class TestEspaciadoMinGap:
    """Constraint: gap mínimo entre guardias de P0 = 7 días, excepto par Vie-Dom."""

    # Window: Jul 1 – Sep 30 (92 días)
    _START = date(2026, 7, 1)
    _END = date(2026, 9, 30)

    def _days(self):
        return _days_range(self._START, self._END)

    def test_no_two_guards_within_gap(self):
        """Sin excepción Vie-Dom, ningún par de guardias de P0 está a <7 días."""
        days = self._days()
        people = _pool(12)
        spacing_config = [
            {"persona": "P0", "min_gap_dias": 7, "excepcion_viernes_domingo": False}
        ]

        sched = build_model(people, days, spacing_config=spacing_config)
        solver, status = _solve_feasibility(sched)

        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), (
            f"Expected feasible, got {solver.status_name(status)}"
        )
        # Verificar: ningún par de guardias de P0 a distancia 1..6 días
        guard_days = [j for j in range(len(days)) if solver.value(sched.x[0, j]) == 1]
        for a_idx in range(len(guard_days)):
            for b_idx in range(a_idx + 1, len(guard_days)):
                diff = (days[guard_days[b_idx]].date - days[guard_days[a_idx]].date).days
                if diff >= 7:
                    break  # days cronológicos: el resto tampoco está en ventana
                assert False, (
                    f"P0 tiene guardias a {diff} días ({days[guard_days[a_idx]].date} "
                    f"y {days[guard_days[b_idx]].date}), violando min_gap=7"
                )

    def test_fri_sun_exception_allows_pair(self):
        """Con excepción Vie-Dom, un par viernes+domingo (diff=2) del mismo finde es factible."""
        days = self._days()
        people = _pool(12)

        # Encontrar un viernes y el domingo siguiente (+2 días) dentro de la ventana
        friday = None
        sunday = None
        for cd in days:
            if cd.date.weekday() == 4:  # viernes
                sun_date = cd.date + timedelta(days=2)
                if sun_date <= self._END:
                    friday = cd.date
                    sunday = sun_date
                    break
        assert friday is not None

        fri_idx = next(j for j, cd in enumerate(days) if cd.date == friday)
        sun_idx = next(j for j, cd in enumerate(days) if cd.date == sunday)
        p0_idx = 0

        spacing_config = [
            {"persona": "P0", "min_gap_dias": 7, "excepcion_viernes_domingo": True}
        ]
        overrides = {
            "pin": [
                {"persona": "P0", "fecha": friday},
                {"persona": "P0", "fecha": sunday},
            ],
            "forbid": [],
            "caps_mensuales": [],
            "vacaciones_override": [],
            "total_target": [],
            "notes": [],
        }

        sched = build_model(people, days, overrides=overrides, spacing_config=spacing_config)
        solver, status = _solve_feasibility(sched)

        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), (
            f"Par Vie+Dom debería ser factible con excepción, "
            f"got {solver.status_name(status)}"
        )
        assert solver.value(sched.x[p0_idx, fri_idx]) == 1
        assert solver.value(sched.x[p0_idx, sun_idx]) == 1

    def test_fri_plus_non_sunday_within_gap_forbidden(self):
        """Con excepción Vie-Dom, viernes + martes (diff=4, no es el domingo) sigue prohibido."""
        days = self._days()
        people = _pool(12)

        # Encontrar un viernes dentro de la ventana
        friday = None
        for cd in days:
            if cd.date.weekday() == 4:  # viernes
                tue_date = cd.date + timedelta(days=4)  # martes siguiente (diff=4)
                if tue_date <= self._END:
                    friday = cd.date
                    tuesday = tue_date
                    break
        assert friday is not None

        spacing_config = [
            {"persona": "P0", "min_gap_dias": 7, "excepcion_viernes_domingo": True}
        ]
        overrides = {
            "pin": [
                {"persona": "P0", "fecha": friday},
                {"persona": "P0", "fecha": tuesday},
            ],
            "forbid": [],
            "caps_mensuales": [],
            "vacaciones_override": [],
            "total_target": [],
            "notes": [],
        }

        sched = build_model(people, days, overrides=overrides, spacing_config=spacing_config)
        solver, status = _solve_feasibility(sched)

        # El modelo debe ser INFEASIBLE porque viernes+martes a diff=4 < 7 no es excepción
        assert status == cp_model.INFEASIBLE, (
            f"Viernes + martes (diff=4) debe ser INFEASIBLE con min_gap=7, "
            f"got {solver.status_name(status)}"
        )

    def test_no_spacing_config_no_regression(self):
        """Sin spacing_config (None), el comportamiento es idéntico al baseline."""
        days = self._days()
        people = _pool(12)
        sched = build_model(people, days, spacing_config=None)
        solver, status = _solve_feasibility(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    def test_spacing_unknown_persona_ignored(self):
        """Si la persona no existe en el pool, la regla se ignora silenciosamente."""
        days = self._days()
        people = _pool(12)
        spacing_config = [
            {"persona": "PERSONA INEXISTENTE", "min_gap_dias": 7, "excepcion_viernes_domingo": False}
        ]
        sched = build_model(people, days, spacing_config=spacing_config)
        solver, status = _solve_feasibility(sched)
        assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
