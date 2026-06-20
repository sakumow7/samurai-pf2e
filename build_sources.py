#!/usr/bin/env python3
"""Generate all PF2e _source JSON for the Samurai CLASS ARCHETYPE module.

Unlike the Gunbreaker (a full class), the Samurai is a PF2e *class archetype*:
a Dedication feat plus follow-up archetype feats that any class (typically a
Fighter) selects in its class-feat slots. This mirrors how official class
archetypes (e.g. the various multiclass-style and true class archetypes) are
modeled in foundryvtt/pf2e v13-dev:

  * The Dedication is a feat with category "class" and trait "dedication"
    (plus "archetype" + our "samurai" trait). It grants the resource pools and
    the entry-level mechanics via GrantItem + ActiveEffectLike on the *actor*.
  * Subsequent archetype feats carry the "archetype" + "samurai" traits and a
    prerequisite line naming the Samurai Dedication, exactly like real feats.
  * Auto-granted sub-pieces (combo strikes, Iaijutsu, Continuation/Kaeshi
    follow-ups) live in the samurai-class pack and are handed out by GrantItem
    from the feat that unlocks them, with level predicates where a feat unlocks
    several tiers at once.

Resources: two custom pools on the actor, added by the module script and by an
ActiveEffectLike override on the Dedication:
  * system.resources.sen   {value:0, max:3}  -- spent on Iaijutsu
  * system.resources.kenki {value:0, max:10} -- spent on Hissatsu

Damage is PF2e-native dice with level scaling (no FFXIV potency). IDs are
deterministic from a slug so cross-links stay valid across rebuilds.
"""
import json, hashlib, pathlib

ROOT = pathlib.Path(__file__).parent
SRC = ROOT / "packs" / "_source"
PUB = {"license": "OGL", "remaster": True, "title": "FFXIV Samurai (homebrew)"}

MODID = "samurai-pf2e"

def sid(slug):
    h = hashlib.sha1(("sam-"+slug).encode()).hexdigest()
    return ''.join(c for c in h if c.isalnum())[:16]

def U(pack, slug, label):
    return f"@UUID[Compendium.{MODID}.{pack}.Item.{sid(slug)}]{{{label}}}"

ITEMS = {"samurai-class": [], "samurai-feats": [], "samurai-effects": []}
def add(pack, doc): ITEMS[pack].append(doc)

def shell(slug, name, itype, img, system):
    return {"_id": sid(slug), "name": name, "type": itype, "img": img,
            "system": system, "folder": None, "sort": 0,
            "ownership": {"default": 0}, "flags": {}}

def D(html): return {"value": html, "gm": ""}
def T(vals, rarity="common"): return {"value": vals, "rarity": rarity}

EFFUUID = lambda s: f"Compendium.{MODID}.samurai-effects.Item.{sid(s)}"
CLSUUID = lambda s: f"Compendium.{MODID}.samurai-class.Item.{sid(s)}"

# --- inline automation helpers (identical idiom to Gunbreaker) ---
def dmg(formula, dtype="slashing"):
    return f"@Damage[{formula}[{dtype}]]"

def dmg_persistent(formula, dtype="bleed"):
    return f"@Damage[({formula}[persistent,{dtype}])]"

def check_save(kind="reflex"):
    return f"@Check[type:{kind}|dc:resolve(@actor.attributes.classDC.value)|basic:true]"

def apply_link(effect_slug, label="Apply Effect"):
    return f"@UUID[{EFFUUID(effect_slug)}]{{{label}}}"

def autobox(*, damage=None, dtype="slashing", save=None, persistent=None,
            pdtype="bleed", apply_effects=None, sen=None, kenki=None):
    parts = []
    if damage:
        parts.append(f"<p><strong>Damage:</strong> {dmg(damage, dtype)}"
                     + (f" &mdash; {check_save(save)}" if save else "") + "</p>")
    if persistent:
        parts.append(f"<p><strong>Persistent:</strong> {dmg_persistent(persistent, pdtype)}</p>")
    if apply_effects:
        links = " ".join(apply_link(s, l) for s, l in apply_effects)
        parts.append(f"<p><strong>Apply:</strong> {links}</p>")
    if sen is not None:
        sign = "Spend" if sen < 0 else "Build"
        parts.append(f"<p><strong>Sen:</strong> {sign} {abs(sen)} "
                     f"(adjusted automatically when this is used).</p>")
    if kenki is not None:
        sign = "Spend" if kenki < 0 else "Gain"
        parts.append(f"<p><strong>Kenki:</strong> {sign} {abs(kenki)} "
                     f"(adjusted automatically when this is used).</p>")
    return "".join(parts)

ICON = {
 "slash":"icons/skills/melee/strike-sword-steel-yellow.webp",
 "katana":"icons/weapons/swords/katana-engraved-gold.webp",
 "iai":"icons/magic/light/explosion-star-glow-yellow.webp",
 "flower":"icons/magic/nature/plant-vines-flowers-red.webp",
 "snow":"icons/magic/water/snowflake-ice-blue-white.webp",
 "moon":"icons/magic/light/explosion-star-glow-blue.webp",
 "wind":"icons/magic/air/wind-tornado-funnel-blue.webp",
 "kenki":"icons/magic/fire/flame-burning-creature-skeleton.webp",
 "stance":"icons/skills/melee/strike-blade-katana-red.webp",
 "buff":"icons/magic/control/buff-flight-wings-runes-purple.webp",
 "meditate":"icons/magic/perception/third-eye-blue-red.webp",
 "rush":"icons/skills/movement/figure-running-gray.webp",
 "mastery":"icons/skills/melee/weapons-crossed-swords-yellow.webp",
 "guard":"icons/equipment/shield/heater-steel-worn-grey.webp"}

# Track auto-granted class sub-pieces (slug,name,level,img) for the folder.
CLASS_PIECE_GRANTS = []

# ---------------------------------------------------------------------------
# Helper: an auto-granted CLASS PIECE (combo strike / iaijutsu / follow-up).
# Lives in samurai-class; handed out by a feat's GrantItem.
# ---------------------------------------------------------------------------
def piece(slug, name, img, level, body, *, action="action", actions=1,
          rules=None, traits=None, auto=None, sen=None, kenki=None):
    if auto:
        if sen is not None: auto = {**auto, "sen": sen}
        if kenki is not None: auto = {**auto, "kenki": kenki}
        body = body + autobox(**auto)
    else:
        extra = {}
        if sen is not None: extra["sen"] = sen
        if kenki is not None: extra["kenki"] = kenki
        if extra: body = body + autobox(**extra)
    sysd = {"description": D(body), "level": {"value": level},
            "traits": T((traits or []) + ["samurai"]),
            "category": "classfeature", "actionType": {"value": action},
            "actions": {"value": actions}, "prerequisites": {"value": []},
            "publication": PUB, "rules": rules or []}
    doc = shell(slug, name, "feat", img, sysd)
    flags = {}
    if sen is not None: flags.setdefault(MODID, {})["sen"] = sen
    if kenki is not None: flags.setdefault(MODID, {})["kenki"] = kenki
    if flags: doc["flags"] = flags
    add("samurai-class", doc)
    CLASS_PIECE_GRANTS.append((slug, name, level, img))

# ---------------------------------------------------------------------------
# Helper: an ARCHETYPE FEAT (the things a Fighter selects).
# category "class"; traits archetype + samurai (+ dedication on the dedication).
# ---------------------------------------------------------------------------
def feat(slug, name, img, level, body, *, action="action", actions=1,
         rules=None, prereq=None, freq=None, traits=None, auto=None,
         sen=None, kenki=None, dedication=False):
    if auto:
        if sen is not None: auto = {**auto, "sen": sen}
        if kenki is not None: auto = {**auto, "kenki": kenki}
        body = body + autobox(**auto)
    else:
        extra = {}
        if sen is not None: extra["sen"] = sen
        if kenki is not None: extra["kenki"] = kenki
        if extra: body = body + autobox(**extra)
    ftraits = (traits or []) + ["archetype", "samurai"]
    if dedication: ftraits = ["dedication"] + ftraits
    # Dedication prereq line is auto-added to every non-dedication feat.
    pre = list(prereq or [])
    if not dedication:
        pre = [U('samurai-feats','samurai-dedication','Samurai Dedication')] + pre
    sysd = {"description": D(body), "level": {"value": level},
            "traits": T(ftraits),
            "category": "class", "actionType": {"value": action},
            "actions": {"value": actions},
            "prerequisites": {"value": pre},
            "publication": PUB, "rules": rules or []}
    if freq: sysd["frequency"] = freq
    doc = shell(slug, name, "feat", img, sysd)
    flags = {}
    if sen is not None: flags.setdefault(MODID, {})["sen"] = sen
    if kenki is not None: flags.setdefault(MODID, {})["kenki"] = kenki
    if flags: doc["flags"] = flags
    add("samurai-feats", doc)

def effect(slug, name, img, body, *, duration=None, badge=None, rules=None,
           traits=None, level=1):
    dur = duration or {"value":1,"unit":"rounds","sustained":False,"expiry":"turn-end"}
    sysd = {"description": D(body), "level": {"value": level},
            "traits": T(traits or ["samurai"]), "publication": PUB,
            "start": {"value":0,"initiative":None}, "duration": dur,
            "tokenIcon": {"show":True}, "badge": badge, "context": None,
            "rules": rules or []}
    add("samurai-effects", shell(slug, name, "effect", img, sysd))

# Rule helpers
def grant_class(slug, predicate=None):
    r = {"key":"GrantItem","uuid":CLSUUID(slug)}
    if predicate: r["predicate"] = predicate
    return r

def grant_eff(slug):
    return {"key":"GrantItem","uuid":EFFUUID(slug)}

def aelike(path, value, mode="upgrade"):
    return {"key":"ActiveEffectLike","mode":mode,"path":path,"value":value}

def roll_opt(option, domain="all"):
    return {"key":"RollOption","domain":domain,"option":option}

# =====================================================================
# DEDICATION (Level 2)
# =====================================================================
feat("samurai-dedication","Samurai Dedication",ICON["katana"],2,
 "<p>You have studied the iaijutsu arts of the distant East, channeling your "
 "blade-spirit into focused cuts. You become <strong>trained</strong> in the "
 "katana (gaining it if you lack access) and in your Samurai class DC (Key "
 "Ability: Strength or Dexterity).</p>"
 "<p>You gain two resource gauges, tracked on your sheet (Attributes tab):</p>"
 "<ul><li><strong>Sen</strong> (0&ndash;3): three blade-spirits built by your "
 "combo finishers and spent on "+U('samurai-feats','iaijutsu','Iaijutsu')+
 " techniques.</li>"
 "<li><strong>Kenki</strong> (0&ndash;10): a meter of martial momentum built by "
 "weaponskills and spent on "+U('samurai-feats','hissatsu-shinten','Hissatsu')+
 " arts.</li></ul>"
 "<p>You gain the "+U('samurai-class','iaijutsu-stance','Iaijutsu Stance')+
 " action and the basic combo opener "+U('samurai-class','hakaze',"Hakaze")+
 ", which builds Kenki and begins your Sen-building routes. You can use only "
 "Samurai actions for which you meet the requirements.</p>"
 "<p><strong>Special</strong> You cannot select another dedication feat until "
 "you have gained two other feats with the Samurai archetype trait.</p>",
 action="passive", actions=None, dedication=True,
 rules=[
   # Two resource pools on the actor.
   aelike("system.resources.sen", {"value":0,"max":3}, "override"),
   aelike("system.resources.kenki", {"value":0,"max":10}, "override"),
   # Katana training (martial proficiency in the katana specifically).
   {"key":"MartialProficiency","label":"Katana (Samurai)","slug":"sam-katana",
    "definition":["item:base:katana"],"value":1},
   # Entry pieces.
   grant_class('iaijutsu-stance'),
   grant_class('hakaze'),
 ])

# =====================================================================
# ENTRY CLASS PIECES (granted by the Dedication)
# =====================================================================
piece("iaijutsu-stance","Iaijutsu Stance",ICON["stance"],2,
 "<p><strong>Stance.</strong> You sheathe your katana and adopt the drawing "
 "posture, ready to unleash a focused cut. While in this stance you may use "
 +U('samurai-feats','iaijutsu','Iaijutsu')+" techniques (once you have that "
 "feat), and your katana Strikes that spend or build Sen gain a +1 circumstance "
 "bonus to damage rolls. Entering the stance is a single action; it lasts until "
 "you leave it or the encounter ends.</p>",
 action="action", actions=1, traits=["stance"],
 auto={"apply_effects":[("effect-iaijutsu-stance","Enter Iaijutsu Stance")]})

piece("hakaze","Hakaze",ICON["slash"],2,
 "<p><strong>Requirements</strong> Wielding a katana.</p>"
 "<p>The opening cut of every blade-route. Make a katana Strike. On a hit you "
 "<strong>gain 1 Kenki</strong> and the <em>Hakaze</em> combo effect, enabling "
 "both "+U('samurai-class','jinpu',"Jinpu")+" (Kenki route) and "
 +U('samurai-class','shifu',"Shifu")+" (Sen route) on your next action.</p>",
 rules=[grant_eff('effect-hakaze')], kenki=+1)

# =====================================================================
# COMBO ROUTES — granted by Blade Discipline (L4)
# FFXIV's two enders: Yukikaze (1 Sen) / Gekko+Kasha (Getsu+Ka). For a 3-count
# Sen pool we model three finishers each granting 1 Sen, reachable via the
# Jinpu/Shifu branch effects, so a full rotation banks up to 3 Sen.
# =====================================================================
feat("blade-discipline","Blade Discipline",ICON["slash"],4,
 "<p>You learn the flowing weaponskill routes that feed your gauges. You gain "
 "the following combo actions automatically:</p>"
 "<p><strong>Kenki route:</strong> "+U('samurai-class','jinpu',"Jinpu")+
 " &rarr; "+U('samurai-class','gekko',"Gekko")+" (builds 1 Sen).</p>"
 "<p><strong>Sen route:</strong> "+U('samurai-class','shifu',"Shifu")+
 " &rarr; "+U('samurai-class','kasha',"Kasha")+" (builds 1 Sen).</p>"
 "<p><strong>Thrust route:</strong> "+U('samurai-class','yukikaze',"Yukikaze")+
 ", a single-action finisher off "+U('samurai-class','hakaze',"Hakaze")+
 " that builds 1 Sen on its own.</p>"
 "<p>Each finisher also grants Kenki. Bonus damage on these strikes scales with "
 "your level. These actions are added to your sheet automatically.</p>",
 action="passive", actions=None,
 rules=[grant_class('jinpu'), grant_class('gekko'),
        grant_class('shifu'), grant_class('kasha'),
        grant_class('yukikaze')])

# Kenki route
piece("jinpu","Jinpu",ICON["slash"],4,
 "<p><strong>Requirements</strong> The <em>Hakaze</em> combo effect.</p>"
 "<p>Make a katana Strike. <strong>Combo bonus:</strong> on a hit, deal bonus "
 "slashing damage (<strong>1d6, +1d6 at 10th and 16th</strong>), gain 1 Kenki, "
 "and gain a +1 status bonus to damage rolls for 1 minute (the Jinpu fury). You "
 "gain the <em>Jinpu</em> effect, enabling "+U('samurai-class','gekko',"Gekko")+".</p>",
 rules=[grant_eff('effect-jinpu'),
        grant_eff('effect-jinpu-buff')],
 auto={"damage":"(1+floor((@actor.level-4)/6))d6"}, kenki=+1)

piece("gekko","Gekko",ICON["moon"],4,
 "<p><strong>Requirements</strong> The <em>Jinpu</em> combo effect.</p>"
 "<p>A heavy moonlit cut. Make a katana Strike. <strong>Combo bonus:</strong> "
 "on a hit, deal bonus slashing damage (<strong>2d6, +1d6 at 9th, 14th, 19th</strong>), "
 "the target is off-guard to you until your next turn, gain 1 Kenki, and "
 "<strong>build 1 Sen</strong>.</p>",
 auto={"damage":"(2+floor((@actor.level-4)/5))d6"}, sen=+1, kenki=+1)

# Sen route
piece("shifu","Shifu",ICON["slash"],4,
 "<p><strong>Requirements</strong> The <em>Hakaze</em> combo effect.</p>"
 "<p>Make a katana Strike. <strong>Combo bonus:</strong> on a hit, deal bonus "
 "slashing damage (<strong>1d6, +1d6 at 10th and 16th</strong>), gain 1 Kenki, "
 "and gain a +10-foot status bonus to Speed for 1 minute (Shifu haste). You gain "
 "the <em>Shifu</em> effect, enabling "+U('samurai-class','kasha',"Kasha")+".</p>",
 rules=[grant_eff('effect-shifu'),
        grant_eff('effect-shifu-buff')],
 auto={"damage":"(1+floor((@actor.level-4)/6))d6"}, kenki=+1)

piece("kasha","Kasha",ICON["wind"],4,
 "<p><strong>Requirements</strong> The <em>Shifu</em> combo effect.</p>"
 "<p>A whirling flurry cut. Make a katana Strike. <strong>Combo bonus:</strong> "
 "on a hit, deal bonus slashing damage (<strong>2d6, +1d6 at 9th, 14th, 19th</strong>), "
 "gain 1 Kenki, and <strong>build 1 Sen</strong>.</p>",
 auto={"damage":"(2+floor((@actor.level-4)/5))d6"}, sen=+1, kenki=+1)

# Thrust finisher
piece("yukikaze","Yukikaze",ICON["snow"],4,
 "<p><strong>Requirements</strong> The <em>Hakaze</em> combo effect.</p>"
 "<p>A single decisive thrust. Make a katana Strike. <strong>Combo bonus:</strong> "
 "on a hit, deal bonus slashing damage (<strong>2d6, +1d6 at 9th, 14th, 19th</strong>), "
 "gain 1 Kenki, and <strong>build 1 Sen</strong>. The fastest path to a single Sen.</p>",
 auto={"damage":"(2+floor((@actor.level-4)/5))d6"}, sen=+1, kenki=+1)

# =====================================================================
# IAIJUTSU — Sen spenders (L6). One feat unlocks all three tiers; the sheet
# offers each based on how much Sen you hold.
# =====================================================================
feat("iaijutsu","Iaijutsu",ICON["iai"],6,
 "<p><strong>Requirements</strong> You are in "
 +U('samurai-class','iaijutsu-stance','Iaijutsu Stance')+".</p>"
 "<p>You unleash a focused drawn cut, spending Sen for an explosive technique. "
 "You gain all three Iaijutsu, each usable when you hold the required Sen:</p>"
 "<ul><li><strong>1 Sen &mdash;</strong> "
 +U('samurai-class','higanbana',"Higanbana")+": a bleeding cut (persistent).</li>"
 "<li><strong>2 Sen &mdash;</strong> "
 +U('samurai-class','tenka-goken',"Tenka Goken")+": a sweeping area cut.</li>"
 "<li><strong>3 Sen &mdash;</strong> "
 +U('samurai-class','midare-setsugekka',"Midare Setsugekka")+": a single-target "
 "burst, the signature finisher.</li></ul>"
 "<p>Spending Sen empties only the amount the technique costs. These actions are "
 "added to your sheet automatically.</p>",
 action="passive", actions=None,
 rules=[grant_class('higanbana'),
        grant_class('tenka-goken'),
        grant_class('midare-setsugekka')])

piece("higanbana","Higanbana (Iaijutsu)",ICON["flower"],6,
 "<p><strong>Cost</strong> 1 Sen. <strong>Requirements</strong> Iaijutsu Stance.</p>"
 "<p>A single drawn cut that leaves a blooming wound. Make a katana Strike with a "
 "<strong>+1d6</strong> bonus; on a hit the target also takes persistent bleed "
 "damage (<strong>1d8 per 4 levels, minimum 1d8</strong>) for 3 rounds.</p>",
 action="action", actions=2,
 auto={"damage":"1d6","persistent":"(max(1,ceil(@actor.level/4)))d8","pdtype":"bleed"},
 sen=-1)

piece("tenka-goken","Tenka Goken (Iaijutsu)",ICON["iai"],6,
 "<p><strong>Cost</strong> 2 Sen. <strong>Requirements</strong> Iaijutsu Stance.</p>"
 "<p>A sweeping heavenly cut. All enemies in a 15-foot cone take slashing damage "
 "(<strong>1d8 per 2 levels</strong>); each attempts a basic Reflex save against "
 "your class DC.</p>",
 action="action", actions=2,
 auto={"damage":"(ceil(@actor.level/2))d8","save":"reflex"}, sen=-2)

piece("midare-setsugekka","Midare Setsugekka (Iaijutsu)",ICON["snow"],6,
 "<p><strong>Cost</strong> 3 Sen. <strong>Requirements</strong> Iaijutsu Stance.</p>"
 "<p>Snow, moon, and flower in one perfect draw &mdash; the Samurai's signature "
 "cut. Make a katana Strike with a <strong>+4d8</strong> bonus that is "
 "<strong>automatically a critical hit on a successful Strike</strong> against a "
 "flat-footed/off-guard target. Otherwise it deals its bonus damage as normal on "
 "a hit.</p>",
 action="action", actions=2,
 auto={"damage":"4d8"}, sen=-3)

# =====================================================================
# HISSATSU — Kenki spenders & utility
# =====================================================================
feat("hissatsu-shinten","Hissatsu: Shinten",ICON["kenki"],4,
 "<p><strong>Cost</strong> 3 Kenki.</p>"
 "<p>A sudden burst of blade-spirit. Make a katana Strike with a <strong>+2d6</strong> "
 "bonus. A cheap, reliable way to dump Kenki for burst damage.</p>",
 action="action", actions=1,
 auto={"damage":"2d6"}, kenki=-3)

feat("hissatsu-kyuten","Hissatsu: Kyuten",ICON["kenki"],6,
 "<p><strong>Cost</strong> 4 Kenki.</p>"
 "<p>Release blade-spirit in a ring. All enemies in a 10-foot emanation take "
 "slashing damage (<strong>1d6 per 2 levels</strong>); basic Reflex save vs. your "
 "class DC. The area counterpart to "
 +U('samurai-feats','hissatsu-shinten','Hissatsu: Shinten')+".</p>",
 action="action", actions=1,
 auto={"damage":"(ceil(@actor.level/2))d6","save":"reflex"}, kenki=-4)

feat("hissatsu-gyoten","Hissatsu: Gyoten",ICON["rush"],4,
 "<p><strong>Cost</strong> 2 Kenki.</p>"
 "<p>Dash forward on a surge of blade-spirit: Stride up to your Speed toward a "
 "target you can see, ending the movement adjacent to it if possible. This "
 "movement doesn't trigger reactions from the target.</p>",
 action="action", actions=1, traits=["move"], kenki=-2)

feat("hissatsu-senei","Hissatsu: Senei",ICON["kenki"],10,
 "<p><strong>Cost</strong> 6 Kenki.</p>"
 "<p>Concentrate all blade-spirit into one devastating thrust. Make a katana "
 "Strike with a <strong>+5d6</strong> bonus against a single target. The premier "
 "single-target Kenki spender.</p>",
 action="action", actions=1,
 auto={"damage":"5d6"}, kenki=-6)

feat("hissatsu-guren","Hissatsu: Guren",ICON["kenki"],12,
 "<p><strong>Cost</strong> 6 Kenki.</p>"
 "<p>A roaring line of crimson blade-spirit. Enemies in a 30-foot line take "
 "slashing damage (<strong>1d8 per 2 levels</strong>); basic Reflex save vs. your "
 "class DC. The area counterpart to "
 +U('samurai-feats','hissatsu-senei','Hissatsu: Senei')+".</p>",
 action="action", actions=1,
 auto={"damage":"(ceil(@actor.level/2))d8","save":"reflex"}, kenki=-6)

# =====================================================================
# MEDITATION / UTILITY FEATS
# =====================================================================
feat("meditate","Meditate",ICON["meditate"],4,
 "<p>You enter a calm focus, gathering blade-spirit. <strong>Gain 2 Kenki.</strong> "
 "If you spend the entire action without taking damage, you also gather a stack of "
 "<em>Meditation</em> (to a maximum of 3), used by "
 +U('samurai-feats','shoha','Shoha')+".</p>",
 action="action", actions=1,
 rules=[grant_eff('effect-meditation')], kenki=+2)

feat("third-eye","Third Eye",ICON["guard"],4,
 "<p><strong>Trigger</strong> You are targeted by an attack or effect.</p>"
 "<p><strong>Frequency</strong> once per round. You foresee the blow. Gain a +2 "
 "circumstance bonus to your AC or to the triggering saving throw. If the attack "
 "still hits, <strong>gain 2 Kenki</strong> (Tengentsu's reflexive focus).</p>",
 action="reaction", actions=None, freq={"max":1,"per":"round"}, kenki=+2)

feat("meikyo-shisui","Meikyo Shisui",ICON["buff"],8,
 "<p><strong>Frequency</strong> once per minute.</p>"
 "<p>You clear your mind to a mirror's calm, your blade moving without restraint. "
 "Until the end of your next turn, your combo actions (such as "
 +U('samurai-class','gekko',"Gekko")+" and "+U('samurai-class','kasha',"Kasha")+
 ") ignore their combo-effect requirements and can be used in any order, and the "
 "first Sen-building finisher you use during this time builds <strong>2 Sen "
 "instead of 1</strong>.</p>",
 action="action", actions=1, freq={"max":1,"per":"PT1M"},
 rules=[grant_eff('effect-meikyo-shisui')])

feat("shoha","Shoha",ICON["iai"],10,
 "<p><strong>Requirements</strong> At least 1 stack of <em>Meditation</em> (from "
 +U('samurai-feats','meditate','Meditate')+").</p>"
 "<p>Expend all Meditation stacks and hurl condensed blade-spirit at one target, "
 "dealing slashing damage equal to <strong>2d8 per stack expended</strong>. "
 "Three stacks make this a potent ranged finisher.</p>",
 action="action", actions=1,
 auto={"damage":"2d8"})  # GM multiplies by stacks; base shown

feat("ogi-namikiri","Ogi Namikiri",ICON["wind"],12,
 "<p><strong>Cost</strong> 3 Sen. <strong>Requirements</strong> "
 +U('samurai-class','iaijutsu-stance','Iaijutsu Stance')+".</p>"
 "<p>A wave-cleaving secret art. Make a katana Strike against a target and all "
 "enemies in a 30-foot line behind it with a <strong>+5d8</strong> bonus "
 "(secondary targets take half; basic Reflex save vs. your class DC). You gain "
 "<em>Ready: Kaeshi</em>, enabling "
 +U('samurai-feats','kaeshi-namikiri','Kaeshi: Namikiri')+".</p>",
 action="action", actions=2,
 rules=[grant_eff('effect-ready-kaeshi')],
 auto={"damage":"5d8","save":"reflex"}, sen=-3)

feat("kaeshi-namikiri","Kaeshi: Namikiri",ICON["wind"],12,
 "<p><strong>Requirements</strong> The <em>Ready: Kaeshi</em> effect (from "
 +U('samurai-feats','ogi-namikiri','Ogi Namikiri')+"); the effect then ends.</p>"
 "<p>Echo the wave-cut without spending Sen: repeat "
 +U('samurai-feats','ogi-namikiri','Ogi Namikiri')+"'s attack (same line, "
 "<strong>+5d8</strong>, basic Reflex save vs. your class DC). The blade's memory "
 "strikes twice.</p>",
 action="action", actions=2,
 auto={"damage":"5d8","save":"reflex"})

# Higher-tier passive enhancers
feat("enhanced-kenki","Enhanced Kenki",ICON["kenki"],8,
 "<p>Your blade-spirit runs deeper. Your maximum <strong>Kenki increases to 12</strong>, "
 "and the first time each round a combo finisher grants Kenki, it grants 1 extra.</p>",
 action="passive", actions=None,
 rules=[aelike("system.resources.kenki.max", 12, "override")])

feat("fuga-mastery","Fuga Mastery",ICON["wind"],6,
 "<p>You learn the area opener "+U('samurai-class','fuga',"Fuga")+", a sweeping "
 "cut that begins your routes against groups and builds Kenki like "
 +U('samurai-class','hakaze',"Hakaze")+". Its combo effect also satisfies the "
 "requirement of "+U('samurai-class','gekko',"Gekko")+" and "
 +U('samurai-class','kasha',"Kasha")+", letting your finishers strike the whole "
 "cluster.</p>",
 action="passive", actions=None,
 rules=[grant_class('fuga')])

piece("fuga","Fuga",ICON["wind"],6,
 "<p><strong>Requirements</strong> Wielding a katana.</p>"
 "<p>Sweep your katana in a 10-foot emanation; each enemy takes one Strike's worth "
 "of damage (roll once). On a hit against at least one foe you gain 1 Kenki and the "
 "<em>Hakaze</em> combo effect, enabling your route finishers as area cuts.</p>",
 action="action", actions=1,
 rules=[grant_eff('effect-hakaze')], kenki=+1)

feat("kaiten","Hissatsu: Kaiten",ICON["kenki"],8,
 "<p><strong>Cost</strong> 5 Kenki. <strong>Trigger</strong> You begin an "
 +U('samurai-feats','iaijutsu','Iaijutsu')+" technique.</p>"
 "<p><strong>Frequency</strong> once per round. Channel blade-spirit into the cut: "
 "the triggering Iaijutsu deals <strong>1 additional damage die</strong> of its "
 "type. A classic Kenki-into-burst conversion.</p>",
 action="free", actions=None, freq={"max":1,"per":"round"}, kenki=-5)

feat("hagakure","Hagakure",ICON["meditate"],10,
 "<p><strong>Frequency</strong> once per minute.</p>"
 "<p>Reabsorb your gathered blade-spirits. <strong>Spend all your Sen</strong>; "
 "for each Sen spent this way, <strong>gain 2 Kenki</strong>. Converts an awkward "
 "leftover Sen into immediate Kenki.</p>",
 action="action", actions=1, freq={"max":1,"per":"PT1M"})

# Capstone-ish high feats
feat("samurai-weapon-mastery","Eastern Blade Mastery",ICON["mastery"],14,
 "<p>Your katana practice surpasses your training. If your proficiency with "
 "martial weapons is expert or better, you gain the critical specialization effect "
 "of the sword group with the katana (target is off-guard to attacks until the "
 "start of your next turn), and your Iaijutsu and Hissatsu Strikes treat the "
 "katana's deadly trait as one die size larger.</p>",
 action="passive", actions=None,
 rules=[{"key":"CriticalSpecialization","predicate":["item:base:katana"]}])

feat("true-iaijutsu","True Iaijutsu",ICON["iai"],18,
 "<p>Your draw has reached its ultimate form. When you use "
 +U('samurai-class','midare-setsugekka',"Midare Setsugekka")+", it gains a "
 "<strong>+6d8</strong> bonus instead of +4d8, and after resolving it you "
 "<strong>build 1 Sen</strong>. Your perfect cut sows the seed of the next.</p>",
 action="passive", actions=None)

# =====================================================================
# EFFECTS
# =====================================================================
COMBO={"value":1,"unit":"rounds","sustained":False,"expiry":"turn-end"}

# Combo-enabling effects (RollOption gates like Gunbreaker).
for s,n,opt,follow_txt in [
  ("effect-hakaze","Combo: Hakaze Ready","hakaze",
     "Enables Jinpu, Shifu, and Yukikaze."),
  ("effect-jinpu","Combo: Jinpu Ready","jinpu","Enables Gekko."),
  ("effect-shifu","Combo: Shifu Ready","shifu","Enables Kasha."),
  ("effect-ready-kaeshi","Ready: Kaeshi","kaeshi",
     "Enables Kaeshi: Namikiri."),
]:
    effect(s,n,ICON["slash"],"<p>"+follow_txt+"</p>",
     duration=COMBO, rules=[roll_opt(f"samurai:combo:{opt}")])

# Stance effect
effect("effect-iaijutsu-stance","Iaijutsu Stance",ICON["stance"],
 "<p>You may use Iaijutsu techniques. +1 circumstance damage on Sen-spending/"
 "building katana Strikes.</p>",
 duration={"value":-1,"unit":"unlimited","sustained":False,"expiry":None},
 traits=["stance","samurai"],
 rules=[roll_opt("samurai:iaijutsu-stance"),
        {"key":"FlatModifier","selector":"strike-damage","type":"circumstance",
         "value":1,"predicate":["samurai:iaijutsu-stance"]}])

# Buff effects from Jinpu / Shifu
effect("effect-jinpu-buff","Jinpu (Fury)",ICON["buff"],
 "<p>+1 status bonus to weapon damage rolls.</p>",
 duration={"value":1,"unit":"minutes","sustained":False,"expiry":"turn-start"},
 rules=[{"key":"FlatModifier","selector":"strike-damage","type":"status","value":1}])

effect("effect-shifu-buff","Shifu (Haste)",ICON["rush"],
 "<p>+10-foot status bonus to Speed.</p>",
 duration={"value":1,"unit":"minutes","sustained":False,"expiry":"turn-start"},
 rules=[{"key":"FlatModifier","selector":"speed","type":"status","value":10}])

# Meikyo Shisui
effect("effect-meikyo-shisui","Meikyo Shisui",ICON["buff"],
 "<p>Combo actions ignore their requirements and may be used in any order. "
 "Next Sen-building finisher builds 2 Sen.</p>",
 duration={"value":2,"unit":"rounds","sustained":False,"expiry":"turn-end"},
 rules=[roll_opt("samurai:meikyo")])

# Meditation stacks (badge counter)
effect("effect-meditation","Meditation",ICON["meditate"],
 "<p>Blade-spirit gathered. Expend with Shoha. Max 3 stacks.</p>",
 duration={"value":-1,"unit":"unlimited","sustained":False,"expiry":None},
 badge={"type":"counter","value":1,"min":0,"max":3},
 rules=[roll_opt("samurai:meditation")])

# =====================================================================
# PACK FOLDER METADATA (for the module.json packFolders) — informational only
# =====================================================================

# =====================================================================
# WRITE
# =====================================================================
counts={}
for pack,docs in ITEMS.items():
    pdir=SRC/pack
    if pdir.exists():
        for old in pdir.glob("*.json"): old.unlink()
    pdir.mkdir(parents=True,exist_ok=True)
    for d in docs:
        fn=pdir/(d["name"].lower().replace(" ","-").replace(":","").replace("'","")
                 .replace("(","").replace(")","").replace("/","-")+".json")
        fn.write_text(json.dumps(d,indent=4,ensure_ascii=False))
    counts[pack]=len(docs)
print("WROTE:",counts,"TOTAL:",sum(counts.values()))
print("AUTO-GRANTED CLASS PIECES:",len(CLASS_PIECE_GRANTS))
