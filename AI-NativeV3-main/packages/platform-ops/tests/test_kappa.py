"""Tests del análisis inter-rater Kappa."""

from __future__ import annotations

import pytest
from platform_ops.kappa_analysis import (
    KappaRating,
    compute_cohen_kappa,
    format_report,
)


def _make(ratings: list[tuple[str, str]]) -> list[KappaRating]:
    return [
        KappaRating(episode_id=f"ep_{i}", rater_a=a, rater_b=b) for i, (a, b) in enumerate(ratings)
    ]


# ── Edge cases ────────────────────────────────────────────────────────


def test_sin_ratings_falla() -> None:
    with pytest.raises(ValueError, match="al menos"):
        compute_cohen_kappa([])


def test_categoria_invalida_falla() -> None:
    with pytest.raises(ValueError, match="Categoría inválida"):
        compute_cohen_kappa(
            [
                KappaRating(episode_id="x", rater_a="foo", rater_b="apropiacion_reflexiva"),
            ]
        )


# ── Casos clásicos ────────────────────────────────────────────────────


def test_acuerdo_perfecto_kappa_1() -> None:
    """Si ambos raters coinciden en TODO, kappa = 1.0."""
    ratings = _make(
        [
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
            ("apropiacion_superficial", "apropiacion_superficial"),
            ("delegacion_pasiva", "delegacion_pasiva"),
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
        ]
    )
    result = compute_cohen_kappa(ratings)
    assert result.kappa == 1.0
    assert result.interpretation == "casi perfecto"


def test_desacuerdo_total_kappa_negativo() -> None:
    """Si los raters nunca coinciden, kappa < 0 (peor que azar)."""
    ratings = _make(
        [
            ("apropiacion_reflexiva", "delegacion_pasiva"),
            ("delegacion_pasiva", "apropiacion_reflexiva"),
            ("apropiacion_reflexiva", "delegacion_pasiva"),
            ("delegacion_pasiva", "apropiacion_reflexiva"),
        ]
    )
    result = compute_cohen_kappa(ratings)
    assert result.kappa < 0


def test_acuerdo_azar_kappa_0() -> None:
    """Si ambos raters asignan aleatoriamente con misma distribución uniforme,
    kappa debe ser cercano a 0. Usamos un caso específico perfectamente
    construido para dar κ = 0 exacto."""
    # rater_a: 3 de cada categoría
    # rater_b: también 3 de cada categoría
    # Sin correlación entre raters → p_o = p_e
    ratings = _make(
        [
            # rater_a=reflexiva
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
            ("apropiacion_reflexiva", "apropiacion_superficial"),
            ("apropiacion_reflexiva", "delegacion_pasiva"),
            # rater_a=superficial
            ("apropiacion_superficial", "apropiacion_reflexiva"),
            ("apropiacion_superficial", "apropiacion_superficial"),
            ("apropiacion_superficial", "delegacion_pasiva"),
            # rater_a=delegacion
            ("delegacion_pasiva", "apropiacion_reflexiva"),
            ("delegacion_pasiva", "apropiacion_superficial"),
            ("delegacion_pasiva", "delegacion_pasiva"),
        ]
    )
    result = compute_cohen_kappa(ratings)
    # p_o = 3/9 = 0.333, p_e = (3/9)^2 * 3 = 0.333 → kappa = 0
    assert abs(result.kappa) < 0.001


# ── Escenarios realistas ──────────────────────────────────────────────


def test_acuerdo_sustancial_clasificador_vs_humano() -> None:
    """Escenario típico del piloto: el clasificador acierta en ~83% con
    marginales balanceadas (las 3 categorías equiprobables en rater_a), lo
    que mantiene el acuerdo esperado por azar bajo (p_e ≈ 1/3) y deja κ
    cómodamente en rango sustancial Landis-Koch (objetivo ADR-046 κ ≥ 0,70).

    Arithmetic (n = 30):
      diagonal = 9 + 8 + 8 = 25  →  p_o = 25/30 = 0.8333
      marg_a = (refl=10, sup=10, deleg=10);  marg_b = (refl=11, sup=10, deleg=9)
      p_e = (10/30)(11/30) + (10/30)(10/30) + (10/30)(9/30) = 1/3 = 0.3333
      κ = (0.8333 - 0.3333) / (1 - 0.3333) = 0.5 / 0.6667 = 0.75
    """
    ratings = _make(
        # 25 aciertos sobre 30, distribuidos en las 3 clases.
        [("apropiacion_reflexiva", "apropiacion_reflexiva")] * 9
        + [("apropiacion_superficial", "apropiacion_superficial")] * 8
        + [("delegacion_pasiva", "delegacion_pasiva")] * 8
        # 5 errores en ambas direcciones (no degenerado, sin sesgo sistemático).
        + [("apropiacion_reflexiva", "apropiacion_superficial")] * 1
        + [("apropiacion_superficial", "apropiacion_reflexiva")] * 1
        + [("apropiacion_superficial", "delegacion_pasiva")] * 1
        + [("delegacion_pasiva", "apropiacion_superficial")] * 1
        + [("delegacion_pasiva", "apropiacion_reflexiva")] * 1
    )
    result = compute_cohen_kappa(ratings)
    assert result.kappa > 0.70
    assert result.interpretation in ("sustancial", "casi perfecto")


def test_per_class_agreement_identifica_clase_problemática() -> None:
    """Cuando el modelo falla sistemáticamente en una clase, per_class_agreement
    lo muestra."""
    # El clasificador acierta siempre en reflexiva y superficial, pero
    # SIEMPRE llama "delegacion" a cosas que son "superficial" y viceversa
    ratings = _make(
        [("apropiacion_reflexiva", "apropiacion_reflexiva")] * 5
        # 4 episodios donde rater_b dice delegacion pero rater_a dice superficial
        + [("apropiacion_superficial", "delegacion_pasiva")] * 4
        # 4 episodios donde rater_b dice superficial pero rater_a dice delegacion
        + [("delegacion_pasiva", "apropiacion_superficial")] * 4
    )
    result = compute_cohen_kappa(ratings)
    # El kappa global es bajo
    assert result.kappa < 0.5
    # Reflexiva tiene acuerdo perfecto (1.0)
    assert result.per_class_agreement["apropiacion_reflexiva"] > 0.9
    # Superficial y delegacion tienen acuerdo pésimo
    assert result.per_class_agreement["apropiacion_superficial"] < 0.3
    assert result.per_class_agreement["delegacion_pasiva"] < 0.3


def test_matriz_de_confusion_precisa() -> None:
    ratings = _make(
        [
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
            ("apropiacion_reflexiva", "apropiacion_superficial"),
            ("apropiacion_superficial", "apropiacion_reflexiva"),
            ("delegacion_pasiva", "delegacion_pasiva"),
        ]
    )
    result = compute_cohen_kappa(ratings)
    cm = result.confusion_matrix
    assert cm["apropiacion_reflexiva"]["apropiacion_reflexiva"] == 1
    assert cm["apropiacion_reflexiva"]["apropiacion_superficial"] == 1
    assert cm["apropiacion_superficial"]["apropiacion_reflexiva"] == 1
    assert cm["delegacion_pasiva"]["delegacion_pasiva"] == 1


def test_reporte_legible_incluye_interpretacion() -> None:
    ratings = _make(
        [
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
            ("apropiacion_superficial", "apropiacion_superficial"),
        ]
    )
    result = compute_cohen_kappa(ratings)
    report = format_report(result)
    assert "κ =" in report
    assert "Acuerdo" in report
    assert "Matriz de confusión" in report


# ── Interpretación de Landis & Koch ───────────────────────────────────


def test_interpretacion_por_rango() -> None:
    from platform_ops.kappa_analysis import KappaResult

    test_cases = [
        (0.10, "pobre"),
        (0.30, "justo"),
        (0.50, "moderado"),
        (0.70, "sustancial"),
        (0.90, "casi perfecto"),
    ]
    for kappa, expected in test_cases:
        r = KappaResult(
            kappa=kappa,
            n_episodes=10,
            observed_agreement=0.0,
            expected_agreement=0.0,
        )
        assert r.interpretation == expected, (
            f"kappa={kappa} → esperaba {expected}, got {r.interpretation}"
        )


# ── Gwet's AC1 ────────────────────────────────────────────────────────


def test_ac1_acuerdo_perfecto_es_1() -> None:
    """Acuerdo perfecto → AC1 = 1.0 (igual que κ)."""
    ratings = _make(
        [
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
            ("apropiacion_superficial", "apropiacion_superficial"),
            ("delegacion_pasiva", "delegacion_pasiva"),
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
        ]
    )
    result = compute_cohen_kappa(ratings)
    assert result.kappa == 1.0
    assert result.ac1 == 1.0
    assert result.ac1_interpretation == "casi perfecto"


def test_ac1_categoria_unica_no_divide_por_cero() -> None:
    """q=1 (una sola categoría en juego): AC1 definido = 1.0 si todo coincide,
    sin ZeroDivisionError por (q-1)=0."""
    ratings = _make(
        [
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
        ]
    )
    result = compute_cohen_kappa(ratings)
    assert result.ac1 == 1.0


def test_ac1_worked_example_3x3() -> None:
    """Ejemplo trabajado a mano para fijar el cálculo de AC1.

    Confusión (filas=rater_a, cols=rater_b):
                     refl  sup  del
        reflexiva     8     1    0
        superficial   1     4    0
        delegacion    0     0    1
    N = 15, diagonal = 8+4+1 = 13 → p_o = 13/15.

    Marginales rater_a: refl=9, sup=5, del=1
    Marginales rater_b: refl=9, sup=5, del=1
    π_k = (a_k + b_k)/(2N):
        refl = 18/30 = 0.6
        sup  = 10/30 = 0.333333...
        del  =  2/30 = 0.066666...
    Σ π_k(1-π_k) = 0.6·0.4 + 0.33333·0.66667 + 0.06667·0.93333
                 = 0.24 + 0.2222222 + 0.0622222 = 0.5244444
    Pe_gwet = 0.5244444 / (q-1=2) = 0.2622222
    AC1 = (0.866667 - 0.262222) / (1 - 0.262222)
        = 0.604444 / 0.737778 = 0.819278...
    """
    # Categorías abreviadas para legibilidad
    refl, sup, dele = (
        "apropiacion_reflexiva",
        "apropiacion_superficial",
        "delegacion_pasiva",
    )
    ratings = _make(
        [(refl, refl)] * 8
        + [(refl, sup)] * 1
        + [(sup, refl)] * 1
        + [(sup, sup)] * 4
        + [(dele, dele)] * 1
    )
    result = compute_cohen_kappa(ratings)
    assert result.observed_agreement == round(13 / 15, 4)
    assert result.ac1 == pytest.approx(0.8193, abs=1e-4)


def test_paradoja_prevalencia_ac1_mayor_que_kappa() -> None:
    """Paradoja de Feinstein & Cicchetti: con una clase dominante, p_o es alto
    pero κ colapsa (sensible a la prevalencia). AC1 es robusto y queda
    notablemente por encima de κ — exactamente la defensa del paper §VII-A.

    18 de 20 coinciden en 'reflexiva' (clase dominante), 1 acuerdo en cada otra
    clase no hay; 2 desacuerdos cruzados.
    """
    refl, sup, dele = (
        "apropiacion_reflexiva",
        "apropiacion_superficial",
        "delegacion_pasiva",
    )
    ratings = _make(
        [(refl, refl)] * 18
        + [(sup, refl)] * 1  # rater_a dice superficial, b dice reflexiva
        + [(refl, dele)] * 1  # rater_a dice reflexiva, b dice delegacion
    )
    result = compute_cohen_kappa(ratings)
    # Acuerdo observado alto
    assert result.observed_agreement >= 0.85
    # κ deprimido por la prevalencia
    assert result.kappa < 0.40
    # AC1 robusto, claramente superior a κ
    assert result.ac1 > result.kappa + 0.30
    assert result.ac1 > 0.80


# ── IC 95% de Cohen's κ ───────────────────────────────────────────────


def test_kappa_ci_acuerdo_perfecto_es_degenerado() -> None:
    """Acuerdo perfecto: SE = 0 → IC = [1.0, 1.0]."""
    ratings = _make(
        [
            ("apropiacion_reflexiva", "apropiacion_reflexiva"),
            ("apropiacion_superficial", "apropiacion_superficial"),
            ("delegacion_pasiva", "delegacion_pasiva"),
        ]
    )
    result = compute_cohen_kappa(ratings)
    assert result.kappa_se == 0.0
    assert result.kappa_ci_95 == (1.0, 1.0)


def test_kappa_ci_envuelve_a_kappa_y_es_simetrico() -> None:
    """El IC 95% = κ ± 1.96·SE: contiene a κ y es simétrico alrededor de él."""
    ratings = _make(
        [("apropiacion_reflexiva", "apropiacion_reflexiva")] * 4
        + [("apropiacion_superficial", "apropiacion_superficial")] * 3
        + [("delegacion_pasiva", "delegacion_pasiva")] * 1
        + [("apropiacion_reflexiva", "apropiacion_superficial")] * 1
        + [("apropiacion_superficial", "delegacion_pasiva")] * 1
    )
    result = compute_cohen_kappa(ratings)
    low, high = result.kappa_ci_95
    assert low < result.kappa < high
    assert result.kappa_se > 0.0
    # Simetría: el centro del IC coincide con κ y el semiancho es 1.96·SE.
    # (Cada extremo se redondea a 4 decimales de forma independiente, por eso
    #  comparamos con tolerancia laxa contra la SE redondeada reportada.)
    center = (low + high) / 2
    half_width = (high - low) / 2
    assert center == pytest.approx(result.kappa, abs=1e-3)
    assert half_width == pytest.approx(1.96 * result.kappa_se, abs=1e-3)


def test_kappa_ci_se_positivo_en_caso_realista() -> None:
    """En un caso con desacuerdo real, la SE es estrictamente positiva."""
    refl, sup, dele = (
        "apropiacion_reflexiva",
        "apropiacion_superficial",
        "delegacion_pasiva",
    )
    ratings = _make(
        [(refl, refl)] * 8
        + [(refl, sup)] * 1
        + [(sup, refl)] * 1
        + [(sup, sup)] * 4
        + [(dele, dele)] * 1
    )
    result = compute_cohen_kappa(ratings)
    assert result.kappa_se > 0.0
    # Sanidad: IC dentro de un rango razonable y bien ordenado.
    assert result.kappa_ci_95[0] < result.kappa_ci_95[1]
