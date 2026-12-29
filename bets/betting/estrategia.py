"""Spec 008: cómo jugar cada promoción y cuánto deja. Lógica pura, sin IO.

Las probabilidades son estimaciones y van en `float`; el dinero, en `Decimal`.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace
from datetime import datetime, time
from decimal import Decimal
from functools import lru_cache

from betting import core
from betting.core import RESULTADOS, Ficha, normalizar
from betting.storage import ErrorDatos

_TOPE_CUOTA = Decimal("5")
_APERTURA_MIN, _APERTURA_MAX = Decimal("3"), Decimal("4")
_MAX_SIMPLES_APERTURA = 10
_MAX_RONDAS = 40
_MAX_APUESTAS_APERTURA = 400


@dataclass(frozen=True)
class Opciones:
    max_apuestas: int = 10
    min_hora: Decimal = Decimal("15")
    minutos: Decimal = Decimal("5")
    jugar: tuple[tuple[str, str], ...] = ()  # (casa, "cubrir" | "asegurar")


@dataclass(frozen=True)
class PromoFija:
    casa: str
    solo_saldo_real: bool = False
    hasta: datetime | None = None
    aviso: str | None = None


@dataclass(frozen=True)
class Estrategia:
    ficha: Ficha
    nombre: str
    pasos: tuple[str, ...]
    beneficio: Decimal  # medio, incluye la promo fija
    promo: Decimal  # parte del medio que aporta la promo fija
    peor: Decimal
    prob_sin_beneficio: float | None
    capital: Decimal
    apuestas: int
    avisos: tuple[str, ...] = ()
    alternativa: str | None = None
    propio: Decimal = Decimal(0)  # dinero puesto en la casa de la promoción
    inicio: datetime | None = None
    fin: datetime | None = None
    usos: frozenset = frozenset()  # (casa, partido) apostados en la casa de la promo


@dataclass
class ResultadoEstrategias:
    estrategias: list[Estrategia]
    sin_calcular: list[tuple[Ficha, str]]
    sin_beneficio: int


class SinEstrategia(Exception):
    """No se puede calcular la estrategia; el mensaje es el motivo."""


def construir_promo(dato: dict) -> PromoFija:
    casa = dato["casa"].strip()
    solo_real = dato.get("solo_saldo_real", False)
    aviso = dato.get("aviso")
    if not isinstance(solo_real, bool) or (aviso is not None and not isinstance(aviso, str)):
        raise ErrorDatos(f"La promoción fija de '{casa}' tiene un campo no válido.")
    hasta = core._parse_fecha(dato.get("hasta"), f"'hasta' de la promoción de '{casa}'")
    if hasta is not None and hasta.time() == time.min:
        hasta = datetime.combine(hasta.date(), time.max)
    return PromoFija(casa, solo_real, hasta.replace(tzinfo=None) if hasta else None, aviso)


# --- Probabilidades --------------------------------------------------------


def probabilidades(partido: dict) -> dict[str, float] | None:
    """Probabilidad de mercado: inversa de la mejor cuota, repartida a 1."""
    mejores, _ = core.mejores_de_partido(partido)
    if any(mejores[r] is None for r in RESULTADOS):
        return None
    inversas = {r: 1 / float(mejores[r].cuota) for r in RESULTADOS}
    total = sum(inversas.values())
    return {r: v / total for r, v in inversas.items()}


def _modelo_goles(local: float, visitante: float) -> tuple[float, float, float, float]:
    """(P local gana, P visitante gana, P local 2 arriba sin ganar, ídem visitante)."""
    def poisson(media: float) -> list[float]:
        valores = [math.exp(-media)]
        for k in range(1, 13):
            valores.append(valores[-1] * media / k)
        return valores

    p1 = p2 = w1 = w2 = 0.0
    for h, ph in enumerate(poisson(local)):
        for a, pa in enumerate(poisson(visitante)):
            q, n = ph * pa, h + a
            if h > a:
                p1 += q
            elif a > h:
                p2 += q
            # principio de reflexión sobre el orden de los goles
            if h <= a and a + 2 <= n:
                w1 += q * math.comb(n, a + 2) / math.comb(n, h)
            if a <= h and h + 2 <= n:
                w2 += q * math.comb(n, h + 2) / math.comb(n, a)
    return p1, p2, w1, w2


@lru_cache(maxsize=None)
def prob_ventaja_sin_ganar(p1: float, p2: float) -> tuple[float, float]:
    """Ajusta los goles esperados a P(1) y P(2) y devuelve las dos probabilidades."""
    medias, paso = (1.4, 1.2), 0.8

    def error(m):
        r = _modelo_goles(*m)
        return (r[0] - p1) ** 2 + (r[1] - p2) ** 2

    while paso > 1e-3:
        vecinos = [
            (medias[0] + i * paso, medias[1] + j * paso)
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
            if medias[0] + i * paso > 0.05 and medias[1] + j * paso > 0.05
        ]
        mejor = min(vecinos, key=error)
        if mejor == medias:
            paso /= 2
        medias = mejor
    r = _modelo_goles(*medias)
    return r[2], r[3]


def _d(valor: float) -> Decimal:
    return Decimal(repr(round(valor, 8)))


def _eur(valor: Decimal) -> str:
    return f"{valor:.2f} €"


# --- Contexto y apuestas ---------------------------------------------------


@dataclass(frozen=True)
class _Cobertura:
    resultado: str
    casa: str
    cuota: Decimal
    valor_promo: Decimal  # probabilidad de que la promo pague en esta apuesta


@dataclass(frozen=True)
class _Apuesta:
    """Una apuesta en la casa de la promoción y sus posibles coberturas."""

    partido: str
    fecha: datetime | None
    resultado: str
    casa: str
    cuota: Decimal
    prob: float
    promo_propia: Decimal
    solo_real: bool
    coberturas: tuple[_Cobertura, ...] | None

    @property
    def s(self) -> Decimal:
        return sum((1 / c.cuota for c in self.coberturas), Decimal(0))

    @property
    def rinde(self) -> Decimal:
        """Lo que deja, asegurado, cubrir 1 € de saldo real."""
        return self.cuota * (1 - self.s) - 1

    @property
    def rinde_freebet(self) -> Decimal:
        return (self.cuota - 1) * (1 - self.s)

    @property
    def promo_coberturas(self) -> Decimal:
        return sum((c.valor_promo for c in self.coberturas), Decimal(0))


def fecha_partido(partido: dict) -> datetime | None:
    fecha = core._parse_fecha(partido.get("fecha"), f"La fecha de '{partido['partido']}'")
    return fecha.replace(tzinfo=None) if fecha else None


class Contexto:
    def __init__(self, partidos: list[dict], promos: list[PromoFija], hoy: datetime):
        self.partidos = partidos
        self.hoy = hoy
        self.promos = {normalizar(p.casa): p for p in promos}

    def valor_promo(self, casa: str, resultado: str, fecha, probs) -> Decimal:
        promo = self.promos.get(normalizar(casa))
        if promo is None or resultado == "X" or probs is None:
            return Decimal(0)
        if promo.hasta is not None and (fecha or self.hoy) > promo.hasta:
            return Decimal(0)
        w = prob_ventaja_sin_ganar(round(probs["1"], 4), round(probs["2"], 4))
        return _d(w[0 if resultado == "1" else 1])

    def apuestas(self, casa: str) -> list[_Apuesta]:
        """Todas las apuestas posibles en `casa` en partidos aún por jugar."""
        clave = normalizar(casa)
        salida = []
        for partido in self.partidos:
            fecha = fecha_partido(partido)
            if fecha is not None and fecha < self.hoy:
                continue
            probs = probabilidades(partido)
            propia = core._entrada_de_casa(partido, clave)
            if probs is None or propia is None:
                continue
            for resultado in RESULTADOS:
                cuota = core._a_cuota_valida(propia.get(resultado))
                if cuota is None:
                    continue
                salida.append(_Apuesta(
                    partido["partido"], fecha, resultado, propia["casa"], cuota,
                    probs[resultado],
                    self.valor_promo(propia["casa"], resultado, fecha, probs),
                    getattr(self.promos.get(clave), "solo_saldo_real", False),
                    self._coberturas(partido, resultado, clave, fecha, probs),
                ))
        return salida

    def _coberturas(self, partido, resultado, clave_bono, fecha, probs):
        coberturas = []
        for otro in RESULTADOS:
            if otro == resultado:
                continue
            candidatas = []
            for entrada in partido["cuotas"]:
                cuota = core._a_cuota_valida(entrada.get(otro))
                if cuota is None or normalizar(entrada["casa"]) == clave_bono:
                    continue
                valor = self.valor_promo(entrada["casa"], otro, fecha, probs)
                candidatas.append(_Cobertura(otro, entrada["casa"], cuota, valor))
            if not candidatas:
                return None
            coberturas.append(max(candidatas, key=lambda c: c.valor_promo - 1 / c.cuota))
        return tuple(coberturas)


def _en_rango(a: _Apuesta, minima, maxima, limite) -> bool:
    if minima is not None and a.cuota < minima:
        return False
    if maxima is not None and a.cuota > maxima:
        return False
    return limite is None or a.fecha is None or a.fecha <= limite


def filtra(apuestas, minima, maxima, limite, cubiertas=False) -> list[_Apuesta]:
    return [
        a for a in apuestas
        if _en_rango(a, minima, maxima, limite) and (not cubiertas or a.coberturas)
    ]


def _tope(maxima):
    return _TOPE_CUOTA if maxima is None else min(maxima, _TOPE_CUOTA)


def texto_apuesta(a: _Apuesta, verbo: str, importe: Decimal, saldo: str) -> str:
    fecha = f" ({a.fecha:%d/%m})" if a.fecha else ""
    return (f"{verbo} {_eur(importe)} de {saldo} al '{a.resultado}' de "
            f"{a.partido}{fecha} en {a.casa} @{a.cuota:.2f}")


def textos_cobertura(a: _Apuesta, retorno: Decimal) -> list[str]:
    return [
        f"Cubrir '{c.resultado}': {_eur(retorno / c.cuota)} en {c.casa} @{c.cuota:.2f}"
        for c in a.coberturas
    ]


def _avisos_fecha(apuestas) -> list[str]:
    if any(a.fecha is None for a in apuestas):
        return ["Hay partidos sin fecha: comprueba que se juegan dentro del plazo."]
    return []


def _aparcar(f: Ficha, apuestas, saldo: Decimal):
    """Apuesta cubierta para gastar el saldo real fuera del plazo (RF-14).

    Devuelve (asegurado, promo, capital, pasos, avisos, apuestas usadas).
    """
    cero = Decimal(0)
    if f.cobertura == "prohibida":
        return cero, cero, cero, [], [
            "No se puede cubrir: el saldo real se juega primero y su coste no está incluido."
        ], []
    lejanas = [
        a for a in apuestas
        if a.coberturas and f.fecha_limite and a.fecha and a.fecha > f.fecha_limite
    ]
    if not lejanas:
        return cero, cero, cero, [], [
            "No hay partido posterior al plazo para aparcar el saldo real: coste no incluido."
        ], []
    lejanas.sort(key=lambda x: x.rinde + x.cuota * (x.promo_propia + x.promo_coberturas), reverse=True)
    por_partido: dict[str, _Apuesta] = {}
    for a in lejanas:
        por_partido.setdefault(a.partido, a)
    distintas = list(por_partido.values())

    # solo algunas casas limitan también la apuesta con saldo real (RF-34)
    limite = f.apuesta_maxima_rollover if f.limite_en_saldo_real else None
    partes = [saldo]
    if limite and saldo > limite:
        enteras, resto = divmod(saldo, limite)
        partes = [limite] * int(enteras) + ([resto] if resto else [])

    asegurado = promo = capital = cero
    pasos, usadas = [], []
    for i, importe in enumerate(partes):
        a = distintas[i % len(distintas)]
        pasos.append(texto_apuesta(a, "Aparcar: apostar", importe, "saldo real"))
        pasos += textos_cobertura(a, importe * a.cuota)
        asegurado += importe * a.rinde
        promo += importe * a.cuota * (a.promo_propia + a.promo_coberturas)
        capital += importe * a.cuota * a.s
        usadas.append(a)
    avisos = []
    if len(partes) > len(distintas):
        avisos.append("Faltan partidos distintos para aparcar: busca más antes de repetir.")
    return asegurado, promo, capital, pasos, avisos, usadas


def _calendario(f: Ficha, usadas, futuras=False, desde_ya=False) -> dict:
    """Fechas y partidos que ocupa una estrategia."""
    fechas = [a.fecha for a in usadas if a.fecha]
    fin = max(fechas, default=f.fecha_limite)
    if futuras and f.fecha_limite:
        fin = max(f.fecha_limite, fin or f.fecha_limite)
    return {
        "inicio": None if desde_ya else min(fechas, default=None),
        "fin": fin,
        "usos": frozenset((normalizar(f.casa), a.partido) for a in usadas),
    }


def importe_previo(f: Ficha) -> Decimal:
    """Lo que hay que apostar para conseguir una freebet (0 si nada)."""
    q = f.apuesta_minima or Decimal(0)
    if f.porcentaje is not None and f.importe is not None:
        q = max(q, f.importe * 100 / f.porcentaje)
    return q


# --- Freebet ---------------------------------------------------------------


def _freebet(f: Ficha, apuestas: list[_Apuesta]) -> Estrategia:
    if f.importe is None:
        raise SinEstrategia("Falta el importe de la freebet.")
    previa = f.apuesta_minima is not None or f.porcentaje is not None
    q = importe_previo(f)
    avisos = []
    if f.requiere_dinero and not q:
        avisos.append("No se sabe cuánto hay que apostar o depositar para conseguirla.")

    cubre = f.cobertura != "prohibida"
    if previa:
        activan = filtra(apuestas, f.cuota_minima, f.cuota_maxima, f.fecha_limite, cubre)
        gratis = filtra(apuestas, f.cuota_minima_freebet, _TOPE_CUOTA, f.fecha_limite, cubre)
    else:
        activan = []
        minima = f.cuota_minima_freebet or f.cuota_minima
        gratis = filtra(apuestas, minima, _tope(f.cuota_maxima), f.fecha_limite, cubre)
    if not gratis or (q and not activan):
        raise SinEstrategia(f"Ninguna cuota de {f.casa} sirve dentro de las condiciones.")

    pasos: list[str] = []
    F = f.importe
    a = None
    if q:
        # RF-33: la freebet llega al resolverse la apuesta que la activa
        if cubre:
            a = max(activan, key=lambda x: x.rinde + x.cuota * (x.promo_propia + x.promo_coberturas))
        else:
            a = max(activan, key=lambda x: x.prob * float(x.cuota))
        posteriores = [
            g for g in gratis
            if g.partido != a.partido and (g.fecha is None or a.fecha is None or g.fecha > a.fecha)
        ]
        if posteriores:
            gratis = posteriores
        else:
            avisos.append(
                "Falta un partido posterior para la freebet: se suponen las mismas condiciones."
            )
    if cubre:
        g = max(gratis, key=lambda a: a.rinde_freebet + (a.cuota - 1) * a.promo_coberturas)
        asegurado = F * g.rinde_freebet
        promo = F * (g.cuota - 1) * g.promo_coberturas
        if not g.solo_real:
            promo += F * (g.cuota - 1) * g.promo_propia
        capital = F * (g.cuota - 1) * g.s
        usadas = [g]
        if a:
            asegurado += q * a.rinde
            promo += q * a.cuota * (a.promo_propia + a.promo_coberturas)
            capital += q * a.cuota * a.s
            pasos.append(texto_apuesta(a, "Apostar", q, "saldo real"))
            pasos += textos_cobertura(a, q * a.cuota)
            usadas.append(a)
        pasos.append(texto_apuesta(g, "Apostar", F, "freebet"))
        pasos += textos_cobertura(g, F * (g.cuota - 1))
        nombre, medio, peor = "freebet cubierta", asegurado + promo, asegurado
        sin_beneficio = 0.0 if asegurado > 0 else 1.0
    else:
        g = max(gratis, key=lambda a: a.prob * float(a.cuota - 1))
        medio = F * _d(g.prob) * (g.cuota - 1)
        promo, capital, peor = Decimal(0), Decimal(0), Decimal(0)
        usadas = [g]
        resultados_previa = [(1.0, Decimal(0))]
        if a:
            medio += q * (_d(a.prob) * a.cuota - 1)
            peor = -q
            pasos.append(texto_apuesta(a, "Apostar", q, "saldo real"))
            usadas.append(a)
            resultados_previa = [(a.prob, q * (a.cuota - 1)), (1 - a.prob, -q)]
        pasos.append(texto_apuesta(g, "Apostar", F, "freebet"))
        nombre = "freebet sin cubrir"
        sin_beneficio = sum(
            pa * pg
            for pa, ganancia in resultados_previa
            for pg, extra in ((g.prob, F * (g.cuota - 1)), (1 - g.prob, Decimal(0)))
            if ganancia + extra <= 0
        )
    return Estrategia(
        f, nombre, tuple(pasos), medio, promo, peor, sin_beneficio, capital,
        len(usadas), tuple(avisos + _avisos_fecha(usadas)),
        propio=q, **_calendario(f, usadas),
    )


# --- Depósitos -------------------------------------------------------------


@dataclass(frozen=True)
class _Bono:
    bono: Decimal
    deposito: Decimal
    total: Decimal
    tope: Decimal | None  # máximo retirable en euros

    def retirable(self, saldo: Decimal) -> Decimal:
        return saldo if self.tope is None else min(saldo, self.tope)


def datos_bono(f: Ficha) -> _Bono:
    faltan = [n for n, v in (("importe", f.importe), ("porcentaje", f.porcentaje),
                             ("rollover", f.rollover)) if v is None]
    if f.rollover and f.rollover_base is None:
        faltan.append("base del rollover")
    if faltan:
        raise SinEstrategia("Faltan datos: " + ", ".join(faltan) + ".")
    deposito = f.importe * 100 / f.porcentaje
    base = f.importe + (deposito if f.rollover_base == "deposito_y_bono" else 0)
    tope = None if f.conversion_maxima is None else f.conversion_maxima * f.importe
    return _Bono(f.importe, deposito, f.rollover * base, tope)


def _tope_bajo(f: Ficha, apuestas) -> Estrategia:
    b = datos_bono(f)
    validas = filtra(apuestas, f.cuota_minima, f.cuota_maxima, f.fecha_limite)
    if not validas:
        raise SinEstrategia(f"Ninguna cuota de {f.casa} sirve dentro de las condiciones.")
    a = min(validas, key=lambda x: (x.cuota, -x.prob))
    limite = f.apuesta_maxima_rollover
    n = math.ceil(b.total / limite) if limite else 10
    margen = max(Decimal(0), 1 - _d(a.prob) * a.cuota)
    saldo = max(Decimal(0), b.bono - b.total * margen)
    aparcado, promo, capital, pasos, avisos, aparcada = _aparcar(f, apuestas, b.deposito)
    pasos.append(
        f"Repartir el rollover ({_eur(b.total)}) en {n} apuestas de {_eur(b.total / n)} "
        f"a cuota baja, p. ej. al '{a.resultado}' de {a.partido} en {a.casa} @{a.cuota:.2f}"
    )
    avisos.append("Estimación aproximada: saldo que queda tras perder el margen en el rollover.")
    return Estrategia(
        f, "tope bajo", tuple(pasos), b.retirable(saldo) + aparcado + promo, promo,
        aparcado, None, capital, n + len(aparcada), tuple(avisos),
        propio=b.deposito, **_calendario(f, [a, *aparcada], futuras=True, desde_ya=True),
    )


def _fuerte(f: Ficha, apuestas) -> Estrategia:
    b = datos_bono(f)
    if f.cobertura == "prohibida":
        raise SinEstrategia("La casa prohíbe cubrir y no hay otra estrategia sin límite por apuesta.")
    validas = filtra(apuestas, f.cuota_minima, _tope(f.cuota_maxima), f.fecha_limite, True)
    mejor = None
    for a in validas:
        calculo = _rondas(b, a)
        # RF-32: manda el mejor peor caso y después el menor capital
        if calculo and (mejor is None or (calculo[2], -calculo[4]) > (mejor[1][2], -mejor[1][4])):
            mejor = (a, calculo)
    if mejor is None:
        raise SinEstrategia(f"Ninguna cuota de {f.casa} sirve dentro de las condiciones.")
    a, (medio, promo, peor, sin_beneficio, capital, rondas) = mejor
    saldo = b.deposito + b.bono
    pasos = [texto_apuesta(a, "Apostar", saldo, "depósito y bono")] + textos_cobertura(a, saldo * a.cuota)
    avisos = _avisos_fecha([a])
    if rondas > 1:
        pasos.append(
            f"Si gana, repetir con todo el saldo, cubierto, hasta {rondas} apuestas en total; "
            "si pierde, se termina y el dinero está en las otras casas."
        )
        avisos.append("Las apuestas futuras suponen las mismas condiciones que la primera.")
    return Estrategia(
        f, "fuerte y cubierta", tuple(pasos), medio, promo, peor, sin_beneficio,
        capital, rondas, tuple(avisos),
        propio=b.deposito, **_calendario(f, [a], futuras=rondas > 1),
    )


def _rondas(b: _Bono, a: _Apuesta):
    """Recorre las rondas de todo el saldo cubierto.

    Devuelve (medio, promo, peor, prob_sin_beneficio, capital, rondas) o `None`.
    """
    saldo, apostado, cubierto = b.deposito + b.bono, Decimal(0), Decimal(0)
    p = _d(a.prob)
    llega = Decimal(1)  # probabilidad de llegar a la ronda
    medio = promo = Decimal(0)
    resultados: list[tuple[Decimal, Decimal]] = []
    rondas = 0
    while rondas == 0 or apostado < b.total:
        rondas += 1
        if rondas > _MAX_RONDAS:
            return None
        retorno = saldo * a.cuota
        apostado += saldo
        cubierto += retorno * a.s
        promo += llega * retorno * a.promo_coberturas
        if not a.solo_real:
            promo += llega * retorno * a.promo_propia
        # si pierde aquí, el retorno está fuera, en las casas de las coberturas
        resultados.append((llega * (1 - p), retorno - b.deposito - cubierto))
        llega *= p
        saldo = retorno
    # aquí el depósito va junto al bono: el tope limita lo que sale del bono
    retira = saldo if b.tope is None else min(saldo, b.deposito + b.tope)
    resultados.append((llega, retira - b.deposito - cubierto))
    medio = sum((prob * v for prob, v in resultados), Decimal(0)) + promo
    peor = min(v for _, v in resultados)
    sin_beneficio = float(sum((prob for prob, v in resultados if v <= 0), Decimal(0)))
    return medio, promo, peor, sin_beneficio, cubierto, rondas


def _limite_cubierto(f: Ficha, apuestas, opciones: Opciones) -> tuple[Estrategia, Decimal]:
    b = datos_bono(f)
    limite = f.apuesta_maxima_rollover
    validas = filtra(apuestas, f.cuota_minima, _tope(f.cuota_maxima), f.fecha_limite, True)
    if not validas:
        raise SinEstrategia(f"Ninguna cuota de {f.casa} sirve dentro de las condiciones.")
    a = max(validas, key=lambda x: x.rinde + x.cuota * x.promo_coberturas)
    n = math.ceil(b.total / limite)
    aparcado, promo_aparcar, capital_aparcar, pasos, avisos, aparcada = _aparcar(f, apuestas, b.deposito)
    asegurado = b.retirable(max(Decimal(0), b.bono + b.total * a.rinde)) + aparcado
    promo = promo_aparcar + b.total * a.cuota * a.promo_coberturas
    pasos.append(texto_apuesta(a, f"{n} apuestas; la primera:", limite, "bono"))
    pasos += textos_cobertura(a, limite * a.cuota)
    avisos += _avisos_fecha([a])
    avisos.append("Las apuestas futuras suponen las mismas condiciones que la primera.")
    total_apuestas = n + len(aparcada)
    medio = asegurado + promo
    horas = total_apuestas * opciones.minutos / 60
    estrategia = Estrategia(
        f, "límite cubierto", tuple(pasos), medio, promo, asegurado,
        0.0 if asegurado > 0 else 1.0, n * limite * a.cuota * a.s + capital_aparcar,
        total_apuestas, tuple(avisos),
        propio=b.deposito, **_calendario(f, [a, *aparcada], futuras=True, desde_ya=True),
    )
    return estrategia, medio / horas


def _en_partidos_distintos(
    f: Ficha, apuestas, opciones: Opciones
) -> tuple[Estrategia, Decimal]:
    """Límite cubierto con un partido distinto por apuesta (RF-36 a RF-38).

    Elige cuánto depositar: cada apuesta de más tiene que dejar al menos lo que
    vale su tiempo.
    """
    cero = Decimal(0)
    b = datos_bono(f)
    limite = f.apuesta_maxima_rollover
    validas = filtra(apuestas, f.cuota_minima, _tope(f.cuota_maxima), f.fecha_limite, True)
    if not validas:
        raise SinEstrategia(f"Ninguna cuota de {f.casa} sirve dentro de las condiciones.")

    def valor(a):
        return a.rinde + a.cuota * a.promo_coberturas

    por_partido: dict[str, _Apuesta] = {}
    for a in sorted(validas, key=valor, reverse=True):
        por_partido.setdefault(a.partido, a)
    mejores = list(por_partido.values())

    factor = b.total / b.deposito  # euros a apostar por cada euro depositado
    maximo = min(len(mejores), math.ceil(b.total / limite))
    coste_hora = opciones.min_hora * opciones.minutos / 60
    elegido = None
    for n in range(1, maximo + 1):
        deposito = min(b.deposito, Decimal(int(n * limite / factor)))
        if deposito <= 0:
            continue
        bono = deposito * f.porcentaje / 100
        usadas = sorted(mejores[:n], key=lambda a: a.fecha or datetime.max)
        falta, real = deposito * factor, deposito
        apuestas_n, asegurado, promo = [], bono, Decimal(0)
        aparte = (cero, cero, cero, [], [], [])
        if f.rollover_base == "bono":
            # el saldo real no avanza el rollover: se aparca aparte (RF-14)
            aparte = _aparcar(f, apuestas, deposito)
            real = cero
            asegurado += aparte[0]
            promo += aparte[1]
        for a in usadas:
            importe = min(limite, falta)
            if importe <= 0:
                break
            falta -= importe
            propio = min(real, importe)  # la casa gasta primero el saldo real
            real -= propio
            con_promo_propia = propio if a.solo_real else importe
            asegurado += importe * a.rinde
            promo += a.cuota * (importe * a.promo_coberturas + con_promo_propia * a.promo_propia)
            apuestas_n.append((a, importe, propio))
        tope = None if f.conversion_maxima is None else f.conversion_maxima * bono
        if tope is not None:
            asegurado = min(asegurado, tope)
        neto = asegurado + promo - coste_hora * (len(apuestas_n) + len(aparte[5]))
        if elegido is None or neto > elegido[0]:
            elegido = (neto, deposito, bono, tope, apuestas_n, asegurado, promo, aparte)
    if elegido is None:
        raise SinEstrategia("El límite por apuesta no permite repartir el rollover.")
    _, deposito, bono, tope, apuestas_n, asegurado, promo, aparte = elegido
    _, _, capital_aparcar, pasos_aparcar, avisos_aparcar, aparcada = aparte

    pasos = [f"Depositar {_eur(deposito)}: {_eur(bono)} de bono.", *pasos_aparcar]
    por_dia: dict = {}
    for a, importe, propio in apuestas_n:
        saldo = "saldo real" if propio == importe else "bono" if not propio else "saldo real y bono"
        pasos.append(texto_apuesta(a, "Apostar", importe, saldo))
        pasos += textos_cobertura(a, importe * a.cuota)
        dia = a.fecha.date() if a.fecha else None
        cubierto, en_casa = por_dia.get(dia, (Decimal(0), Decimal(0)))
        por_dia[dia] = (cubierto + importe * a.cuota * a.s, en_casa + importe)

    avisos = avisos_aparcar + _avisos_fecha([a for a, _, _ in apuestas_n])
    if deposito < b.deposito:
        avisos.append(
            f"Depositar más (hasta {_eur(b.deposito)}) no compensa con estos partidos: "
            "añade cuotas de otras ligas."
        )
    if any(en_casa > deposito + bono for _, en_casa in por_dia.values()):
        avisos.append("Hay días con más apuestas que saldo en la casa: espera a que se resuelvan.")
    if tope is not None:
        avisos.append(
            f"Del bono se retiran como mucho {_eur(tope)}: si ganando pasas de ahí, cubre solo "
            "la diferencia. El beneficio y el peor caso suponen que no pasas."
        )
    # el dinero de las coberturas vuelve cada día: cuenta el día que más pide
    capital = max(cubierto for cubierto, _ in por_dia.values()) + capital_aparcar
    medio = asegurado + promo
    n = len(apuestas_n) + len(aparcada)
    estrategia = Estrategia(
        f, "límite cubierto", tuple(pasos), medio, promo, asegurado,
        0.0 if asegurado > 0 else 1.0, capital, n, tuple(avisos),
        propio=deposito,
        **_calendario(f, [a for a, _, _ in apuestas_n] + aparcada, futuras=bool(aparcada),
                      desde_ya=bool(aparcada)),
    )
    return estrategia, medio / (n * opciones.minutos / 60)


def _apertura(f: Ficha, apuestas) -> Estrategia:
    b = datos_bono(f)
    limite = f.apuesta_maxima_rollover
    validas = filtra(apuestas, f.cuota_minima, f.cuota_maxima, f.fecha_limite)
    altas = sorted(
        (a for a in validas if _APERTURA_MIN <= a.cuota <= _APERTURA_MAX),
        key=lambda a: a.prob * float(a.cuota), reverse=True,
    )
    if not altas:
        raise SinEstrategia(f"Ninguna cuota de {f.casa} entre 3 y 4 para abrir.")
    por_partido: dict[str, _Apuesta] = {}
    for a in altas:
        por_partido.setdefault(a.partido, a)
    distintas = list(por_partido.values())

    n = min(_MAX_SIMPLES_APERTURA, max(1, int(b.bono // limite)))
    importe = min(limite, b.bono)
    simples = [distintas[i % len(distintas)] for i in range(n)]
    sigue = min(validas, key=lambda x: (x.cuota, -x.prob))
    resto = max(Decimal(0), b.total - n * importe)
    if resto / limite > _MAX_APUESTAS_APERTURA:
        raise SinEstrategia("El rollover necesita demasiadas apuestas para calcularlo.")

    aparcado, promo, capital, pasos, avisos, aparcada = _aparcar(f, apuestas, b.deposito)
    coste = float(-(aparcado + promo))
    tope = math.inf if b.tope is None else float(b.tope)
    esperado, sin_beneficio = _jugar_resto(
        simples, float(importe), float(b.bono), float(resto), float(limite),
        float(sigue.cuota), sigue.prob, tope, coste,
    )
    pasos.insert(0, f"Depositar {_eur(b.deposito)}: {_eur(b.bono)} de bono.")
    pasos += [texto_apuesta(a, "Abrir: apostar", importe, "bono") for a in simples]
    pasos.append("Si fallan todas, se abandona el bono.")
    if resto:
        pasos.append(
            f"Si sale alguna, apostar de {_eur(limite)} en {_eur(limite)} sin cubrir a la cuota "
            f"mínima admitida (ahora @{sigue.cuota:.2f}) hasta completar {_eur(b.total)}."
        )
    if len(distintas) < n:
        avisos.append("Faltan partidos distintos para abrir: busca más antes de repetir.")
    avisos += _avisos_fecha(simples)
    avisos.append("Las apuestas futuras suponen las mismas condiciones.")
    medio = _d(esperado) + aparcado + promo
    return Estrategia(
        f, "apertura", tuple(pasos), medio, promo, aparcado, sin_beneficio, capital,
        n + math.ceil(resto / limite) + len(aparcada), tuple(avisos),
        propio=b.deposito,
        **_calendario(f, [*simples, *aparcada], futuras=bool(resto), desde_ya=True),
    )


def _jugar_resto(simples, importe, bono, resto, limite, cuota, prob, tope, coste):
    """Árbol de las simples iniciales y, después, programación dinámica del resto.

    Devuelve (dinero retirable medio, probabilidad de no cubrir el coste).
    """
    memo: dict[tuple[float, float], tuple[float, float]] = {}

    def seguir(saldo: float, falta: float) -> tuple[float, float]:
        if falta <= 0.005 or saldo < 0.5:
            retira = min(saldo, tope) if falta <= 0.005 else 0.0
            return retira, 1.0 if retira <= coste else 0.0
        clave = (round(saldo, 1), round(falta, 1))
        if clave not in memo:
            apuesta = min(limite, saldo)
            gana = seguir(saldo + apuesta * (cuota - 1), falta - apuesta)
            pierde = seguir(saldo - apuesta, falta - apuesta)
            memo[clave] = tuple(prob * g + (1 - prob) * p for g, p in zip(gana, pierde))
        return memo[clave]

    esperado = sin_beneficio = 0.0
    for salidas in itertools.product((True, False), repeat=len(simples)):
        peso, saldo = 1.0, bono - importe * len(simples)
        for gana, a in zip(salidas, simples):
            peso *= a.prob if gana else 1 - a.prob
            if gana:
                saldo += importe * float(a.cuota)
        if any(salidas):
            retira, nada = seguir(saldo, resto)
        else:
            retira, nada = 0.0, 1.0
        esperado += peso * retira
        sin_beneficio += peso * nada
    return esperado, sin_beneficio


class PorElegir(SinEstrategia):
    """Hay dos formas de jugarlo y decide el usuario (RF-39)."""

    def __init__(self, f: Ficha, formas: tuple):
        self.formas = formas
        resumen = " | ".join(
            f"{modo}: medio {_eur(e.beneficio)}, depositas {_eur(e.propio)}, {e.apuestas} apuestas"
            for modo, e in formas
        )
        super().__init__(f"Elige con --jugar {f.casa}=cubrir o {f.casa}=asegurar. {resumen}")


def _a_elegir(f: Ficha, apuestas, opciones: Opciones) -> Estrategia:
    cubrir = _limite_cubierto if f.permite_repetir else _en_partidos_distintos
    cubierta, _ = cubrir(f, apuestas, opciones)
    try:
        abierta = _apertura(f, apuestas)
    except SinEstrategia:
        return cubierta
    modo = dict(opciones.jugar).get(normalizar(f.casa))
    if not any(p.startswith("Aparcar") for p in abierta.pasos):
        falta = ("No se puede asegurar el depósito: faltan cuotas de partidos posteriores "
                 "al plazo.")
        if modo == "asegurar":
            raise SinEstrategia(falta)
        return replace(cubierta, avisos=cubierta.avisos + (falta,))
    formas = {"cubrir": cubierta, "asegurar": abierta}
    if modo:
        return formas[modo]
    raise PorElegir(f, tuple(formas.items()))


def _deposito(f: Ficha, apuestas, opciones: Opciones) -> Estrategia:
    if f.conversion_maxima is not None and f.conversion_maxima <= 1:
        return _tope_bajo(f, apuestas)
    if f.sin_limite_apuesta:
        return _fuerte(f, apuestas)
    if f.apuesta_maxima_rollover is None:
        raise SinEstrategia("No se sabe si hay límite por apuesta: cambia la forma de jugarlo.")

    b = datos_bono(f)
    apuestas_rollover = math.ceil(b.total / f.apuesta_maxima_rollover)
    if f.cubrir_por_horas and f.cobertura != "prohibida":
        return _a_elegir(f, apuestas, opciones)
    if apuestas_rollover > opciones.max_apuestas or f.cobertura == "prohibida":
        return _apertura(f, apuestas)

    # repetir la misma apuesta solo si consta que cuenta para el rollover
    cubrir = _limite_cubierto if f.permite_repetir else _en_partidos_distintos
    cubierta, por_hora = cubrir(f, apuestas, opciones)
    try:
        abierta = _apertura(f, apuestas)
    except SinEstrategia:
        return cubierta
    elegida, otra = (cubierta, abierta) if por_hora >= opciones.min_hora else (abierta, cubierta)
    alternativa = (
        f"{otra.nombre}: medio {_eur(otra.beneficio)}, peor {_eur(otra.peor)}, "
        f"{otra.apuestas} apuestas, capital {_eur(otra.capital)}"
        f" (cubriendo salen {_eur(por_hora)} por hora)"
    )
    return replace(elegida, alternativa=alternativa)


# --- Selección -------------------------------------------------------------


def sin_repetidas(fichas: list[Ficha]) -> list[Ficha]:
    """La misma oferta recibida en varias direcciones cuenta una vez (RF-2)."""
    unicas = {}
    for f in fichas:
        unicas.setdefault(replace(f, casa=normalizar(f.casa), recibido_en=""), f)
    return list(unicas.values())


def jugar(f: Ficha, apuestas, opciones: Opciones) -> Estrategia:
    if f.tipo == "freebet":
        return _freebet(f, apuestas)
    if f.tipo == "deposito":
        return _deposito(f, apuestas, opciones)
    raise SinEstrategia(f"No hay estrategia para el tipo '{f.tipo}'.")


def calcular(
    fichas: list[Ficha],
    partidos: list[dict],
    promos: list[PromoFija],
    hoy: datetime,
    opciones: Opciones = Opciones(),
) -> ResultadoEstrategias:
    """Estrategia de cada ficha `vale`, ordenadas por beneficio medio."""
    core.verificar_duplicados(partidos)
    contexto = Contexto(partidos, promos, hoy)

    estrategias, sin_calcular, sin_beneficio = [], [], 0
    for f in sin_repetidas(fichas):
        if core.veredicto_ficha(f, hoy).estado != "vale":
            continue
        try:
            e = jugar(f, contexto.apuestas(f.casa), opciones)
        except PorElegir as eleccion:
            for modo, forma in eleccion.formas:
                aviso = f"Para incluirla en el plan: --jugar {f.casa}={modo}"
                estrategias.append(replace(
                    forma, avisos=forma.avisos + (aviso,) + avisos_generales(forma, contexto)))
            continue
        except SinEstrategia as motivo:
            sin_calcular.append((f, str(motivo)))
            continue
        if e.beneficio <= 0:
            sin_beneficio += 1
            continue
        estrategias.append(replace(e, avisos=e.avisos + avisos_generales(e, contexto)))

    estrategias.sort(key=lambda e: (-e.beneficio, e.capital))
    return ResultadoEstrategias(estrategias, sin_calcular, sin_beneficio)


def avisos_generales(e: Estrategia, contexto: Contexto) -> tuple[str, ...]:
    avisos = []
    cubre = any(p.startswith("Cubrir") for p in e.pasos)
    if cubre and e.ficha.cobertura is None:
        avisos.append("No se sabe si la casa permite cubrir: mira sus condiciones.")
    if e.ficha.restricciones:
        avisos.append(f"Restricciones que la propuesta no comprueba: {e.ficha.restricciones}")
    if e.promo:
        for clave, promo in contexto.promos.items():
            if promo.aviso and any(f" en {clave} " in f"{p.casefold()} " for p in e.pasos):
                avisos.append(f"{promo.casa}: {promo.aviso}")
    return tuple(avisos)
