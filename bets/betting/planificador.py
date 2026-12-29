"""Spec 009: qué promociones hacer, en qué orden y con cuánto dinero. Sin IO."""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal

from betting import core, estrategia
from betting.core import RESULTADOS, Ficha, normalizar

CAPITAL_POR_DEFECTO = Decimal("1000")


@dataclass(frozen=True)
class Accion:
    """Una promoción jugada sola o varias cruzadas."""

    nombre: str
    fichas: tuple[Ficha, ...]
    pasos: tuple[str, ...]
    beneficio: Decimal
    peor: Decimal
    capital: Decimal  # dinero propio ocupado: en la casa de la promo y en coberturas
    inicio: date
    libre: date  # día en que el dinero vuelve a estar disponible
    usos: frozenset
    avisos: tuple[str, ...] = ()

    @property
    def posiciones(self) -> frozenset:
        """(casa, partido, resultado) de todo lo que se apuesta, leído de los pasos."""
        partido, salida = None, set()
        for paso in self.pasos:
            apuesta = re.search(r"al '(.)' de (.+?)(?: \(\d\d/\d\d\))? en (.+) @", paso)
            cobertura = re.match(r"Cubrir '(.)': .* en (.+) @", paso)
            if apuesta:
                resultado, partido, casa = apuesta.groups()
            elif cobertura:
                resultado, casa = cobertura.groups()
            else:
                continue
            salida.add((normalizar(casa), partido, resultado))
        return frozenset(salida)


def _por_casa(posiciones) -> dict:
    grupos: dict = {}
    for casa, partido, resultado in posiciones:
        grupos.setdefault((casa, partido), set()).add(resultado)
    return grupos


def _chocan(a: Accion, b: Accion) -> bool:
    """Juntas pondrían a una casa en los tres resultados de un partido."""
    return any(len(r) == 3 for r in _por_casa(a.posiciones | b.posiciones).values())


@dataclass
class Plan:
    capital: Decimal
    acciones: list[Accion]
    fuera: list[tuple[Ficha, str]]
    beneficio: Decimal
    peor: Decimal
    ocupacion: list[tuple[date, Decimal]]

    @property
    def capital_maximo(self) -> Decimal:
        return max((v for _, v in self.ocupacion), default=Decimal(0))


def _fechas(inicio: datetime | None, fin: datetime | None, hoy: datetime) -> tuple[date, date]:
    primero = (inicio or hoy).date()
    ultimo = (fin or hoy + timedelta(days=30)).date()
    return primero, max(primero, ultimo) + timedelta(days=1)


def _sueltas(fichas, contexto, opciones, hoy):
    """Cada promoción por separado; dos de una casa no comparten partido."""
    acciones, motivos = {}, {}
    ocupados: dict[str, set[str]] = {}
    orden = sorted(range(len(fichas)), key=lambda i: -(fichas[i].importe or 0))
    for i in orden:
        f = fichas[i]
        casa = normalizar(f.casa)
        apuestas = [a for a in contexto.apuestas(f.casa) if a.partido not in ocupados.get(casa, set())]
        try:
            e = estrategia.jugar(f, apuestas, opciones)
        except estrategia.SinEstrategia as motivo:
            motivos[i] = str(motivo)
            continue
        if e.beneficio <= 0:
            motivos[i] = "Sin beneficio esperado."
            continue
        ocupados.setdefault(casa, set()).update(partido for _, partido in e.usos)
        inicio, libre = _fechas(e.inicio, e.fin, hoy)
        avisos = e.avisos + estrategia.avisos_generales(e, contexto)
        acciones[i] = Accion(
            e.nombre, (f,), e.pasos, e.beneficio, e.peor, e.propio + e.capital,
            inicio, libre, e.usos, avisos,
        )
    return acciones, motivos


def _activacion(f: Ficha, apuestas, antes_de):
    """La apuesta que activa la freebet, cubierta, en un partido anterior."""
    importe = estrategia.importe_previo(f)
    if not importe:
        return Decimal(0), None
    validas = [
        a for a in estrategia.filtra(apuestas, f.cuota_minima, f.cuota_maxima, f.fecha_limite, True)
        if a.fecha is not None and antes_de is not None and a.fecha < antes_de
    ]
    if not validas:
        return importe, False
    return importe, max(validas, key=lambda a: a.rinde + a.cuota * (a.promo_propia + a.promo_coberturas))


_MAX_CRUZADAS = 8


@dataclass(frozen=True)
class _Pata:
    """Una promoción puesta en un resultado del cruce."""

    ficha: Ficha
    resultado: str
    casa: str
    cuota: Decimal
    importe: Decimal  # freebet, o depósito y bono
    retorno: Decimal  # lo que vale en dinero si sale
    propio: Decimal  # dinero real metido en esta pata
    pendiente: Decimal  # rollover que queda si sale


def _cruzable(f: Ficha, hoy) -> bool:
    """Freebets, y depósitos que se juegan en una apuesta o en varias repetidas."""
    if f.cobertura == "prohibida" or f.importe is None:
        return False
    if f.tipo == "freebet":
        return True
    return (
        f.tipo == "deposito" and f.porcentaje is not None
        and (bool(f.sin_limite_apuesta)
             or (f.apuesta_maxima_rollover is not None and f.permite_repetir is True))
        and f.rollover is not None and (not f.rollover or f.rollover_base is not None)
        and (f.conversion_maxima is None or f.conversion_maxima > 1)
    )


def _pata(f: Ficha, resultado, partido, fecha, margen) -> _Pata | None:
    entrada = core._entrada_de_casa(partido, normalizar(f.casa))
    cuota = None if entrada is None else core._a_cuota_valida(entrada.get(resultado))
    if cuota is None or (f.fecha_limite and fecha and fecha > f.fecha_limite):
        return None
    minima, maxima = f.cuota_minima, f.cuota_maxima
    if f.tipo == "freebet":
        minima = f.cuota_minima_freebet
        if estrategia.importe_previo(f):
            maxima = None  # los límites de la ficha son de la apuesta previa
        else:
            minima = minima or f.cuota_minima
    if (maxima and cuota > maxima) or (minima and cuota < minima):
        return None
    if f.tipo == "freebet":
        retorno = f.importe * (cuota - 1)
        return _Pata(f, resultado, entrada["casa"], cuota, f.importe, retorno,
                     Decimal(0), Decimal(0))
    bono = estrategia.datos_bono(f)
    saldo = bono.deposito + bono.bono
    pendiente = max(Decimal(0), bono.total - saldo)
    # lo que queda por apostar se descuenta al margen del partido
    valor = max(Decimal(0), saldo * cuota - pendiente * margen)
    if bono.tope is not None:
        valor = min(valor, bono.deposito + bono.tope)
    return _Pata(f, resultado, entrada["casa"], cuota, saldo, valor, bono.deposito, pendiente)


def _cruce_en_partido(fichas, partido, contexto, hoy):
    """Mejor reparto de las promociones entre los resultados de un partido."""
    probs = estrategia.probabilidades(partido)
    fecha = estrategia.fecha_partido(partido)
    if probs is None or (fecha is not None and fecha < hoy):
        return None
    mejores, _ = core.mejores_de_partido(partido)
    margen = max(Decimal(0), 1 - 1 / sum(1 / mejores[r].cuota for r in RESULTADOS))
    casas = {normalizar(f.casa) for f in fichas}

    coberturas = {}
    for resultado in RESULTADOS:
        candidatas = []
        for entrada in partido["cuotas"]:
            cuota = core._a_cuota_valida(entrada.get(resultado))
            if cuota is None:
                continue
            valor = contexto.valor_promo(entrada["casa"], resultado, fecha, probs)
            candidatas.append((entrada["casa"], cuota, valor))
        # la mejor primero; a igualdad, una casa sin promoción en el cruce
        coberturas[resultado] = sorted(
            candidatas, key=lambda c: (1 / c[1] - c[2], normalizar(c[0]) in casas)
        )

    posibles = [
        [x for x in (_pata(f, r, partido, fecha, margen) for r in RESULTADOS) if x]
        for f in fichas
    ]
    mejor = None
    for patas in itertools.product(*posibles):
        if len({x.resultado for x in patas}) < 2:
            continue  # sin repartir no es un cruce
        anclado = {
            r: sum((x.retorno for x in patas if x.resultado == r), Decimal(0))
            for r in RESULTADOS
        }
        objetivo = max(anclado.values())
        puestos: dict[str, set[str]] = {}
        for x in patas:
            puestos.setdefault(normalizar(x.casa), set()).add(x.resultado)
        if any(len(r) == 3 for r in puestos.values()):
            continue
        cubiertos, coste, promo = [], Decimal(0), Decimal(0)
        for resultado in RESULTADOS:
            falta = objetivo - anclado[resultado]
            if falta < Decimal("0.01"):
                continue
            elegida = next(
                (c for c in coberturas[resultado]
                 if len(puestos.get(normalizar(c[0]), set()) | {resultado}) < 3),
                None,
            )
            if elegida is None:
                break
            casa, cuota, valor = elegida
            puestos.setdefault(normalizar(casa), set()).add(resultado)
            coste += falta / cuota
            promo += falta * valor
            cubiertos.append((resultado, casa, cuota, falta / cuota))
        else:
            asegurado = objetivo - coste - sum((x.propio for x in patas), Decimal(0))
            if mejor is None or asegurado + promo > mejor[0] + mejor[1]:
                mejor = (asegurado, promo, coste, patas, cubiertos, objetivo)
    return mejor


def _cruces(fichas, contexto, hoy):
    """Todos los grupos de promociones de casas distintas, en su mejor partido."""
    libres = [i for i, f in enumerate(fichas) if _cruzable(f, hoy)]
    apuestas = {i: contexto.apuestas(fichas[i].casa) for i in libres}
    for tamano in range(2, _MAX_CRUZADAS + 1):
        for grupo in itertools.combinations(libres, tamano):
            elegidas = [fichas[i] for i in grupo]
            mejor = None
            for partido in contexto.partidos:
                cruce = _cruce_en_partido(elegidas, partido, contexto, hoy)
                if cruce is None:
                    continue
                accion = _accion_cruce(partido, cruce, contexto, apuestas, grupo, hoy)
                if accion and (mejor is None or accion.beneficio > mejor.beneficio):
                    mejor = accion
            if mejor and mejor.beneficio > 0:
                yield grupo, mejor


def _accion_cruce(partido, cruce, contexto, apuestas, grupo, hoy):
    asegurado, promo, coste, patas, cubiertos, objetivo = cruce
    fecha = estrategia.fecha_partido(partido)
    nombre = partido["partido"]
    pasos, usos, avisos, inicio = [], set(), [], fecha
    capital = coste + sum((x.propio for x in patas), Decimal(0))
    fichas = [x.ficha for x in patas]
    for i, f in zip(grupo, fichas):
        if f.tipo != "freebet":
            continue
        importe, a = _activacion(f, apuestas[i], fecha)
        if a is False:
            return None
        if a is None:
            continue
        pasos.append(estrategia.texto_apuesta(a, "Apostar", importe, "saldo real"))
        pasos += estrategia.textos_cobertura(a, importe * a.cuota)
        asegurado += importe * a.rinde
        promo += importe * a.cuota * (a.promo_propia + a.promo_coberturas)
        capital += importe + importe * a.cuota * a.s
        usos.add((normalizar(f.casa), a.partido))
        inicio = min(inicio, a.fecha)
    dia = f" ({fecha:%d/%m})" if fecha else ""
    for x in patas:
        f = x.ficha
        saldo = "freebet" if f.tipo == "freebet" else "depósito y bono"
        pasos.append(f"Apostar {x.importe:.2f} € de {saldo} al '{x.resultado}' de {nombre}{dia} "
                     f"en {x.casa} @{x.cuota:.2f}")
        usos.add((normalizar(f.casa), nombre))
        limite = f.apuesta_maxima_rollover
        if f.tipo == "deposito" and not f.sin_limite_apuesta and x.importe > limite:
            pasos[-1] += " " + _en_varias(x.importe, limite)
            avisos.append(f"{f.casa}: cada apuesta tiene límite; comprueba que deja repetirla.")
        if x.pendiente:
            avisos.append(f"{f.casa}: si sale, quedan {x.pendiente:.2f} € de rollover; "
                          "se valora descontando el margen.")
        if f.restricciones:
            avisos.append(f"{f.casa}: restricciones sin comprobar: {f.restricciones}")
        if f.cobertura is None:
            avisos.append(f"{f.casa}: no se sabe si permite cubrir.")
    pasos += [f"Cubrir '{r}': {v:.2f} € en {c} @{o:.2f}" for r, c, o, v in cubiertos]
    pasos.append(f"Retorno igualado: {objetivo:.2f} € salga lo que salga.")
    dobles: dict[str, set[str]] = {}
    for casa, resultado in [(x.casa, x.resultado) for x in patas] + [(c, r) for r, c, _, _ in cubiertos]:
        dobles.setdefault(casa, set()).add(resultado)
    avisos += [
        f"{casa}: apuestas en dos resultados del mismo partido; pueden considerarlo cobertura "
        "y anular el bono o las ganancias."
        for casa, resultados in dobles.items() if len(resultados) == 2
    ]
    if len({f.recibido_en.casefold() for f in fichas}) > 1:
        avisos.append(
            "Las ofertas llegaron a direcciones distintas: el cruce solo vale si las tienes "
            "todas en tus propias cuentas."
        )
    if promo:
        for casa, fija in contexto.promos.items():
            if fija.aviso and any(f" en {casa} " in f"{p.casefold()} " for p in pasos):
                avisos.append(f"{fija.casa}: {fija.aviso}")
    primero, libre = _fechas(inicio, fecha, hoy)
    solo_freebets = all(f.tipo == "freebet" for f in fichas)
    return Accion(
        "cruce de freebets" if solo_freebets else "cruce de bonos",
        tuple(fichas), tuple(pasos), asegurado + promo, asegurado,
        capital, primero, libre, frozenset(usos), tuple(avisos),
    )


def _en_varias(importe: Decimal, limite: Decimal) -> str:
    enteras, resto = divmod(importe.quantize(Decimal("0.01")), limite)
    partes = [limite] * int(enteras) + ([resto] if resto else [])
    return f"en {len(partes)} apuestas ({' + '.join(f'{p:.2f}' for p in partes)})"


def _con_limites(accion: Accion, limites: dict) -> Accion:
    """Parte las coberturas que superan el límite por apuesta de su casa."""
    pasos, avisos = [], list(accion.avisos)
    for paso in accion.pasos:
        m = re.match(r"Cubrir '.': ([\d.]+) € en (.+) @", paso)
        limite = m and limites.get(normalizar(m.group(2)))
        if limite and Decimal(m.group(1)) > limite:
            paso += " " + _en_varias(Decimal(m.group(1)), limite)
            avisos.append(f"{m.group(2)}: la cuota puede cambiar entre apuestas, o no dejar repetir.")
        pasos.append(paso)
    return replace(accion, pasos=tuple(pasos), avisos=tuple(avisos))


def _ocupacion(acciones) -> list[tuple[date, Decimal]]:
    dias = sorted({a.inicio for a in acciones})
    return [
        (d, sum((a.capital for a in acciones if a.inicio <= d < a.libre), Decimal(0)))
        for d in dias
    ]


def _elegir(candidatas, total: int, capital: Decimal):
    """Búsqueda exacta: máximo beneficio sin repetir ficha ni pasar del capital."""
    por_ficha = [[(g, a) for g, a in candidatas if g[0] == i] for i in range(total)]
    # cota: lo máximo que puede aportar aún cada ficha
    tope = [
        max((a.beneficio / len(g) for g, a in candidatas if i in g), default=Decimal(0))
        for i in range(total)
    ]
    mejor = [(Decimal(0), 0), []]

    def buscar(i, usadas, elegidas, beneficio):
        clave = (beneficio.quantize(Decimal("0.01")), -len(elegidas))
        if clave > mejor[0]:
            mejor[0], mejor[1] = clave, list(elegidas)
        if i == total or beneficio + sum(
            tope[j] for j in range(i, total) if j not in usadas
        ) < mejor[0][0] - Decimal("0.01"):
            return
        if i not in usadas:
            for grupo, accion in por_ficha[i]:
                if usadas & set(grupo) or any(_chocan(accion, e) for e in elegidas):
                    continue
                nuevas = elegidas + [accion]
                if any(v > capital for _, v in _ocupacion(nuevas)):
                    continue
                buscar(i + 1, usadas | set(grupo), nuevas, beneficio + accion.beneficio)
        buscar(i + 1, usadas, elegidas, beneficio)

    buscar(0, frozenset(), [], Decimal(0))
    return mejor[1]


def planificar(fichas, partidos, promos, hoy, capital=CAPITAL_POR_DEFECTO,
               opciones=estrategia.Opciones(), limites=None) -> Plan:
    core.verificar_duplicados(partidos)
    contexto = estrategia.Contexto(partidos, promos, hoy)
    validas = [f for f in estrategia.sin_repetidas(fichas)
               if core.veredicto_ficha(f, hoy).estado == "vale"]

    sueltas, motivos = _sueltas(validas, contexto, opciones, hoy)
    candidatas = [((i,), a) for i, a in sueltas.items()] + list(_cruces(validas, contexto, hoy))
    candidatas.sort(key=lambda c: -c[1].beneficio)
    elegidas = _elegir(candidatas, len(validas), capital)

    dentro = {f for a in elegidas for f in a.fichas}
    fuera = []
    for i, f in enumerate(validas):
        if f in dentro:
            continue
        opciones_ficha = [a for g, a in candidatas if i in g]
        if not opciones_ficha:
            motivo = motivos.get(i, "No hay cuotas que sirvan.")
        elif all(a.capital > capital for a in opciones_ficha):
            motivo = f"Necesita más capital del disponible ({min(a.capital for a in opciones_ficha):.2f} €)."
        else:
            motivo = "No cabe junto a las elegidas (capital o partido)."
        fuera.append((f, motivo))

    elegidas.sort(key=lambda a: (a.inicio, min(f.fecha_limite or datetime.max for f in a.fichas)))
    return Plan(
        capital, [_con_limites(a, limites or {}) for a in elegidas], fuera,
        sum((a.beneficio for a in elegidas), Decimal(0)),
        sum((a.peor for a in elegidas), Decimal(0)),
        _ocupacion(elegidas),
    )
