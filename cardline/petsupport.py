"""Ações de suporte compartilhadas pela arena, defesa e chefões."""

from __future__ import annotations

from dataclasses import dataclass, field


# Chave da ficha, chave de combate, nome e descrição que aparecem na árvore.
TALENTS = {
    "socorro": ("aid_heal", "Golpe de Socorro", "Troca um golpe pela cura do aliado com a menor porcentagem de vida. Gasta o golpe mesmo sozinho."),
    "bolha": ("aid_shield", "Bolha de Guarda", "Troca um poder por quatro segundos de proteção. Divide a absorção entre os aliados próximos."),
    "ombro": ("aid_cover", "Ombro Amigo", "Recebe na própria vida uma parcela da pancada de um aliado próximo. Esse dano pode derrubá-lo."),
    "partilha_garra": ("aid_share", "Partilha de Fôlego", "Cede parte da garra gerada ao aliado próximo que está mais perto de soltar o poder."),
    "limpar_ferida": ("aid_cleanse", "Limpar a Ferida", "Gasta um ataque para apagar o veneno, a queimadura ou o sangramento que ainda causaria mais dano a um aliado."),
    "abrir_guarda": ("aid_open", "Abrir a Guarda", "Cede parte do próprio golpe. Outro aliado tem três segundos para recuperar essa parcela acertando o mesmo alvo."),
    "passo_resgate": ("aid_step", "Passo de Resgate", "Interrompe um ataque para alcançar um aliado distante com menos de 30% de vida."),
    "reserva_vida": ("aid_reserve", "Reserva de Vida", "Separa parte da própria vida máxima ao entrar. Usa a reserva uma vez na luta para socorrer um aliado que cairia."),
}

PATHS = {
    10: {"dupla_confianca": ("aid_bond", "Dupla de Confiança", "O primeiro aliado curado recebe 30% mais cura sua. Os demais recebem 20% menos enquanto durar a aliança.")},
    20: {"cupula_emergencia": ("aid_dome", "Cúpula de Emergência", "Segura a bolha por até seis segundos, até a primeira pancada em alguém protegido. Enquanto espera, deixa de gerar garra.")},
    30: {"tomar_frente": ("aid_front", "Tomar a Frente", "Ao alcançar alguém com Passo de Resgate, provoca por dois segundos o inimigo que o atacava, se ele aceitar provocação.")},
    50: {"mare_socorro": ("aid_tide", "Maré de Socorro", "Destina 70% do golpe de cura ao mais ferido e 30% ao segundo. A segunda parte se perde quando só há um ferido.")},
    60: {"ultimo_de_pe": ("aid_last", "Último de Pé", "Se a reserva for insuficiente, gasta a própria vida para completar o salvamento, uma vez na luta."),
         "chamado_volta": ("aid_call", "Chamado de Volta", "Gasta um poder para cortar 30% do tempo restante de retorno de um aliado. Uma vez por queda, enquanto o modo permitir voltar.")},
}

MODS = tuple(v[0] for v in TALENTS.values()) + tuple(
    v[0] for options in PATHS.values() for v in options.values()
) + ("aid_range", "aid_force", "aid_mantle", "aid_relay")

HEAL_EVERY = (0, 6, 5, 4, 4, 3)
SHIELD_EVERY = (0, 3, 3, 3, 2, 2)


def grade_text(key, rank):
    """O efeito do grau comprado, com a mesma régua usada pela luta."""
    return {
        "socorro": f"Cada {HEAL_EVERY[rank]}º golpe cura {50 + 7.5 * (rank - 1):g}% do dano-base.",
        "bolha": f"Cada {SHIELD_EVERY[rank]}º poder reparte {40 + 10 * rank}% de sua força em bolhas.",
        "ombro": f"Assume {10 + 3.75 * (rank - 1):g}% da pancada.",
        "partilha_garra": f"Cede {5 + 5 * rank}% da garra que gera.",
        "limpar_ferida": f"Pode intervir a cada {15.5 - 1.5 * rank:g} segundos.",
        "abrir_guarda": f"Reserva {25 + 6.25 * (rank - 1):g}% do golpe" + (" e entrega uma vez e meia essa parcela." if rank == 5 else "."),
        "passo_resgate": f"Alcança até {34 + 4 * rank} de distância a cada {20 - 2 * rank} segundos, antes dos nós de alcance.",
        "reserva_vida": f"Separa {5 + 3 * rank}% da própria vida máxima.",
    }[key]


def grade_gain(key, rank):
    """A diferença que a ficha mostra antes de gastar mais um ponto."""
    return {
        "socorro": "mais 7,5 pontos percentuais de cura" + (" e um golpe a menos entre curas" if HEAL_EVERY[rank] < HEAL_EVERY[rank - 1] else ""),
        "bolha": "mais 10 pontos percentuais de absorção" + (" e um poder a menos entre bolhas" if SHIELD_EVERY[rank] < SHIELD_EVERY[rank - 1] else ""),
        "ombro": "assume mais 3,75 pontos percentuais da pancada",
        "partilha_garra": "cede mais 5 pontos percentuais da própria garra",
        "limpar_ferida": "reduz a espera entre limpezas em 1,5 segundo",
        "abrir_guarda": "cede mais 6,25 pontos percentuais do golpe",
        "passo_resgate": "alcança mais 4 unidades e espera 2 segundos a menos",
        "reserva_vida": "separa mais 3 pontos percentuais da vida máxima",
    }[key]


@dataclass
class Member:
    basics: int = 0
    powers: int = 0
    reserve: float = 0
    next_cleanse: float = 0
    next_step: float = 0
    bonded: int | None = None
    called: bool = False
    # Proteção por alvo. A bolha maior prevalece.
    shield: tuple | None = None
    mantle: dict = field(default_factory=dict)
    mantle_next: dict = field(default_factory=dict)
    dome: tuple | None = None


class Support:
    """Estado de uma luta. O motor informa os aliados e aplica os custos aos relógios locais."""

    def __init__(self, fighters):
        self.f = fighters
        self.active = any(any(f.get(k) for k in MODS) for f in fighters)
        self.state = [Member() for _ in fighters]
        self.dome_users = [i for i, f in enumerate(fighters) if f.get("aid_dome")]
        self.credit = [0.0] * len(fighters)
        self.healing = [0.0] * len(fighters)
        self.protection = [0.0] * len(fighters)
        self.events = []
        self.time = 0.0
        self.openings = {}

    def event(self, t, i, j, kind, amount, duration=0):
        entry = [round(t, 2), i, j, kind, round(amount, 2), duration]
        self.events.append(entry)
        return entry

    @staticmethod
    def end_effect(entry, t):
        entry[5] = round(min(entry[5], max(0.0, t - entry[0])), 2)

    def clear_protection(self, s):
        if s.shield:
            self.end_effect(s.shield[3], self.time)
            s.shield = None
        for _, _, entry in s.mantle.values():
            self.end_effect(entry, self.time)
        s.mantle.clear()

    def reach(self, i):
        return 24 + self.f[i].get("aid_range", 0) * .12

    def rescue_reach(self, i):
        return 34 + 4 * self.f[i].get("aid_step", 0) + self.f[i].get("aid_range", 0) * .12

    def strength(self, i):
        return 1 + self.f[i].get("aid_force", 0) * .003

    def reserve(self, i, maxhp):
        rank = self.f[i].get("aid_reserve", 0)
        pool = maxhp * (.05 + .03 * rank) if rank else 0
        self.state[i].reserve = pool
        return maxhp - pool

    def reset_life(self, i):
        s = self.state[i]
        s.called = False
        s.dome = None
        self.clear_protection(s)
        for j in self.dome_users:
            ally = self.state[j]
            if ally.dome and i in ally.dome[1]:
                until, targets, power, element = ally.dome
                ally.dome = (until, tuple(j for j in targets if j != i), power, element)

    def reset_alliances(self):
        self.openings.clear()
        for s in self.state:
            s.bonded = s.dome = None
            self.clear_protection(s)

    def step(self, i, t, allies, hp, maxhp):
        rank = self.f[i].get("aid_step")
        if rank and t >= self.state[i].next_step:
            options = [j for j in allies if j != i and 0 < hp[j] < .30 * maxhp[j]]
            if options:
                self.state[i].next_step = t + 20 - 2 * rank
                j = min(options, key=lambda j: hp[j] / maxhp[j])
                self.event(t, i, j, "step", 0)
                return j
        return None

    def basic(self, i, t, allies, hp, maxhp, damage, cleanse, relay):
        f, s = self.f[i], self.state[i]
        s.basics += 1
        allies = [j for j in allies if j != i and hp[j] > 0]
        rank = int(f.get("aid_heal", 0))
        if rank and s.basics % HEAL_EVERY[rank] == 0:
            injured = sorted((j for j in allies if hp[j] < maxhp[j]), key=lambda j: hp[j] / maxhp[j])
            splits = (.7, .3) if f.get("aid_tide") else (1,)
            for j, fraction in zip(injured, splits):
                amount = damage * (.5 + .075 * (rank - 1)) * fraction * self.strength(i)
                if f.get("aid_bond"):
                    if s.bonded is None:
                        s.bonded = j
                    amount *= 1.3 if j == s.bonded else .8
                restored = min(maxhp[j] - hp[j], amount)
                hp[j] += restored
                self.credit[i] += restored
                self.healing[i] += restored
                self.event(t, i, j, "heal", restored)
            return True
        rank = f.get("aid_cleanse")
        if rank and allies and t >= s.next_cleanse:
            threat, j = max((cleanse(j, False), j) for j in allies)
            if threat > 0:
                cleanse(j, True)
                s.next_cleanse = t + (7 if rank == 5 and not f.get("aid_relay") else 15.5 - 1.5 * rank)
                if f.get("aid_relay"):
                    relay(i, j)
                self.event(t, i, j, "cleanse", threat)
                return True
        return False

    def hit(self, i, enemy, t, damage, allies):
        payout = 0
        mark = self.openings.get(enemy)
        if mark and mark[1] <= t:
            del self.openings[enemy]
        elif mark and mark[0] != i and mark[0] in allies:
            src, _, payout = self.openings.pop(enemy)
            self.credit[src] += payout
            self.event(t, src, i, "opening", payout)
        rank = self.f[i].get("aid_open")
        if rank:
            ceded = damage * (.25 + .0625 * (rank - 1))
            damage -= ceded
            self.openings[enemy] = (i, t + 3, ceded * (1.5 if rank == 5 else 1) * self.strength(i))
        return damage + payout

    def share(self, i, gain, allies, charge, capacity):
        rank = self.f[i].get("aid_share")
        if not rank or gain <= 0:
            return gain
        gift = gain * (.05 + .05 * rank)
        eligible = [j for j in allies if j != i and charge[j] < capacity[j]]
        if eligible:
            j = min(eligible, key=lambda j: capacity[j] - charge[j])
            charge[j] = min(capacity[j], charge[j] + gift * self.strength(i))
        return gain - gift

    def aid_due(self, i):
        rank = int(self.f[i].get("aid_shield", 0))
        return bool(rank and (self.state[i].powers + 1) % SHIELD_EVERY[rank] == 0)

    def holding(self, i, t):
        dome = self.state[i].dome
        return bool(dome and t < dome[0])

    def tick(self, t):
        """A cúpula que esperou os seis segundos solta a proteção mesmo sem pancada."""
        self.time = t
        for i in self.dome_users:
            s = self.state[i]
            if s.dome and t >= s.dome[0]:
                _, targets, power, element = s.dome
                s.dome = None
                self.protect(i, t, targets, power, element)

    def protect(self, i, t, allies, power, element):
        if not allies:
            return
        f = self.f[i]
        amount = power * (.4 + .1 * f["aid_shield"]) * self.strength(i) / len(allies)
        for j in allies:
            s = self.state[j]
            if f.get("aid_mantle"):
                if t >= s.mantle_next.get(element, 0):
                    entry = self.event(t, i, j, "mantle", 0, 2)
                    s.mantle[element] = (i, t + 2, entry)
                    s.mantle_next[element] = t + 12
            elif not s.shield or s.shield[1] <= t or s.shield[2] <= amount:
                if s.shield:
                    self.end_effect(s.shield[3], t)
                entry = self.event(t, i, j, "shield", amount, 4)
                s.shield = (i, t + 4, amount, entry)

    def cast(self, i, t, allies, power, element, down, advance):
        f, s = self.f[i], self.state[i]
        due = self.aid_due(i)
        s.powers += 1
        if f.get("aid_call"):
            for j in down:
                if j != i and not self.state[j].called:
                    advance(j, .30)
                    self.state[j].called = True
                    self.event(t, i, j, "call", 30)
                    return True
        if due:
            targets = tuple(j for j in allies if j != i)
            if f.get("aid_dome") and targets:
                s.dome = (t + 6, targets, power, element)
            else:
                self.protect(i, t, targets, power, element)
        return due

    def incoming(self, j, t, damage, element, allies, hp, members=None):
        if damage <= 0:
            return damage
        friends = [i for i in allies if i != j and hp[i] > 0]
        members = friends if members is None else members
        for i in members:
            dome = self.state[i].dome
            if dome and j in dome[1] and hp[i] > 0 and t < dome[0]:
                self.state[i].dome = None
                self.protect(i, t, [a for a in dome[1] if hp[a] > 0], dome[2], dome[3])
        s = self.state[j]
        elements = element if isinstance(element, (tuple, list)) else (element,)
        portion = damage / max(1, len(elements))
        for part in elements:
            mantle = s.mantle.get(part)
            if mantle and mantle[0] in members and t < mantle[1]:
                self.credit[mantle[0]] += portion
                self.protection[mantle[0]] += portion
                damage = max(0.0, damage - portion)
        if s.shield:
            src, until, left, entry = s.shield
            if t < until and src in members:
                absorbed = min(damage, left)
                damage -= absorbed
                self.credit[src] += absorbed
                self.protection[src] += absorbed
                if left > absorbed:
                    s.shield = (src, until, left - absorbed, entry)
                else:
                    self.end_effect(entry, t)
                    s.shield = None
        guards = [i for i in friends if self.f[i].get("aid_cover")]
        if guards and damage:
            i = max(guards, key=lambda i: self.f[i]["aid_cover"])
            rank = self.f[i]["aid_cover"]
            taken = min(hp[i], damage * (.10 + .0375 * (rank - 1)))
            hp[i] -= taken
            damage -= taken
            self.credit[i] += taken
            self.protection[i] += taken
            self.event(t, i, j, "cover", taken)
        if damage >= hp[j] > 0:
            rescuers = [i for i in friends if hp[i] > 0 and self.state[i].reserve > 0]
            if rescuers:
                i = max(rescuers, key=lambda i: self.state[i].reserve)
                need = damage - hp[j] + 1
                pool = self.state[i].reserve
                self.state[i].reserve = 0
                saved = min(need, pool)
                short = need - saved
                if short and self.f[i].get("aid_last") and hp[i] >= short:
                    hp[i] -= short
                    saved += short
                damage = max(0, damage - saved)
                self.credit[i] += saved
                self.protection[i] += saved
                self.event(t, i, j, "reserve", saved)
        return damage
