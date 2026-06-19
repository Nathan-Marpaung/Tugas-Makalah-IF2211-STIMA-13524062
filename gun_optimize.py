
import json
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


# ════════════════════════════════════════════════════════════
# ENUMS
# ════════════════════════════════════════════════════════════

class RoundType(Enum):
    PISTOL   = "pistol"
    ECO      = "eco"
    HALF_BUY = "half_buy"
    FULL_BUY = "full_buy"

class Side(Enum):
    ATTACKER = "attacker"
    DEFENDER = "defender"

class Map(Enum):
    BREEZE = "breeze"
    BIND   = "bind"
    HAVEN  = "haven"
    ASCENT = "ascent"
    SPLIT  = "split"
    LOTUS  = "lotus"
    PEARL  = "pearl"
    ICEBOX = "icebox"

class Agent(Enum):
    JETT      = "jett"
    REYNA     = "reyna"
    NEON      = "neon"
    PHOENIX   = "phoenix"
    RAZE      = "raze"
    OMEN      = "omen"
    BRIMSTONE = "brimstone"
    VIPER     = "viper"
    SAGE      = "sage"
    CYPHER    = "cypher"
    SOVA      = "sova"
    FADE      = "fade"
    KILLJOY   = "killjoy"

# FIX [3]: AgentRole pakai Enum, bukan string dict
# Sage dipindah ke SENTINEL (taxonomy resmi Valorant)
class AgentRole(Enum):
    DUELIST    = "duelist"    # Entry fragger: Jett, Reyna, Neon, Phoenix, Raze
    CONTROLLER = "controller" # Area denial/smoke: Omen, Brimstone, Viper
    SENTINEL   = "sentinel"   # Lockdown/flank: Sage, Cypher, Killjoy
    INITIATOR  = "initiator"  # Info/setup: Sova, Fade

class WeaponType(Enum):
    PISTOL  = "pistol"
    SMG     = "smg"
    SHOTGUN = "shotgun"
    RIFLE   = "rifle"
    SNIPER  = "sniper"
    HEAVY   = "heavy"

NEEDS_SIDEARM: set[WeaponType] = {WeaponType.SNIPER}




# ════════════════════════════════════════════════════════════
# FIX [1]: AGENT META — MEKANISME ABILITY
# Menggantikan AGENT_SYNERGY dict flat dengan dataclass
# yang mendefinisikan MENGAPA suatu weapon cocok dengan agent
# ════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class AgentMeta:
    """
    Profil ability mechanics agent yang relevan untuk weapon selection.

    Setiap field merepresentasikan satu mekanisme ability:
      role              : AgentRole resmi Valorant
      has_mobility      : Ability yang memberikan gerakan burst/reposition
                          (Jett dash, Neon sprint, Raze satchel, Phoenix run-it-back)
                          → cocok dengan weapon yang butuh reposition cepat (Sniper, Shotgun)
      holds_angle       : Agent cenderung hold/anchor posisi, tidak push
                          (Controller, Sentinel) → cocok weapon akurasi tinggi (Sniper, Rifle)
      has_info_ability  : Ability yang memberikan informasi posisi musuh
                          (Sova dart/owl, Cypher cam, Fade haunt)
                          → meningkatkan efektifitas weapon jangkauan jauh
      has_flash         : Ability yang mem-flash/blind musuh untuk entry
                          (Phoenix flash, KAY/O flash) — tidak ada di agent list saat ini
                          → entry weapon (SMG/Shotgun) mendapat boost
      has_sustain       : Ability self-heal atau revive
                          (Sage heal, Reyna devour, Phoenix run-it-back)
                          → pemain bisa lebih agresif → weapon agresif lebih valuable
      burst_window      : Ability menciptakan window waktu singkat untuk masuk
                          (Brimstone smoke, Omen shrouded step)
                          → SMG dan Shotgun yang bisa spray cepat lebih cocok
                            dibanding rifle yang butuh aim time
    """
    role:             AgentRole
    has_mobility:     bool
    holds_angle:      bool
    has_info_ability: bool
    has_flash:        bool
    has_sustain:      bool
    burst_window:     bool


# FIX [1]: Tabel AgentMeta — setiap field didokumentasikan alasannya
AGENT_META: dict[Agent, AgentMeta] = {
    # DUELIST
    Agent.JETT:  AgentMeta(
        role=AgentRole.DUELIST,
        has_mobility=True,      # Tailwind dash → reposition setelah Op shot
        holds_angle=False,
        has_info_ability=False,
        has_flash=False,
        has_sustain=False,
        burst_window=False,
    ),
    Agent.REYNA: AgentMeta(
        role=AgentRole.DUELIST,
        has_mobility=False,
        holds_angle=False,
        has_info_ability=False,
        has_flash=True,         # Leer (nearsight, bukan full flash tapi efek mirip)
        has_sustain=True,       # Devour/Dismiss setelah kill
        burst_window=False,
    ),
    Agent.NEON:  AgentMeta(
        role=AgentRole.DUELIST,
        has_mobility=True,      # Sprint + slide → CQC entry
        holds_angle=False,
        has_info_ability=False,
        has_flash=False,
        has_sustain=False,
        burst_window=False,
    ),
    Agent.PHOENIX: AgentMeta(
        role=AgentRole.DUELIST,
        has_mobility=False,
        holds_angle=False,
        has_info_ability=False,
        has_flash=True,         # Curveball flash
        has_sustain=True,       # Run It Back revive
        burst_window=True,      # Wall/Hot Hands menciptakan entry window
    ),
    Agent.RAZE:  AgentMeta(
        role=AgentRole.DUELIST,
        has_mobility=True,      # Satchel jump → Shotgun effective range window
        holds_angle=False,
        has_info_ability=False,
        has_flash=False,
        has_sustain=False,
        burst_window=False,
    ),
    # CONTROLLER
    Agent.OMEN:  AgentMeta(
        role=AgentRole.CONTROLLER,
        has_mobility=True,      # Shrouded Step teleport → reposition
        holds_angle=True,
        has_info_ability=False,
        has_flash=False,
        has_sustain=False,
        burst_window=True,      # Smoke menciptakan window masuk
    ),
    Agent.BRIMSTONE: AgentMeta(
        role=AgentRole.CONTROLLER,
        has_mobility=False,
        holds_angle=True,
        has_info_ability=False,
        has_flash=False,
        has_sustain=False,
        burst_window=True,      # Stim Beacon + Smoke = full push window
    ),
    Agent.VIPER: AgentMeta(
        role=AgentRole.CONTROLLER,
        has_mobility=False,
        holds_angle=True,       # Poison Wall untuk hold angle
        has_info_ability=False,
        has_flash=False,
        has_sustain=False,
        burst_window=False,
    ),
    # SENTINEL (FIX [3]: Sage dipindah ke SENTINEL)
    Agent.SAGE:  AgentMeta(
        role=AgentRole.SENTINEL,  # FIX: bukan "support"
        has_mobility=False,
        holds_angle=True,         # Wall untuk hold + Slow Orb
        has_info_ability=False,
        has_flash=False,
        has_sustain=True,         # Healing Orb (diri sendiri dan tim)
        burst_window=False,
    ),
    Agent.CYPHER: AgentMeta(
        role=AgentRole.SENTINEL,
        has_mobility=False,
        holds_angle=True,         # Tripwire + Cam untuk hold
        has_info_ability=True,    # Neural Theft + Cyber Cage cam
        has_flash=False,
        has_sustain=False,
        burst_window=False,
    ),
    Agent.KILLJOY: AgentMeta(
        role=AgentRole.SENTINEL,
        has_mobility=False,
        holds_angle=True,         # Turret + Nanoswarm untuk hold site
        has_info_ability=True,    # Alarmbot memberikan info posisi
        has_flash=False,
        has_sustain=False,
        burst_window=False,
    ),
    # INITIATOR
    Agent.SOVA:  AgentMeta(
        role=AgentRole.INITIATOR,
        has_mobility=False,
        holds_angle=False,
        has_info_ability=True,    # Recon Bolt + Owl Drone = full info
        has_flash=False,
        has_sustain=False,
        burst_window=False,
    ),
    Agent.FADE:  AgentMeta(
        role=AgentRole.INITIATOR,
        has_mobility=False,
        holds_angle=False,
        has_info_ability=True,    # Haunt + Prowler = trail info
        has_flash=False,
        has_sustain=False,
        burst_window=False,
    ),
}



@dataclass(frozen=True)
class SynergyRule:
    """Satu aturan synergy: jika agent punya mekanisme X, weapon type Y mendapat bonus Z."""
    ability_flag:  str          # Nama field di AgentMeta
    weapon_types:  tuple        # WeaponType yang mendapat bonus
    multiplier:    float        # Bonus multiplier (ditambahkan ke base 1.0)
    reason:        str          # Dokumentasi alasan

ABILITY_SYNERGY_RULES: list[SynergyRule] = [
    # Mobility → Sniper mendapat boost besar (dapat reposition setelah shoot)
    # dan Shotgun (dapat jump-shot ke musuh)
    SynergyRule("has_mobility",     (WeaponType.SNIPER,),          0.40, "Reposition setelah shoot → Op lebih aman"),
    SynergyRule("has_mobility",     (WeaponType.SHOTGUN,),         0.25, "Jump-shot atau rush dengan Satchel/Sprint"),

    # Hold angle → Sniper dan Rifle mendapat boost (bisa tunggu info sebelum engage)
    SynergyRule("holds_angle",      (WeaponType.SNIPER,),          0.20, "Hold angle = sniper window ideal"),
    SynergyRule("holds_angle",      (WeaponType.RIFLE,),           0.08, "Held position → rifle akurasi optimal"),

    # Info ability → Sniper dan Rifle mendapat boost (tahu posisi musuh = jangkauan jauh aman)
    SynergyRule("has_info_ability", (WeaponType.SNIPER,),          0.15, "Info posisi = tahu kapan peek aman"),
    SynergyRule("has_info_ability", (WeaponType.RIFLE,),           0.10, "Info memungkinkan pre-aim yang akurat"),

    # Flash → entry weapon mendapat boost (flash membuka window push)
    SynergyRule("has_flash",        (WeaponType.SMG, WeaponType.SHOTGUN), 0.15, "Flash → window entry CQC"),
    SynergyRule("has_flash",        (WeaponType.RIFLE,),           0.05, "Flash → peek advantage"),

    # Sustain → weapon agresif lebih valuable (survive lebih lama)
    SynergyRule("has_sustain",      (WeaponType.RIFLE,),           0.10, "Sustain → bisa duel lebih agresif"),
    SynergyRule("has_sustain",      (WeaponType.SMG,),             0.08, "Sustain → rush lebih berani"),

    # Burst window → weapon spray mendapat boost (ada window waktu singkat untuk dump mag)
    SynergyRule("burst_window",     (WeaponType.SMG,),             0.12, "Smoke/wall window → spray SMG optimal"),
    SynergyRule("burst_window",     (WeaponType.SHOTGUN,),         0.10, "Entry window = Shotgun ideal CQC"),
    SynergyRule("burst_window",     (WeaponType.HEAVY,),           0.08, "LMG spray efektif dalam window smoke"),
]


def ability_weapon_synergy(agent: Agent, weapon_type: WeaponType) -> float:

    meta  = AGENT_META.get(agent)
    if meta is None:
        return 1.0

    bonus = 0.0
    for rule in ABILITY_SYNERGY_RULES:
        # Cek apakah agent punya ability flag ini
        if getattr(meta, rule.ability_flag, False):
            # Cek apakah weapon type termasuk dalam bonus
            if weapon_type in rule.weapon_types:
                bonus += rule.multiplier

    return round(1.0 + bonus, 4)


AGENT_PAIR_SYNERGY: dict[frozenset, dict[WeaponType, float]] = {

    frozenset({Agent.JETT, Agent.VIPER}): {
        WeaponType.SNIPER: 0.18,
    },
    frozenset({Agent.JETT, Agent.SOVA}): {
        WeaponType.SNIPER: 0.12,
        WeaponType.RIFLE:  0.06,
    },
    frozenset({Agent.RAZE, Agent.FADE}): {
        WeaponType.SHOTGUN: 0.18,
        WeaponType.SMG:     0.10,
    },
    # Reyna + (flash provider): Reyna lebih efektif dengan flash dari luar
    frozenset({Agent.REYNA, Agent.PHOENIX}): {
        WeaponType.RIFLE:  0.10,
        WeaponType.SMG:    0.08,
    },
    # Neon + Fade: Fade haunt + Neon sprint = informasi + entry sprint
    frozenset({Agent.NEON, Agent.FADE}): {
        WeaponType.SMG:     0.14,
        WeaponType.SHOTGUN: 0.10,
    },
    # Viper + Cypher: Double sentinel → extreme hold → sniper/rifle bonus
    frozenset({Agent.VIPER, Agent.CYPHER}): {
        WeaponType.SNIPER: 0.10,
        WeaponType.RIFLE:  0.08,
    },
    # Brimstone + Sova: Smoke + info = controlled push
    frozenset({Agent.BRIMSTONE, Agent.SOVA}): {
        WeaponType.RIFLE:  0.12,
        WeaponType.SMG:    0.06,
    },
    # Omen + Killjoy: Teleport + turret = unexpected angles
    frozenset({Agent.OMEN, Agent.KILLJOY}): {
        WeaponType.RIFLE:  0.08,
        WeaponType.HEAVY:  0.10,
    },
}


def cross_agent_combo_bonus(agent: Agent, team_agents: list[Agent], weapon_type: WeaponType) -> float:

    bonus = 0.0
    for teammate in team_agents:
        if teammate == agent:
            continue
        pair_key   = frozenset({agent, teammate})
        pair_bonus = AGENT_PAIR_SYNERGY.get(pair_key, {})
        bonus     += pair_bonus.get(weapon_type, 0.0)
    return round(bonus, 4)


ROLE_WEAPON_PREFERENCE: dict[AgentRole, dict[WeaponType, float]] = {
    AgentRole.DUELIST:    {WeaponType.SMG: 1.10, WeaponType.SHOTGUN: 1.12, WeaponType.RIFLE: 1.06},
    AgentRole.CONTROLLER: {WeaponType.RIFLE: 1.06, WeaponType.HEAVY: 1.04, WeaponType.SNIPER: 1.03},
    AgentRole.SENTINEL:   {WeaponType.RIFLE: 1.05, WeaponType.SNIPER: 1.08, WeaponType.HEAVY: 1.03},
    AgentRole.INITIATOR:  {WeaponType.RIFLE: 1.06, WeaponType.SMG: 1.04, WeaponType.SNIPER: 1.04},
}

# Berapa jumlah ideal per role dalam sebuah tim
ROLE_IDEAL_COUNT: dict[AgentRole, int] = {
    AgentRole.DUELIST:    2,
    AgentRole.CONTROLLER: 1,
    AgentRole.SENTINEL:   1,
    AgentRole.INITIATOR:  1,
}


def team_role_coverage(team_agents: list[Agent]) -> dict[AgentRole, int]:
    """FIX [3]: Return dict[AgentRole, int] — type-safe dengan Enum."""
    cov: dict[AgentRole, int] = {r: 0 for r in AgentRole}
    for agent in team_agents:
        meta = AGENT_META.get(agent)
        if meta:
            cov[meta.role] += 1
    return cov


def role_gap_multiplier(
    agent:        Agent,
    weapon_type:  WeaponType,
    team_agents:  list[Agent]
) -> float:
    meta     = AGENT_META.get(agent)
    if meta is None:
        return 1.0

    coverage = team_role_coverage(team_agents)
    ideal    = ROLE_IDEAL_COUNT.get(meta.role, 1)
    current  = coverage.get(meta.role, 0)
    gap      = max(0, ideal - current)

    # Bonus dari gap: 8% per gap unit
    gap_mult = 1.0 + 0.08 * gap

    # Bonus dari preferensi weapon untuk role ini (pakai tabel konstanta)
    pref_mult = ROLE_WEAPON_PREFERENCE.get(meta.role, {}).get(weapon_type, 1.0)

    return round(gap_mult * pref_mult, 4)


# ════════════════════════════════════════════════════════════
# WEAPON DATABASE
# ════════════════════════════════════════════════════════════

@dataclass
class Weapon:
    name:        str
    weapon_type: WeaponType
    cost:        int
    base_damage: int
    armor_pen:   float
    fire_rate:   float
    range_score: float
    accuracy:    float
    magazine:    int
    can_oneshot: bool = False

    def base_dps(self) -> float:
        return self.base_damage * self.fire_rate


WEAPON_DATA_FILE = Path(__file__).with_name("valorant_weapons_structured.json")


def _weapon_type_from_label(label: str | None, weapon_name: str) -> WeaponType:
    if label is None:
        inferred_by_name = {
            "Classic": WeaponType.PISTOL,
            "Shorty": WeaponType.SHOTGUN,
            "Frenzy": WeaponType.PISTOL,
            "Ghost": WeaponType.PISTOL,
            "Bandit": WeaponType.PISTOL,
            "Sheriff": WeaponType.PISTOL,
            "Bucky": WeaponType.SHOTGUN,
            "Judge": WeaponType.SHOTGUN,
            "Stinger": WeaponType.SMG,
            "Spectre": WeaponType.SMG,
            "Bulldog": WeaponType.RIFLE,
            "Guardian": WeaponType.RIFLE,
            "Phantom": WeaponType.RIFLE,
            "Vandal": WeaponType.RIFLE,
            "Marshal": WeaponType.SNIPER,
            "Outlaw": WeaponType.SNIPER,
            "Operator": WeaponType.SNIPER,
            "Ares": WeaponType.HEAVY,
            "Odin": WeaponType.HEAVY,
        }
        if weapon_name in inferred_by_name:
            return inferred_by_name[weapon_name]
        raise ValueError(f"Cannot infer weapon type for {weapon_name!r}")

    normalized = label.strip().lower()
    mapping = {
        "sidearm": WeaponType.PISTOL,
        "pistol": WeaponType.PISTOL,
        "smg": WeaponType.SMG,
        "shotgun": WeaponType.SHOTGUN,
        "rifle": WeaponType.RIFLE,
        "sniper": WeaponType.SNIPER,
        "heavy": WeaponType.HEAVY,
    }
    return mapping[normalized]


def _wall_penetration_to_armor_pen(label: str) -> float:
    mapping = {
        "low":    0.75,
        "medium": 0.85,
        "high":   1.00,
    }
    return mapping.get(label.strip().lower(), 0.75)


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def _derive_weapon_stats(raw_weapon: dict) -> Weapon:
    weapon_type = _weapon_type_from_label(raw_weapon.get("type"), raw_weapon["weapon"])
    damage = raw_weapon["damage"]
    body_close = float(damage["body"]["0-10m"])
    body_far = float(damage["body"]["30-50m"])
    head_close = float(damage["head"]["0-10m"])
    spread_ratio = body_far / max(body_close, 1.0)

    type_range_base = {
        WeaponType.PISTOL: 0.55,
        WeaponType.SMG: 0.35,
        WeaponType.SHOTGUN: 0.12,
        WeaponType.RIFLE: 0.75,
        WeaponType.SNIPER: 0.96,
        WeaponType.HEAVY: 0.55,
    }
    type_accuracy_base = {
        WeaponType.PISTOL: 0.72,
        WeaponType.SMG: 0.60,
        WeaponType.SHOTGUN: 0.45,
        WeaponType.RIFLE: 0.82,
        WeaponType.SNIPER: 0.96,
        WeaponType.HEAVY: 0.62,
    }

    base_damage = head_close if weapon_type == WeaponType.SNIPER else body_close
    range_score = _clamp(type_range_base[weapon_type] + 0.25 * (spread_ratio - 0.5), 0.05, 1.0)
    accuracy = _clamp(
        type_accuracy_base[weapon_type] + 0.18 * spread_ratio - (0.12 if raw_weapon["pellets"] > 1 else 0.0),
        0.35,
        1.0,
    )
    can_oneshot = weapon_type == WeaponType.SNIPER or head_close >= 150

    return Weapon(
        name=raw_weapon["weapon"],
        weapon_type=weapon_type,
        cost=int(raw_weapon["cost"]),
        base_damage=int(round(base_damage)),
        armor_pen=_wall_penetration_to_armor_pen(raw_weapon["wall_penetration"]),
        fire_rate=float(raw_weapon["fire_rate"]),
        range_score=round(range_score, 2),
        accuracy=round(accuracy, 2),
        magazine=int(raw_weapon["magazine_capacity"]),
        can_oneshot=can_oneshot,
    )


def load_weapons_from_json(data_path: Path) -> list[Weapon]:
    try:
        raw_weapons = json.loads(data_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Weapon data file not found: {data_path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in weapon data file: {data_path}") from exc

    return [_derive_weapon_stats(raw_weapon) for raw_weapon in raw_weapons]


ALL_WEAPONS: list[Weapon] = load_weapons_from_json(WEAPON_DATA_FILE)
WEAPON_BY_NAME: dict[str, Weapon] = {w.name: w for w in ALL_WEAPONS}
SIDEARM_POOL:   list[str]         = [w.name for w in ALL_WEAPONS if w.weapon_type == WeaponType.PISTOL]
ARMOR_COSTS:    dict[str, int]    = {"Heavy Shield": 1000, "Light Shield": 400}


# ════════════════════════════════════════════════════════════
# DATA CLASSES: PLAYER, TEAM, ENEMY, GAME
# (Diperbaiki dari v2 — EnemyState lebih terstruktur,
#  drop dipisahkan dari budget)
# ════════════════════════════════════════════════════════════

@dataclass
class PlayerState:
    agent:              Agent
    credits:            int
    weapon_carried:     Optional[str]   = None
    kill_streak:        int             = 0
    recent_performance: list[float]     = field(default_factory=lambda: [0.5, 0.5, 0.5])
    accuracy:           float           = 0.55
    aggression:         float           = 0.50

    def avg_performance(self) -> float:
        if not self.recent_performance:
            return 0.5
        return sum(self.recent_performance) / len(self.recent_performance)


@dataclass
class TeamState:
    players:       list[PlayerState]
    # FIX: can_drop = {donor_index: [recipient_indices]}
    can_drop:      dict[int, list[int]] = field(default_factory=dict)
    reserve_floor: int                  = 1000   # Kredit minimal yang disimpan donor setelah drop

    def total_credits(self) -> int:
        return sum(p.credits for p in self.players)

    def agents(self) -> list[Agent]:
        return [p.agent for p in self.players]

    def role_coverage(self) -> dict[AgentRole, int]:
        return team_role_coverage(self.agents())

    def avg_performance(self) -> float:
        perfs = [p.avg_performance() for p in self.players]
        return sum(perfs) / len(perfs) if perfs else 0.5

    def available_drop_budget(self, recipient_index: int) -> int:

        donors = [src for src, targets in self.can_drop.items() if recipient_index in targets]
        total  = 0
        for donor_idx in donors:
            if 0 <= donor_idx < len(self.players):
                donor  = self.players[donor_idx]
                spare  = max(0, donor.credits - self.reserve_floor)
                total += spare
        return total


@dataclass
class EnemyRoundRecord:
    """Record observasi musuh dalam satu ronde."""
    round_number:  int
    weapons_seen:  list[str]
    armor_seen:    list[str]   # "Heavy Shield" / "Light Shield" / "none"
    round_won:     bool
    enemy_kills:   int = 0


@dataclass
class EnemyState:

    history:           list[EnemyRoundRecord] = field(default_factory=list)
    estimated_credits: list[int]              = field(default_factory=lambda: [800] * 5)
    WIN_BONUS:  int = 3000
    LOSS_BONUS: int = 1900
    KILL_BONUS: int = 200

    def record_round(self, record: EnemyRoundRecord) -> None:
        self.history.append(record)
        income = (
            (self.WIN_BONUS if record.round_won else self.LOSS_BONUS)
            + record.enemy_kills * self.KILL_BONUS
        )
        seen_costs = [
            WEAPON_BY_NAME[w].cost for w in record.weapons_seen if w in WEAPON_BY_NAME
        ]
        armor_costs = [ARMOR_COSTS[a] for a in record.armor_seen if a in ARMOR_COSTS]
        avg_spend = (
            (sum(seen_costs) / max(len(seen_costs), 1) if seen_costs else 0)
            + (sum(armor_costs) / max(len(armor_costs), 1) if armor_costs else 0)
        )
        for i in range(5):
            self.estimated_credits[i] = min(
                9000, max(0, self.estimated_credits[i] + income - int(avg_spend))
            )

    def avg_estimated_credits(self) -> float:
        return sum(self.estimated_credits) / 5

    def eco_pressure(self) -> float:
        return min(1.0, max(0.0, self.avg_estimated_credits() / 5000.0))

    def dominant_weapon_type(self) -> Optional[WeaponType]:

        type_count: Counter = Counter()
        for record in self.history[-3:]:
            for wname in record.weapons_seen:
                w = WEAPON_BY_NAME.get(wname)
                if w:
                    type_count[w.weapon_type] += 1
        if not type_count:
            return None
        return type_count.most_common(1)[0][0]

    def playstyle_per_player(self) -> list[str]:

        if not self.history:
            return ["unknown"] * 5

        # Kumpulkan weapon per slot (indeks posisi dalam weapons_seen per ronde)
        slot_weapons: list[list[str]] = [[] for _ in range(5)]
        slot_kills: list[int] = [0] * 5

        for record in self.history[-5:]:   # Maksimal 5 ronde terakhir
            for idx, wname in enumerate(record.weapons_seen[:5]):
                slot_weapons[idx].append(wname)
            # Distribusi kill ke semua slot secara merata (perkiraan)
            kills_per_slot = record.enemy_kills / max(len(record.weapons_seen), 1)
            for idx in range(min(len(record.weapons_seen), 5)):
                slot_kills[idx] += kills_per_slot

        playstyles = []
        for idx in range(5):
            weapons = slot_weapons[idx]
            if not weapons:
                playstyles.append("unknown")
                continue

            type_counts: Counter = Counter()
            for wname in weapons:
                w_obj = WEAPON_BY_NAME.get(wname)
                if w_obj:
                    type_counts[w_obj.weapon_type] += 1

            if not type_counts:
                playstyles.append("unknown")
                continue

            dominant = type_counts.most_common(1)[0][0]
            avg_kills = slot_kills[idx] / len(weapons)

            if dominant == WeaponType.SNIPER:
                playstyles.append("sniper")
            elif dominant in (WeaponType.SMG, WeaponType.SHOTGUN) or avg_kills >= 1.2:
                playstyles.append("aggressive")
            elif dominant == WeaponType.PISTOL:
                playstyles.append("eco")
            else:
                playstyles.append("passive")

        return playstyles


@dataclass
class GameState:
    round_number:             int
    score_team:               int
    score_enemy:              int
    attacker_streak:          int   = 0
    defender_streak:          int   = 0
    recent_performance_team:  list[float] = field(default_factory=list)
    recent_performance_enemy: list[float] = field(default_factory=list)
    spike_planted:            bool  = False
    time_remaining:           int   = 100

    def score_gap(self) -> int:
        return abs(self.score_team - self.score_enemy)

    def round_criticality(self) -> float:
        late_round   = min(1.0, self.round_number / 25.0)
        close_score  = 1.0 - min(1.0, self.score_gap() / 10.0)
        match_point  = 1.0 if max(self.score_team, self.score_enemy) >= 11 else 0.0
        return min(1.0, 0.35 * late_round + 0.35 * close_score + 0.30 * match_point)

    def momentum(self, side: Side) -> float:
        streak       = self.attacker_streak if side == Side.ATTACKER else self.defender_streak
        streak_bonus = min(1.0, max(0.0, streak / 5.0))
        team_perf    = (sum(self.recent_performance_team) / len(self.recent_performance_team)) if self.recent_performance_team else 0.5
        enemy_perf   = (sum(self.recent_performance_enemy) / len(self.recent_performance_enemy)) if self.recent_performance_enemy else 0.5
        perf_gap     = (team_perf - enemy_perf + 1.0) / 2.0
        spike_bonus  = 0.12 if self.spike_planted else 0.0
        time_bonus   = 0.15 if self.time_remaining <= 35 else 0.0
        return min(1.0, 0.35 * streak_bonus + 0.45 * perf_gap + spike_bonus + time_bonus)


# ════════════════════════════════════════════════════════════
# GAME CONTEXT
# ════════════════════════════════════════════════════════════

@dataclass
class GameContext:
    agent:                Agent
    map_name:             Map
    round_type:           RoundType
    side:                 Side
    budget:               int
    player_accuracy:      float           = 0.55
    player_hs_rate:       float           = 0.20
    player_aggression:    float           = 0.50
    enemy_has_armor:      bool            = True
    enemy_full_buy:       bool            = True
    save_target:          int             = 0
    team_state:           Optional[TeamState]  = None
    enemy_state:          Optional[EnemyState] = None
    game_state:           Optional[GameState]  = None
    active_player_index:  int             = 0

    def active_player(self) -> PlayerState:
        if self.team_state and 0 <= self.active_player_index < len(self.team_state.players):
            return self.team_state.players[self.active_player_index]
        return PlayerState(
            agent=self.agent, credits=self.budget,
            accuracy=self.player_accuracy, aggression=self.player_aggression,
        )

    def team_agents(self) -> list[Agent]:
        if self.team_state:
            return self.team_state.agents()
        return [self.agent]

    def drop_budget(self) -> int:
        if self.team_state:
            return self.team_state.available_drop_budget(self.active_player_index)
        return 0

    def effective_budget(self) -> int:
        return self.budget + self.drop_budget()


# ════════════════════════════════════════════════════════════
# TABEL MODIFIER KONTEKS
# ════════════════════════════════════════════════════════════

MAP_RANGE_PREF: dict[Map, float] = {
    Map.BREEZE: 0.90, Map.BIND:   0.35, Map.HAVEN:  0.60,
    Map.ASCENT: 0.65, Map.SPLIT:  0.40, Map.LOTUS:  0.55,
    Map.PEARL:  0.50, Map.ICEBOX: 0.55,
}

PRIMARY_ROUND_FILTER: dict[RoundType, dict[WeaponType, float]] = {
    RoundType.PISTOL:   {WeaponType.PISTOL: 1.0, WeaponType.SHOTGUN: 0.7,
                         WeaponType.SMG: 0.0, WeaponType.RIFLE: 0.0,
                         WeaponType.SNIPER: 0.0, WeaponType.HEAVY: 0.0},
    RoundType.ECO:      {WeaponType.PISTOL: 1.0, WeaponType.SHOTGUN: 1.0,
                         WeaponType.SMG: 0.9, WeaponType.RIFLE: 0.5,
                         WeaponType.SNIPER: 0.6, WeaponType.HEAVY: 0.4},
    RoundType.HALF_BUY: {WeaponType.PISTOL: 0.6, WeaponType.SHOTGUN: 0.9,
                         WeaponType.SMG: 1.0, WeaponType.RIFLE: 0.8,
                         WeaponType.SNIPER: 0.7, WeaponType.HEAVY: 0.7},
    RoundType.FULL_BUY: {WeaponType.PISTOL: 0.3, WeaponType.SHOTGUN: 0.6,
                         WeaponType.SMG: 0.7, WeaponType.RIFLE: 1.0,
                         WeaponType.SNIPER: 1.0, WeaponType.HEAVY: 0.9},
}

SIDE_MODIFIER: dict[Side, dict[WeaponType, float]] = {
    Side.ATTACKER: {WeaponType.RIFLE: 1.10, WeaponType.SMG: 1.05,
                    WeaponType.SNIPER: 0.85, WeaponType.SHOTGUN: 0.95,
                    WeaponType.HEAVY: 1.00, WeaponType.PISTOL: 1.00},
    Side.DEFENDER: {WeaponType.SNIPER: 1.25, WeaponType.RIFLE: 1.05,
                    WeaponType.SHOTGUN: 1.10, WeaponType.SMG: 0.95,
                    WeaponType.HEAVY: 1.00, WeaponType.PISTOL: 1.00},
}

COUNTER_TABLE: dict[WeaponType, dict[WeaponType, float]] = {
    WeaponType.SNIPER:  {WeaponType.SMG: 1.10, WeaponType.SHOTGUN: 1.12, WeaponType.RIFLE: 1.05},
    WeaponType.RIFLE:   {WeaponType.SNIPER: 1.08, WeaponType.HEAVY: 1.05, WeaponType.SHOTGUN: 1.02},
    WeaponType.SMG:     {WeaponType.SHOTGUN: 1.08, WeaponType.RIFLE: 1.04},
    WeaponType.SHOTGUN: {WeaponType.RIFLE: 1.08, WeaponType.SNIPER: 1.05},
}


# ════════════════════════════════════════════════════════════
# FUNGSI UTILITAS HEURISTIK — FULL (v3)
# ════════════════════════════════════════════════════════════

@dataclass
class ScoredWeapon:
    weapon:    Weapon
    utility:   float
    breakdown: dict = field(default_factory=dict)


def compute_utility(w: Weapon, ctx: GameContext) -> tuple[float, dict]:
    """
    Komponen utilitas v3:
      A. DPS efektif         — base_dps × akurasi × armor_pen musuh
      B. Headshot bonus      — can_oneshot × hs_rate pemain
      C. Map range fit       — kecocokan range senjata vs meta map
      D. Playstyle fit       — aggression vs hold preference dari AgentMeta
      E. Ability×weapon syn  — FIX [1]: rule engine dari AgentMeta fields
      F. Cross-agent combo   — FIX [2]: pair synergy table
      G. Role coverage gap   — FIX [3]: type-safe AgentRole Enum
      H. Enemy counter       — counter tipe senjata dominan musuh
      I. Enemy eco pressure  — downgrade weapon mahal saat musuh eco
      J. Game state          — momentum × criticality
      K. Round type filter   — gate: senjata tidak relevan = 0
      L. Side modifier
      M. Save penalty        — gradual penalty jika merusak save target
    """
    bd = {}

    # FIX STRUKTURAL: ambil active_player sekali saja di awal
    player      = ctx.active_player()
    accuracy    = player.accuracy
    hs_rate     = ctx.player_hs_rate
    aggression  = player.aggression
    meta        = AGENT_META.get(ctx.agent)

    if meta and meta.holds_angle and aggression > 0.5:
        aggression = 0.5
    if w.weapon_type == WeaponType.SNIPER:
        # P(headshot kill) + P(body kill) weighted by player hs rate
        p_hs_kill   = min(1.0, w.base_damage / 150.0) * hs_rate          # head always kills if ≥150
        p_body_kill = min(1.0, w.base_damage / 150.0) * (1.0 - hs_rate)  # body one-shot threshold
        p_kill      = _clamp(p_hs_kill + p_body_kill, 0.05, 1.0)
        # Scale by accuracy and budget-relative value (more expensive = more capable)
        cost_weight = _clamp(w.cost / 4700.0, 0.2, 1.0)
        eff_dps       = p_kill * cost_weight * 300.0   # 300 is a normalisation constant
    else:
        eff_dps       = w.base_dps() * (0.4 + 0.6 * accuracy)
    eff_dps_armor = eff_dps * (w.armor_pen if ctx.enemy_has_armor else 1.0)
    bd["dps_efektif"] = round(eff_dps_armor, 2)

    if w.can_oneshot:
        if w.weapon_type == WeaponType.SNIPER:
            hs_bonus = w.base_damage * hs_rate
        else:
            hs_bonus = w.base_damage * 4.0 * hs_rate   # headshot = 4× body for rifles/pistols
    else:
        hs_bonus = 0.0
    bd["hs_bonus"] = round(hs_bonus, 2)

    # ── C. Map range fit ──────────────────────────────────────────
    map_pref  = MAP_RANGE_PREF[ctx.map_name]
    range_fit = max(0.0, 1.0 - abs(w.range_score - map_pref) ** 1.5)
    bd["range_fit"] = round(range_fit, 3)

    # ── D. Playstyle fit ──────────────────────────────────────────
    if aggression >= 0.5:
        style_score = aggression * (w.fire_rate / 20.0) + (1 - aggression) * w.range_score
    else:
        style_score = (1 - aggression) * w.accuracy + (1 - aggression) * w.range_score * 0.5
    bd["style_score"] = round(style_score, 3)

    # ── Base score ────────────────────────────────────────────────
    base = eff_dps_armor * (0.6 + 0.4 * range_fit) + hs_bonus + style_score * 30
    bd["base_score"] = round(base, 2)

    # ── E. FIX [1]: Ability × Weapon Synergy (rule engine) ───────
    ability_mult = ability_weapon_synergy(ctx.agent, w.weapon_type)
    bd["ability_mult"]    = ability_mult
    bd["ability_synergy"] = round(ability_mult - 1.0, 4)   # Hanya bonus-nya

    # ── F. FIX [2]: Cross-agent combo ────────────────────────────
    combo_bonus  = cross_agent_combo_bonus(ctx.agent, ctx.team_agents(), w.weapon_type)
    combo_mult   = 1.0 + combo_bonus
    bd["combo_mult"]  = round(combo_mult, 4)
    bd["combo_bonus"] = round(combo_bonus, 4)

    # ── G. FIX [3]: Role coverage gap ────────────────────────────
    role_mult = role_gap_multiplier(ctx.agent, w.weapon_type, ctx.team_agents())
    bd["role_mult"] = role_mult

    # ── H. Enemy counter ──────────────────────────────────────────
    dom_type     = ctx.enemy_state.dominant_weapon_type() if ctx.enemy_state else None
    counter_mult = COUNTER_TABLE.get(dom_type, {}).get(w.weapon_type, 1.0) if dom_type else 1.0
    bd["counter_mult"]    = counter_mult
    bd["dominant_enemy"]  = dom_type.value if dom_type else "unknown"

    # ── I. Enemy eco pressure ─────────────────────────────────────
    eco_press = ctx.enemy_state.eco_pressure() if ctx.enemy_state else 0.5
    eco_mult  = 1.0
    if w.cost >= 2500 and eco_press < 0.35:
        eco_mult = 0.88   # Musuh eco → tidak worth beli senjata mahal
    elif w.cost <= 1600 and eco_press < 0.35:
        eco_mult = 1.06   # Musuh eco → senjata murah masih cukup
    bd["eco_mult"]    = eco_mult
    bd["eco_pressure"] = round(eco_press, 3)

    # ── J. Game state ─────────────────────────────────────────────
    if ctx.game_state:
        momentum    = ctx.game_state.momentum(ctx.side)
        criticality = ctx.game_state.round_criticality()
        perf_team   = (sum(ctx.game_state.recent_performance_team) /
                       max(len(ctx.game_state.recent_performance_team), 1))
        perf_enemy  = (sum(ctx.game_state.recent_performance_enemy) /
                       max(len(ctx.game_state.recent_performance_enemy), 1))
        perf_ratio  = min(1.0, max(0.0, 0.45 * player.avg_performance() +
                                        0.35 * perf_team + 0.20 * (1 - perf_enemy)))
        game_mult   = ((1.0 + (momentum - 0.5) * 0.16) *
                       (1.0 + (perf_ratio - 0.5) * 0.10) *
                       (1.0 + criticality * 0.12))
    else:
        momentum = criticality = perf_ratio = 0.5
        game_mult = 1.0
    bd["momentum"]    = round(momentum, 3)
    bd["criticality"] = round(criticality, 3)
    bd["game_mult"]   = round(game_mult, 3)

    # ── K. Round type filter ──────────────────────────────────────
    round_mult = PRIMARY_ROUND_FILTER[ctx.round_type].get(w.weapon_type, 1.0)
    bd["round_mult"] = round_mult

    # ── L. Side modifier ──────────────────────────────────────────
    side_mult = SIDE_MODIFIER[ctx.side].get(w.weapon_type, 1.0)
    bd["side_mult"] = side_mult

    bd["save_mult"] = 1.0   # kept for backward-compat with print_loadout

    # ── Final utility ─────────────────────────────────────────────
    final = (base
             * ability_mult
             * combo_mult
             * role_mult
             * counter_mult
             * eco_mult
             * game_mult
             * round_mult
             * side_mult)
    bd["final_utility"] = round(final, 2)
    return round(final, 2), bd


# ════════════════════════════════════════════════════════════
# LOADOUT
# ════════════════════════════════════════════════════════════

@dataclass
class Loadout:
    primary:    Optional[ScoredWeapon] = None
    armor:      Optional[str]          = None
    armor_cost: int                    = 0
    sidearm:    Optional[ScoredWeapon] = None

    def total_cost(self) -> int:
        p = self.primary.weapon.cost if self.primary else 0
        s = self.sidearm.weapon.cost if self.sidearm else 0
        return p + self.armor_cost + s

    def total_utility(self) -> float:
        p = self.primary.utility if self.primary else 0.0
        s = (self.sidearm.utility * 0.35) if self.sidearm else 0.0
        a = (self.armor_cost / 1000) * 45.0
        return round(p + s + a, 2)


# ════════════════════════════════════════════════════════════
# [v6] MULTIPLE-CHOICE KNAPSACK (MCKP) — TRUE GROUP KNAPSACK
#
# Tiga grup dipertahankan TERPISAH; tidak ada pre-enumerasi kombinasi.
# DP sendiri yang menemukan kombinasi optimal melalui state transitions.
#
# Grup:
#   G0 — Primary weapon  : semua weapon non-pistol yang eligible di round ini
#   G1 — Armor tier      : Heavy Shield / Light Shield / no armor (null item)
#   G2 — Sidearm         : pistols + Classic; null item untuk non-sniper
#
# Item format: (cost: int, utility: float, ref: Any)
#   cost    = harga item dalam kredit
#   utility = nilai kontribusi item ke total loadout utility
#   ref     = objek referensi untuk backtracking (ScoredWeapon / armor tuple)
#
# Armor utility: (armor_cost / 1000) × 45.0  — sama dengan Loadout.total_utility()
# Sidearm utility: scored_weapon.utility × 0.35  — sidearm adalah backup, bukan primary
#
# State DP:
#   dp[i][b] = utilitas maksimal dari memilih item-item di grup {0..i-1}
#              dengan total biaya ≤ b × UNIT kredit
#
# Transisi (untuk setiap grup i, setiap budget slot b):
#   dp[i][b] = max(
#       dp[i-1][b],                                     ← skip grup i (null item)
#       max_{j in G_i, cost_j//UNIT ≤ b} {              ← pilih item j dari grup i
#           dp[i-1][b - cost_j//UNIT] + utility_j
#       }
#   )
#
# Kompleksitas: O(G × W × max|G_i|)
#   G       = 3 grup
#   W       = budget // UNIT = 9000 // 100 = 90 slot
#   max|Gi| = 19 (primary pool)
#   Total   ≈ 3 × 90 × 19 = 5,130 operasi per query
#
# vs. brute-force enumerasi: O(|G0| × |G1| × |G2|) = 19 × 3 × 6 = 342,
#   tapi brute-force tumbuh eksponensial O(∏|Gi|) jika grup ditambah,
#   sedangkan MCKP tetap polinomial O(G × W × max|Gi|).
#
# Backtracking dilakukan mundur dari dp[G][W] ke dp[0][b*] untuk
# merekonstruksi item mana yang dipilih di setiap grup.
# ════════════════════════════════════════════════════════════

# Armor group: (armor_name, cost, utility_contribution)
# Utility armor = (cost / 1000) × 45.0, konsisten dengan Loadout.total_utility()
ARMOR_GROUP: list[tuple[Optional[str], int, float]] = [
    ("Heavy Shield", 1000, 45.0),
    ("Light Shield",  400, 18.0),
    (None,              0,  0.0),   # null item — tidak beli armor
]

UNIT = 100   # Granularitas budget dalam kredit (100 cr per slot)


def _build_groups(
    ctx:           GameContext,
    all_scored:    list[ScoredWeapon],
    spending_cap:  int,
) -> tuple[
    list[tuple[int, float, ScoredWeapon]],           # G0: primary items
    list[tuple[int, float, tuple]],                  # G1: armor items
    list[tuple[int, float, Optional[ScoredWeapon]]], # G2: sidearm items
]:

    # ── G0: Primary weapons ──────────────────────────────────────────────
    g0: list[tuple[int, float, ScoredWeapon]] = []
    for sw in all_scored:
        w = sw.weapon
        # Classic (cost=0) is always treated as a free default, not a purchasable primary
        if w.name == "Classic":
            continue
        # Round filter: weapon type not allowed this round type
        if PRIMARY_ROUND_FILTER[ctx.round_type].get(w.weapon_type, 0.0) <= 0.0:
            continue
        # Utility zero or negative → weapon not viable
        if sw.utility <= 0.0:
            continue
        # Hard cap: weapon alone already exceeds spending cap
        if w.cost > spending_cap:
            continue
        g0.append((w.cost, sw.utility, sw))


    g1: list[tuple[int, float, tuple]] = [
        (cost, util, (name, cost)) for name, cost, util in ARMOR_GROUP
    ]

    has_sniper_in_g0 = any(
        sw.weapon.weapon_type == WeaponType.SNIPER for _, _, sw in g0
    )
    if has_sniper_in_g0:
        # Sniper mungkin dipilih DP → sediakan pool sidearm lengkap.
        # Utility sidearm dikali 0.35 (sidearm adalah backup, bukan primary).
        pistol_items: list[tuple[int, float, Optional[ScoredWeapon]]] = []
        for sw in all_scored:
            if sw.weapon.weapon_type == WeaponType.PISTOL:
                pistol_items.append((sw.weapon.cost, sw.utility * 0.35, sw))
        # Classic sebagai null-cost fallback (selalu ada, gratis)
        classic_sw = next((sw for sw in all_scored if sw.weapon.name == "Classic"), None)
        if classic_sw and not any(sw.weapon.name == "Classic" for _, _, sw in pistol_items):
            pistol_items.append((0, classic_sw.utility * 0.35, classic_sw))
        g2: list[tuple[int, float, Optional[ScoredWeapon]]] = pistol_items if pistol_items else [(0, 0.0, None)]
    else:
        # Non-sniper primary atau pistol round: sidearm tidak diperlukan.
        # Satu null item (cost=0, utility=0) memastikan DP tidak dikenai biaya G2.
        g2 = [(0, 0.0, None)]

    return g0, g1, g2


def dp_mckp(
    groups: list[list[tuple[int, float, object]]],
    budget: int,
) -> list[Optional[object]]:

    W  = budget // UNIT
    G  = len(groups)

    # dp[i][b]: utilitas maksimal dari grup {0..i-1} dengan budget b*UNIT
    # Inisialisasi dengan 0.0 (null loadout, tidak beli apapun = valid)
    dp     = [[0.0] * (W + 1) for _ in range(G + 1)]
    # choice[i][b]: index item yang dipilih di grup i pada budget slot b
    # (None = grup di-skip)
    choice: list[list[Optional[int]]] = [[None] * (W + 1) for _ in range(G + 1)]

    # Forward pass: isi tabel DP grup per grup
    for i, group in enumerate(groups, start=1):
        for b in range(W + 1):
            # Default: skip grup i → ambil nilai dari grup sebelumnya
            dp[i][b]     = dp[i - 1][b]
            choice[i][b] = None

            # Coba setiap item j dalam grup i
            for j, (cost_j, util_j, _) in enumerate(group):
                w_j = cost_j // UNIT
                if w_j > b:
                    continue   # item tidak muat di budget slot ini
                candidate = dp[i - 1][b - w_j] + util_j
                if candidate > dp[i][b]:
                    dp[i][b]     = candidate
                    choice[i][b] = j   # simpan index item yang dipilih

    # Backward pass: rekonstruksi pilihan dari dp[G][W] ke dp[0][b*]
    selected: list[Optional[object]] = [None] * G
    b = W
    for i in range(G, 0, -1):
        j = choice[i][b]
        if j is not None:
            cost_j, util_j, ref_j = groups[i - 1][j]
            selected[i - 1] = ref_j
            b -= cost_j // UNIT
        # j is None → grup i di-skip, b tidak berubah

    return selected


def dp_mckp_soft_save(
    groups:       list[list[tuple[int, float, object]]],
    budget:       int,
    save_target:  int   = 0,
    lam:          float = 0.05,
) -> list[Optional[object]]:

    W = budget // UNIT
    G = len(groups)

    # State: dp[i][b] = (max_utility, cost_at_max_utility)
    # Inisialisasi: utility=0, cost=0 (null loadout)
    NEG_INF = float("-inf")
    dp: list[list[tuple[float, int]]] = [
        [(0.0, 0) for _ in range(W + 1)] for _ in range(G + 1)
    ]
    # choice[i][b]: index item yang dipilih di grup i pada slot b (None = skip)
    choice: list[list[Optional[int]]] = [[None] * (W + 1) for _ in range(G + 1)]

    # ── Forward pass ────────────────────────────────────────────────────────
    for i, group in enumerate(groups, start=1):
        for b in range(W + 1):
            # Default: skip grup i → ambil state dari grup sebelumnya
            dp[i][b]     = dp[i - 1][b]
            choice[i][b] = None

            prev_util, prev_cost = dp[i - 1][b]

            for j, (cost_j, util_j, _) in enumerate(group):
                w_j = cost_j // UNIT
                if w_j > b:
                    continue  # item tidak muat

                prev_util_here, prev_cost_here = dp[i - 1][b - w_j]
                candidate_util = prev_util_here + util_j
                candidate_cost = prev_cost_here + cost_j

                current_util, _ = dp[i][b]
                if candidate_util > current_util:
                    dp[i][b]     = (candidate_util, candidate_cost)
                    choice[i][b] = j

    # ── Objective evaluation across all terminal budget slots ───────────────
    # Untuk setiap slot b, hitung adjusted objective dengan penalti save.
    # Ini menggantikan "langsung backtrack dari dp[G][W]".
    best_obj  = NEG_INF
    best_slot = W  # fallback: slot terbesar

    for b in range(W + 1):
        util_b, cost_b = dp[G][b]
        if util_b == 0.0 and cost_b == 0:
            continue  # slot kosong (tidak ada item yang terpilih)
        # save_violation = max(0, total_cost + save_target − budget)
        violation = max(0, cost_b + save_target - budget)
        obj       = util_b - lam * violation
        if obj > best_obj:
            best_obj  = obj
            best_slot = b

    # ── Backward pass dari best_slot ────────────────────────────────────────
    selected: list[Optional[object]] = [None] * G
    b = best_slot
    for i in range(G, 0, -1):
        j = choice[i][b]
        if j is not None:
            cost_j, util_j, ref_j = groups[i - 1][j]
            selected[i - 1] = ref_j
            b -= cost_j // UNIT

    return selected

def optimize_loadout(
    ctx: GameContext,
    save_penalty_lambda: float = 0.05,
) -> Loadout:
 
    effective_budget = ctx.effective_budget()
    reserve_floor = 400
    spending_cap  = effective_budget - reserve_floor

    # ── Tahap 1: Hitung utility semua weapon ─────────────────────────────
    all_scored: list[ScoredWeapon] = []
    for w in ALL_WEAPONS:
        util, bd = compute_utility(w, ctx)
        all_scored.append(ScoredWeapon(weapon=w, utility=util, breakdown=bd))

    # ── Tahap 2: Bangun grup ─────────────────────────────────────────────
    g0, g1, g2 = _build_groups(ctx, all_scored, spending_cap)

    # Jika tidak ada primary yang muat spending_cap, relax reserve_floor
    if not g0:
        spending_cap = effective_budget
        g0, g1, g2  = _build_groups(ctx, all_scored, spending_cap)

    if not g0:
        return Loadout()   # Budget tidak cukup untuk weapon apapun

    # ── Tahap 3: Jalankan MCKP dengan soft save constraint ──────────────
    groups: list[list[tuple[int, float, object]]] = [
        [(c, u, ref) for c, u, ref in g0],  # G0: primary
        [(c, u, ref) for c, u, ref in g1],  # G1: armor
        [(c, u, ref) for c, u, ref in g2],  # G2: sidearm
    ]
    selected = dp_mckp_soft_save(
        groups,
        budget      = effective_budget,
        save_target = ctx.save_target,
        lam         = save_penalty_lambda,
    )

    # ── Tahap 4: Rekonstruksi Loadout dari hasil backtrack ───────────────
    loadout = Loadout()

    # G0 → primary
    primary_ref = selected[0]
    if primary_ref is not None:
        loadout.primary = primary_ref  # ScoredWeapon

    # G1 → armor
    armor_ref = selected[1]
    if armor_ref is not None:
        armor_name, armor_cost = armor_ref  # tuple (str|None, int)
        loadout.armor      = armor_name
        loadout.armor_cost = armor_cost

    # G2 → sidearm (None jika non-sniper atau tidak ada pilihan)
    sidearm_ref = selected[2]
    if sidearm_ref is not None:
        # Sidearm hanya ditampilkan jika primary adalah sniper
        primary_is_sniper = (
            loadout.primary is not None
            and loadout.primary.weapon.weapon_type in NEEDS_SIDEARM
        )
        if primary_is_sniper:
            loadout.sidearm = sidearm_ref  # ScoredWeapon

    return loadout


# ════════════════════════════════════════════════════════════
# OUTPUT — FIX STRUKTURAL: tampilkan SEMUA breakdown termasuk
# ability_mult, combo_mult, role_mult, enemy, game state
# ════════════════════════════════════════════════════════════

def print_loadout(loadout: Loadout, ctx: GameContext) -> None:
    W = 66
    print("═" * W)
    print(f"  VALORANT LOADOUT OPTIMIZER  v7")
    print("═" * W)
    print(f"  Agent  : {ctx.agent.value.upper():<14}  Map    : {ctx.map_name.value.upper()}")
    print(f"  Sisi   : {ctx.side.value.upper():<14}  Round  : {ctx.round_type.value.upper()}")
    print(f"  Budget : {ctx.budget:,} cr        Save target: {ctx.save_target:,} cr")
    print(f"  HS Rate: {ctx.player_hs_rate:.0%}             Aggression : {ctx.player_aggression:.0%}")
    meta = AGENT_META.get(ctx.agent)
    if meta:
        print(f"  Role   : {meta.role.value.upper():<14}  "
              f"Mobility:{meta.has_mobility}  "
              f"Info:{meta.has_info_ability}  "
              f"Hold:{meta.holds_angle}")
    print("─" * W)

    if loadout.primary:
        p  = loadout.primary
        bd = p.breakdown
        print(f"\n  [PRIMARY]  {p.weapon.name}  ({p.weapon.weapon_type.value.upper()})")
        print(f"    Biaya    : {p.weapon.cost:,} cr")
        print(f"    Utilitas : {p.utility:.1f}")
        print(f"    Base     : {bd.get('base_score',0):.1f}  "
              f"DPS:{bd.get('dps_efektif',0):.1f}  "
              f"HS:{bd.get('hs_bonus',0):.1f}  "
              f"RangeFit:{bd.get('range_fit',0):.2f}")
        # FIX: tampilkan SEMUA multiplier (ability, combo, role, enemy, game)
        print(f"    Multiplier breakdown:")
        print(f"      ability_mult  : ×{bd.get('ability_mult',1):.4f}  "
              f"(ability rules bonus: +{bd.get('ability_synergy',0):.4f})")
        print(f"      combo_mult    : ×{bd.get('combo_mult',1):.4f}  "
              f"(cross-agent bonus: +{bd.get('combo_bonus',0):.4f})")
        print(f"      role_mult     : ×{bd.get('role_mult',1):.4f}  "
              f"(role coverage gap)")
        print(f"      counter_mult  : ×{bd.get('counter_mult',1):.4f}  "
              f"(vs dominant enemy: {bd.get('dominant_enemy','?')})")
        print(f"      eco_mult      : ×{bd.get('eco_mult',1):.2f}    "
              f"(enemy eco pressure: {bd.get('eco_pressure',0):.2f})")
        print(f"      game_mult     : ×{bd.get('game_mult',1):.4f}  "
              f"(momentum:{bd.get('momentum',0):.2f} crit:{bd.get('criticality',0):.2f})")
        print(f"      round_mult    : ×{bd.get('round_mult',1):.2f}    "
              f"side_mult:×{bd.get('side_mult',1):.2f}    "
              f"save_mult:×{bd.get('save_mult',1):.3f}")
    else:
        print(f"\n  [PRIMARY]  — tidak ada (budget tidak cukup)")

    if loadout.armor:
        hp = 25 if loadout.armor == "Light Shield" else 50
        print(f"\n  [ARMOR]    {loadout.armor}  (+{hp} HP)  {loadout.armor_cost:,} cr")
    else:
        print(f"\n  [ARMOR]    — tidak dibeli")

    if loadout.sidearm:
        s = loadout.sidearm
        print(f"\n  [SIDEARM]  {s.weapon.name}  (sniper backup)  {s.weapon.cost:,} cr")
    else:
        if loadout.primary and loadout.primary.weapon.weapon_type in NEEDS_SIDEARM:
            print(f"\n  [SIDEARM]  Classic (gratis)")
        else:
            print(f"\n  [SIDEARM]  — tidak dibutuhkan")

    total   = loadout.total_cost()
    savings = ctx.budget - total
    pct     = (savings / ctx.budget * 100) if ctx.budget > 0 else 0
    violation    = max(0, total + ctx.save_target - ctx.budget)
    raw_utility  = loadout.total_utility()
    adj_utility  = round(raw_utility - 0.05 * violation, 2)
    print("\n" + "─" * W)
    print(f"  Pengeluaran : {total:,} cr  |  Simpan: {savings:,} cr ({pct:.0f}%)")
    if ctx.save_target > 0:
        if violation > 0:
            print(f"  Save target : {ctx.save_target:,} cr  |  ⚠ Violation: {violation:,} cr "
                  f"(penalty: {0.05 * violation:.2f})")
        else:
            print(f"  Save target : {ctx.save_target:,} cr  |  ✓ Terpenuhi (surplus {-violation:,} cr)")
        print(f"  Utilitas    : {raw_utility:.1f} (adjusted: {adj_utility:.1f})")
    else:
        print(f"  Utilitas    : {raw_utility:.1f}")
    print("═" * W)
    print()

# TEST CASES


# ════════════════════════════════════════════════════════════
# SKENARIO
# ════════════════════════════════════════════════════════════

# if __name__ == "__main__":

#     # ── Skenario 1: Jett di Breeze, full buy, defender
#     # Ekspektasi: Operator (ability×sniper bonus dari has_mobility)
#     ctx1 = GameContext(
#         agent=Agent.JETT, map_name=Map.BREEZE,
#         round_type=RoundType.FULL_BUY, side=Side.DEFENDER,
#         budget=5900,
#         player_accuracy=0.72, player_hs_rate=0.35, player_aggression=0.25,
#         enemy_has_armor=True, enemy_full_buy=True, save_target=0,
#     )
#     print_loadout(optimize_loadout(ctx1), ctx1)

#     # ── Skenario 2: Neon di Bind, eco, attacker
#     # Ekspektasi: Stinger/Spectre (has_mobility → SMG boost, budget terbatas)
#     ctx2 = GameContext(
#         agent=Agent.NEON, map_name=Map.BIND,
#         round_type=RoundType.ECO, side=Side.ATTACKER,
#         budget=2000,
#         player_accuracy=0.62, player_hs_rate=0.18, player_aggression=0.85,
#         enemy_has_armor=True, enemy_full_buy=True, save_target=1600,
#     )
#     print_loadout(optimize_loadout(ctx2), ctx2)

#     # ── Skenario 3: Sova di Ascent, half buy, attacker
#     # Ekspektasi: Guardian/Bulldog (has_info_ability → rifle boost)
#     ctx3 = GameContext(
#         agent=Agent.SOVA, map_name=Map.ASCENT,
#         round_type=RoundType.HALF_BUY, side=Side.ATTACKER,
#         budget=3200,
#         player_accuracy=0.68, player_hs_rate=0.22, player_aggression=0.45,
#         enemy_has_armor=True, enemy_full_buy=False, save_target=800,
#     )
#     print_loadout(optimize_loadout(ctx3), ctx3)

#     # ── Skenario 4: Raze di Bind, pistol round
#     # Ekspektasi: Sheriff atau Bucky (pistol round → hanya pistol/shotgun eligible)
#     ctx4 = GameContext(
#         agent=Agent.RAZE, map_name=Map.BIND,
#         round_type=RoundType.PISTOL, side=Side.ATTACKER,
#         budget=800,
#         player_accuracy=0.65, player_hs_rate=0.28, player_aggression=0.70,
#         enemy_has_armor=False, enemy_full_buy=False, save_target=0,
#     )
#     print_loadout(optimize_loadout(ctx4), ctx4)

#     # ── Skenario 5: Jett+Viper cross-combo di Breeze, full buy
#     # Ekspektasi: Operator dengan combo_bonus tinggi (frozenset Jett+Viper = +0.18 sniper)
#     team5 = TeamState(players=[
#         PlayerState(agent=Agent.JETT,      credits=5900, accuracy=0.72, aggression=0.30),
#         PlayerState(agent=Agent.VIPER,     credits=4200, accuracy=0.68, aggression=0.35),
#         PlayerState(agent=Agent.SOVA,      credits=3900, accuracy=0.65, aggression=0.45),
#         PlayerState(agent=Agent.KILLJOY,   credits=3200, accuracy=0.60, aggression=0.30),
#         PlayerState(agent=Agent.BRIMSTONE, credits=4000, accuracy=0.62, aggression=0.40),
#     ])
#     enemy5 = EnemyState()
#     enemy5.record_round(EnemyRoundRecord(
#         round_number=7,
#         weapons_seen=["Vandal", "Phantom", "Phantom", "Guardian", "Spectre"],
#         armor_seen=["Heavy Shield"] * 5,
#         round_won=False, enemy_kills=2
#     ))
#     ctx_jett = GameContext(
#         agent=Agent.JETT, map_name=Map.BREEZE,
#         round_type=RoundType.FULL_BUY, side=Side.DEFENDER,
#         budget=5900,
#         player_accuracy=0.72, player_hs_rate=0.35, player_aggression=0.25,
#         enemy_has_armor=True, enemy_full_buy=True, save_target=0,
#         team_state=team5, enemy_state=enemy5,
#         game_state=GameState(
#             round_number=8, score_team=4, score_enemy=3,
#             attacker_streak=0, defender_streak=2,
#             recent_performance_team=[0.7, 0.8],
#             recent_performance_enemy=[0.4, 0.5],
#         ),
#         active_player_index=0,
#     )
#     print("=== Skenario 5: Jett+Viper Combo (cross-agent synergy) ===")
#     print_loadout(optimize_loadout(ctx_jett), ctx_jett)

#     # ════════════════════════════════════════════════════════════
#     # VERIFIKASI MCKP v6: Buktikan DP menemukan optimal melalui
#     # state transitions, BUKAN pre-enumerasi kombinasi.
#     #
#     # Konteks: Jett, Breeze, full buy, defender, budget 3600 cr
#     #
#     # MCKP memproses tiga grup secara berurutan dalam satu tabel DP:
#     #
#     #   Grup G0 (Primary, ~13 weapon eligible):
#     #     DP mengisi dp[1][b] dengan weapon terbaik per budget slot b
#     #     tanpa menggabungkannya ke armor/sidearm terlebih dahulu.
#     #
#     #   Grup G1 (Armor, 3 pilihan):
#     #     DP mengisi dp[2][b] = max(skip armor, best armor yang muat
#     #     di sisa budget setelah primary di dp[1]).
#     #     Trade-off: Outlaw(2400)+Light Shield(400) vs Outlaw(2400)+no armor
#     #     diselesaikan di sini, bukan oleh logika greedy terpisah.
#     #
#     #   Grup G2 (Sidearm, pistols+null):
#     #     DP mengisi dp[3][b] = max(skip sidearm, best sidearm yang muat
#     #     di sisa budget setelah primary+armor di dp[2]).
#     #     Null item (Classic gratis) selalu tersedia sebagai fallback sniper.
#     #
#     # Backtracking dari dp[3][90] → dp[0][b*] merekonstruksi pilihan
#     # tanpa pernah menghitung produk kartesius G0×G1×G2 secara eksplisit.
#     #
#     # Hasil yang diharapkan sama dengan v5 (optimal substructure terpenuhi),
#     # tapi dicapai melalui 3 × 90 = 270 state, bukan 342 kombinasi flat.
#     # ════════════════════════════════════════════════════════════
#     print("=" * 66)
#     print("  VERIFIKASI MCKP v7 — Soft Save-Target Constraint Demo")
#     print("=" * 66)

#     # Konteks: Jett, Breeze, full buy, budget 3600, save_target 1000
#     # Hard constraint (v6) → spending_cap = 3600 − 1000 = 2600 cr
#     #   Outlaw (2400) + Light Shield (400) = 2800 > spending_cap → diblokir
#     # Soft constraint (v7, lam=0.05) →
#     #   Option A: Marshal (950) + Heavy Shield (1000) = 1950,  violation = 0
#     #   Option B: Outlaw (2400) + Light Shield (400)  = 2800,  violation = 200
#     #   DP memilih berdasarkan: utility − 0.05 × violation
#     ctx_verify = GameContext(
#         agent=Agent.JETT, map_name=Map.BREEZE,
#         round_type=RoundType.FULL_BUY, side=Side.DEFENDER,
#         budget=3600,
#         player_accuracy=0.72, player_hs_rate=0.35, player_aggression=0.25,
#         enemy_has_armor=True, enemy_full_buy=True, save_target=1000,
#     )

#     all_scored_v = [
#         ScoredWeapon(weapon=w, utility=compute_utility(w, ctx_verify)[0],
#                      breakdown=compute_utility(w, ctx_verify)[1])
#         for w in ALL_WEAPONS
#     ]

#     eff_budget_v  = ctx_verify.effective_budget()
#     reserve_v     = 400   # v7: flat minimal, bukan max(save_target, 400)
#     spending_cap_v = eff_budget_v - reserve_v

#     g0_v, g1_v, g2_v = _build_groups(ctx_verify, all_scored_v, spending_cap_v)

#     print(f"\n  Effective budget : {eff_budget_v:,} cr")
#     print(f"  Save target      : {ctx_verify.save_target:,} cr  (SOFT — not a hard cap)")
#     print(f"  Spending cap     : {spending_cap_v:,} cr  (reserve only {reserve_v} cr)")
#     print(f"  Lambda (λ)       : 0.05")
#     print(f"  |G0| primary     : {len(g0_v)} weapon eligible")
#     print(f"  |G1| armor       : {len(g1_v)} pilihan")
#     print(f"  |G2| sidearm     : {len(g2_v)} pilihan (pistols + null)")
#     print(f"\n  Total state DP   : G × (B/UNIT) = 3 × {eff_budget_v//UNIT} = {3 * (eff_budget_v//UNIT)}")

#     top5_primary = sorted(g0_v, key=lambda x: x[1], reverse=True)[:5]
#     print(f"\n  Top-5 primary utility (individual, sebelum DP):")
#     for cost, util, sw in top5_primary:
#         print(f"    {sw.weapon.name:<12}  cost={cost:>5,} cr  utility={util:>8.2f}")

#     # Demo manual: tunjukkan perbandingan Option A vs Option B
#     print(f"\n  Perbandingan opsi (ilustrasi soft constraint):")
#     sniper_costs = {sw.weapon.name: (sw.weapon.cost, sw.utility)
#                     for _, _, sw in g0_v if sw.weapon.weapon_type == WeaponType.SNIPER}
#     armor_map = {name: cost for name, cost, _ in ARMOR_GROUP if name}
#     for sname, (scost, sutil) in sniper_costs.items():
#         for aname, acost in armor_map.items():
#             total_c = scost + acost
#             violation_c = max(0, total_c + ctx_verify.save_target - ctx_verify.budget)
#             adj = sutil + (acost / 1000) * 45.0 - 0.05 * violation_c
#             vflag = f"violation={violation_c:,}" if violation_c > 0 else "no violation"
#             print(f"    {sname} + {aname:<14}: cost={total_c:,}  adj_util={adj:>8.2f}  ({vflag})")

#     # Jalankan DP
#     groups_v: list[list[tuple[int, float, object]]] = [
#         [(c, u, ref) for c, u, ref in g0_v],
#         [(c, u, ref) for c, u, ref in g1_v],
#         [(c, u, ref) for c, u, ref in g2_v],
#     ]
#     selected_v = dp_mckp_soft_save(groups_v, eff_budget_v,
#                                    save_target=ctx_verify.save_target, lam=0.05)

#     primary_sel = selected_v[0]
#     armor_sel   = selected_v[1]
#     sidearm_sel = selected_v[2]

#     p_name = primary_sel.weapon.name if primary_sel else "—"
#     p_cost = primary_sel.weapon.cost if primary_sel else 0
#     p_util = primary_sel.utility     if primary_sel else 0.0
#     a_name = armor_sel[0]            if armor_sel else None
#     a_cost = armor_sel[1]            if armor_sel else 0
#     a_util = (a_cost / 1000) * 45.0
#     s_name = sidearm_sel.weapon.name if sidearm_sel else "—"
#     s_cost = sidearm_sel.weapon.cost if sidearm_sel else 0
#     s_util = sidearm_sel.utility * 0.35 if sidearm_sel else 0.0
#     total_cost_v = p_cost + a_cost + s_cost
#     total_util_v = round(p_util + a_util + s_util, 2)
#     violation_v  = max(0, total_cost_v + ctx_verify.save_target - ctx_verify.budget)
#     adj_util_v   = round(total_util_v - 0.05 * violation_v, 2)
#     is_sniper_v  = primary_sel and primary_sel.weapon.weapon_type in NEEDS_SIDEARM
#     sidearm_display_v = s_name if is_sniper_v else "(non-sniper, tidak diperlukan)"

#     print(f"\n  MCKP v7 — Hasil pilihan (soft save, λ=0.05):")
#     print(f"    Primary  : {p_name:<12}  cost={p_cost:>5,} cr  utility={p_util:>8.2f}")
#     print(f"    Armor    : {(a_name or 'no armor'):<12}  cost={a_cost:>5,} cr  utility={a_util:>8.2f}")
#     print(f"    Sidearm  : {sidearm_display_v}")
#     print(f"    ─────────────────────────────────────────────────")
#     print(f"    Total cost     : {total_cost_v:,} cr")
#     print(f"    Raw utility    : {total_util_v:.2f}")
#     print(f"    Save violation : {violation_v:,} cr  (penalty: {0.05*violation_v:.2f})")
#     print(f"    Adj utility    : {adj_util_v:.2f}  ← DP objective yang dimaksimalkan")
#     print()

#     print("\n" + "═"*66)
#     print("  EXECUTING 20 COMPREHENSIVE TEST CASES")
#     print("═"*66 + "\n")

#     test_cases = []

#     # ── CATEGORY 1: PISTOL & ECO ROUNDS ────────────────────────────────────
    
#     test_cases.append((
#         "TC 1: Standard Pistol Round - Controller holding angle",
#         GameContext(
#             agent=Agent.OMEN, map_name=Map.ASCENT, round_type=RoundType.PISTOL, side=Side.DEFENDER,
#             budget=800, player_accuracy=0.60, player_hs_rate=0.20, player_aggression=0.30,
#             enemy_has_armor=False, enemy_full_buy=False, save_target=0
#         )
#     ))

#     test_cases.append((
#         "TC 2: Aggressive Pistol Round - Duelist entry",
#         GameContext(
#             agent=Agent.REYNA, map_name=Map.BIND, round_type=RoundType.PISTOL, side=Side.ATTACKER,
#             budget=800, player_accuracy=0.65, player_hs_rate=0.25, player_aggression=0.85,
#             enemy_has_armor=False, enemy_full_buy=False, save_target=0
#         )
#     ))

#     test_cases.append((
#         "TC 3: Hard Eco - Jett saving for Operator next round",
#         GameContext(
#             agent=Agent.JETT, map_name=Map.BREEZE, round_type=RoundType.ECO, side=Side.DEFENDER,
#             budget=2200, player_accuracy=0.70, player_hs_rate=0.30, player_aggression=0.40,
#             enemy_has_armor=True, enemy_full_buy=True, save_target=4700 # Wants 4700 next round
#         )
#     ))

#     test_cases.append((
#         "TC 4: Eco Rush - Neon on CQC Map",
#         GameContext(
#             agent=Agent.NEON, map_name=Map.SPLIT, round_type=RoundType.ECO, side=Side.ATTACKER,
#             budget=1500, player_accuracy=0.50, player_hs_rate=0.15, player_aggression=0.90,
#             enemy_has_armor=True, enemy_full_buy=True, save_target=0
#         )
#     ))

#     # ── CATEGORY 2: HALF BUYS & SPECIFIC MECHANICS ──────────────────────────

#     test_cases.append((
#         "TC 5: Half Buy - Info Initiator synergy (Sova)",
#         GameContext(
#             agent=Agent.SOVA, map_name=Map.HAVEN, round_type=RoundType.HALF_BUY, side=Side.ATTACKER,
#             budget=2500, player_accuracy=0.68, player_hs_rate=0.22, player_aggression=0.45,
#             enemy_has_armor=True, enemy_full_buy=False, save_target=1000
#         )
#     ))

#     test_cases.append((
#         "TC 6: Half Buy - Flash & Sustain Synergy (Phoenix)",
#         GameContext(
#             agent=Agent.PHOENIX, map_name=Map.PEARL, round_type=RoundType.HALF_BUY, side=Side.ATTACKER,
#             budget=2400, player_accuracy=0.60, player_hs_rate=0.20, player_aggression=0.80,
#             enemy_has_armor=True, enemy_full_buy=False, save_target=500
#         )
#     ))

#     test_cases.append((
#         "TC 7: High HS Rate Player - Checking Headshot bias (Guardian/Sheriff)",
#         GameContext(
#             agent=Agent.FADE, map_name=Map.ASCENT, round_type=RoundType.HALF_BUY, side=Side.DEFENDER,
#             budget=3000, player_accuracy=0.75, player_hs_rate=0.55, player_aggression=0.40,
#             enemy_has_armor=True, enemy_full_buy=True, save_target=0
#         )
#     ))

#     test_cases.append((
#         "TC 8: Low Accuracy LMG Bias - Controller with burst window",
#         GameContext(
#             agent=Agent.BRIMSTONE, map_name=Map.BIND, round_type=RoundType.FULL_BUY, side=Side.DEFENDER,
#             budget=4000, player_accuracy=0.35, player_hs_rate=0.10, player_aggression=0.60,
#             enemy_has_armor=True, enemy_full_buy=True, save_target=0
#         )
#     ))

#     # ── CATEGORY 3: STANDARD FULL BUYS & MAP RANGE ──────────────────────────

#     test_cases.append((
#         "TC 9: Full Buy - Standard Anchor Sentinel",
#         GameContext(
#             agent=Agent.KILLJOY, map_name=Map.ASCENT, round_type=RoundType.FULL_BUY, side=Side.DEFENDER,
#             budget=5000, player_accuracy=0.65, player_hs_rate=0.25, player_aggression=0.30,
#             enemy_has_armor=True, enemy_full_buy=True, save_target=0
#         )
#     ))

#     test_cases.append((
#         "TC 10: Full Buy - Sniper Mobility Defender",
#         GameContext(
#             agent=Agent.JETT, map_name=Map.BREEZE, round_type=RoundType.FULL_BUY, side=Side.DEFENDER,
#             budget=7000, player_accuracy=0.75, player_hs_rate=0.35, player_aggression=0.30,
#             enemy_has_armor=True, enemy_full_buy=True, save_target=0
#         )
#     ))

#     # ── CATEGORY 4: TEAM DYNAMICS & CROSS-AGENT COMBOS ──────────────────────

#     team_jett_viper = TeamState(players=[
#         PlayerState(agent=Agent.JETT, credits=6000), PlayerState(agent=Agent.VIPER, credits=5000),
#         PlayerState(agent=Agent.SOVA, credits=4000), PlayerState(agent=Agent.KILLJOY, credits=4000),
#         PlayerState(agent=Agent.BRIMSTONE, credits=4000)
#     ])
#     test_cases.append((
#         "TC 11: Cross-Agent Combo - Jett + Viper (Sniper Boost)",
#         GameContext(
#             agent=Agent.JETT, map_name=Map.ICEBOX, round_type=RoundType.FULL_BUY, side=Side.ATTACKER,
#             budget=6000, team_state=team_jett_viper, active_player_index=0
#         )
#     ))

#     team_neon_fade = TeamState(players=[
#         PlayerState(agent=Agent.NEON, credits=4000), PlayerState(agent=Agent.FADE, credits=5000),
#         PlayerState(agent=Agent.OMEN, credits=4000), PlayerState(agent=Agent.CYPHER, credits=4000),
#         PlayerState(agent=Agent.SOVA, credits=4000)
#     ])
#     test_cases.append((
#         "TC 12: Cross-Agent Combo - Neon + Fade (SMG/Shotgun Boost)",
#         GameContext(
#             agent=Agent.NEON, map_name=Map.LOTUS, round_type=RoundType.FULL_BUY, side=Side.ATTACKER,
#             budget=4000, team_state=team_neon_fade, active_player_index=0
#         )
#     ))

#     # Role Gap: Team has 4 Duelists, missing Controller/Sentinel. Sova is Initiator.
#     team_bad_roles = TeamState(players=[
#         PlayerState(agent=Agent.REYNA, credits=5000), PlayerState(agent=Agent.JETT, credits=5000),
#         PlayerState(agent=Agent.PHOENIX, credits=5000), PlayerState(agent=Agent.NEON, credits=5000),
#         PlayerState(agent=Agent.SOVA, credits=5000)
#     ])
#     test_cases.append((
#         "TC 13: Role Gap Coverage - Initiator filling gaps",
#         GameContext(
#             agent=Agent.SOVA, map_name=Map.ASCENT, round_type=RoundType.FULL_BUY, side=Side.ATTACKER,
#             budget=5000, team_state=team_bad_roles, active_player_index=4
#         )
#     ))

#     # Drop Budget: Player broke (1500), but teammate has 9000 and can drop
#     team_sugar_daddy = TeamState(
#         players=[PlayerState(agent=Agent.OMEN, credits=1500), PlayerState(agent=Agent.REYNA, credits=9000)],
#         can_drop={1: [0]}, # Reyna (index 1) can drop to Omen (index 0)
#         reserve_floor=1000
#     )
#     test_cases.append((
#         "TC 14: Drop Budget - Broke player gets funded by teammate",
#         GameContext(
#             agent=Agent.OMEN, map_name=Map.BIND, round_type=RoundType.FULL_BUY, side=Side.DEFENDER,
#             budget=1500, team_state=team_sugar_daddy, active_player_index=0
#         )
#     ))

#     # ── CATEGORY 5: ENEMY STATE & COUNTERS ──────────────────────────────────

#     enemy_snipers = EnemyState()
#     enemy_snipers.record_round(EnemyRoundRecord(
#         round_number=5, weapons_seen=["Operator", "Marshal", "Outlaw"], armor_seen=["Heavy Shield"]*3, round_won=True
#     ))
#     test_cases.append((
#         "TC 15: Enemy Counter - Enemy dominantly using Snipers",
#         GameContext(
#             agent=Agent.RAZE, map_name=Map.BREEZE, round_type=RoundType.FULL_BUY, side=Side.ATTACKER,
#             budget=5000, enemy_state=enemy_snipers, player_aggression=0.8
#         )
#     ))

#     enemy_broke = EnemyState(estimated_credits=[1500]*5)
#     test_cases.append((
#         "TC 16: Enemy Eco Pressure - Enemy is completely broke (Downgrade trigger)",
#         GameContext(
#             agent=Agent.VIPER, map_name=Map.SPLIT, round_type=RoundType.FULL_BUY, side=Side.DEFENDER,
#             budget=8000, enemy_state=enemy_broke
#         )
#     ))

#     enemy_rushers = EnemyState()
#     enemy_rushers.record_round(EnemyRoundRecord(
#         round_number=3, weapons_seen=["Stinger", "Spectre", "Judge", "Bucky"], armor_seen=["Light Shield"]*4, round_won=True
#     ))
#     test_cases.append((
#         "TC 17: Enemy Counter - Enemy dominantly rushing with SMG/Shotgun",
#         GameContext(
#             agent=Agent.CYPHER, map_name=Map.ASCENT, round_type=RoundType.FULL_BUY, side=Side.DEFENDER,
#             budget=5000, enemy_state=enemy_rushers
#         )
#     ))

#     # ── Run all test cases ───────────────────────────────────────────────────
#     for label, tc_ctx in test_cases:
#         print(f"  ▶ {label}")
#         print_loadout(optimize_loadout(tc_ctx), tc_ctx)