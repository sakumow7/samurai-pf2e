/**
 * Samurai (PF2e) — class-archetype module script.
 *
 * Adds two custom resources to character actors who have any Samurai-archetype
 * item: a Sen gauge (0-3, spent on Iaijutsu) and a Kenki gauge (0-10, spent on
 * Hissatsu). Auto-adjusts both when an action carrying a samurai-pf2e flag is
 * posted to chat, and registers the "samurai" trait so the compendium browser
 * and sheets recognize it. Mirrors the Gunbreaker module's resource pattern.
 */
const MOD = "samurai-pf2e";
const TRAIT = "samurai";
const TRAIT_LABEL = "Samurai";

const DEFAULTS = {
  sen: { value: 0, max: 3 },
  kenki: { value: 0, max: 10 },
};

function registerSamuraiTrait() {
  const cfg = CONFIG?.PF2E;
  if (!cfg) {
    console.warn(`${MOD} | CONFIG.PF2E not found; trait not registered`);
    return;
  }
  const i18nKey = "SAMURAI.TraitSamurai";
  try {
    game.i18n.translations.SAMURAI ??= {};
    game.i18n.translations.SAMURAI.TraitSamurai = TRAIT_LABEL;
  } catch (e) { /* i18n not ready; label falls back */ }

  const targets = [
    "classTraits", "featTraits", "actionTraits", "weaponTraits",
    "creatureTraits", "effectTraits",
  ];
  for (const key of targets) {
    const dict = cfg[key];
    if (dict && typeof dict === "object" && !(TRAIT in dict)) {
      dict[TRAIT] = i18nKey;
    }
  }
  try {
    const browser = game.pf2e?.compendiumBrowser;
    const featTab = browser?.tabs?.feat;
    if (featTab?.filterData?.traits?.options &&
        !(TRAIT in featTab.filterData.traits.options)) {
      featTab.filterData.traits.options[TRAIT] = TRAIT_LABEL;
    }
  } catch (e) { /* browser not ready; config injection suffices */ }

  console.log(`${MOD} | registered "${TRAIT}" trait on PF2E config`);
}

Hooks.once("init", () => {
  console.log(`${MOD} | initializing Samurai class-archetype module`);
  registerSamuraiTrait();
});
Hooks.once("setup", () => registerSamuraiTrait());

/**
 * Ensure an actor with any Samurai-archetype item carries both resources.
 * Non-destructive: only creates a gauge if absent, and honors a raised Kenki
 * max from Enhanced Kenki if that feat is present.
 */
async function ensureResources(actor) {
  if (!actor || actor.type !== "character") return;
  const hasSam = actor.items.some(i =>
    i.system?.traits?.value?.includes?.("samurai"));
  if (!hasSam) return;

  const res = actor.system?.resources ?? {};
  const update = {};
  if (!res.sen) update["system.resources.sen"] = { ...DEFAULTS.sen };
  if (!res.kenki) {
    const kenkiMax = actor.items.some(i => i.name === "Enhanced Kenki") ? 12 : 10;
    update["system.resources.kenki"] = { value: 0, max: kenkiMax };
  }
  if (Object.keys(update).length) {
    await actor.update(update);
    ui.notifications?.info(
      `${actor.name}: Samurai gauges added (Sen + Kenki).`);
  }
}

Hooks.on("createItem", (item) => { if (item.parent) ensureResources(item.parent); });
Hooks.on("createActor", (actor) => ensureResources(actor));

/** Clamp + write a single resource, returning the new value. */
async function adjust(actor, key, delta) {
  const cur = actor.system?.resources?.[key] ?? { ...DEFAULTS[key] };
  const max = cur.max ?? DEFAULTS[key].max;
  const next = Math.max(0, Math.min(max, (cur.value ?? 0) + delta));
  await actor.update({ [`system.resources.${key}.value`]: next });
  return { next, max };
}

Hooks.once("ready", () => {
  const api = {
    async adjustSen(actor, delta) {
      if (!actor.system?.resources?.sen) await ensureResources(actor);
      const { next, max } = await adjust(actor, "sen", delta);
      ChatMessage.create({
        speaker: ChatMessage.getSpeaker({ actor }),
        content: `<p><strong>Sen:</strong> ${next}/${max} `
               + `(${delta >= 0 ? "+" : ""}${delta}).</p>`,
      });
      return next;
    },
    async adjustKenki(actor, delta) {
      if (!actor.system?.resources?.kenki) await ensureResources(actor);
      const { next, max } = await adjust(actor, "kenki", delta);
      ChatMessage.create({
        speaker: ChatMessage.getSpeaker({ actor }),
        content: `<p><strong>Kenki:</strong> ${next}/${max} `
               + `(${delta >= 0 ? "+" : ""}${delta}).</p>`,
      });
      return next;
    },
  };
  game.modules.get(MOD).api = api;
  console.log(`${MOD} | ready — api.adjustSen / api.adjustKenki available`);
});

/**
 * Auto-adjust gauges when a Samurai action carrying flags is posted to chat.
 * Reads flags[samurai-pf2e].sen and .kenki (either or both). Only the GM or the
 * owning author writes the update, to avoid duplicates across clients.
 */
Hooks.on("createChatMessage", async (message) => {
  try {
    if (!game.user?.isGM && game.user?.id !== message.author?.id) return;

    let item = message.item;
    if (!item && message.flags?.pf2e?.origin?.uuid) {
      item = fromUuidSync?.(message.flags.pf2e.origin.uuid) ?? null;
    }
    const actor = message.actor ?? item?.actor;
    if (!actor || !item) return;

    const flags = item.flags?.[MOD] ?? {};
    const dSen = flags.sen ?? item.getFlag?.(MOD, "sen") ?? 0;
    const dKenki = flags.kenki ?? item.getFlag?.(MOD, "kenki") ?? 0;
    if (!dSen && !dKenki) return;

    if (message.getFlag?.(MOD, "resApplied")) return; // guard double-processing

    const lines = [];
    for (const [key, delta, label] of [
      ["sen", dSen, "Sen"], ["kenki", dKenki, "Kenki"],
    ]) {
      if (!delta) continue;
      const cur = actor.system?.resources?.[key];
      if (!cur) { await ensureResources(actor); }
      const c = actor.system?.resources?.[key] ?? { ...DEFAULTS[key] };
      if (delta < 0 && (c.value ?? 0) < Math.abs(delta)) {
        ui.notifications?.warn(
          `${actor.name}: not enough ${label} for ${item.name} `
          + `(have ${c.value ?? 0}, need ${Math.abs(delta)}).`);
      }
      const { next, max } = await adjust(actor, key, delta);
      lines.push(`<strong>${label}:</strong> ${next}/${max} `
               + `(${delta >= 0 ? "+" : ""}${delta})`);
    }
    try { await message.setFlag(MOD, "resApplied", true); } catch (e) {}

    if (lines.length) {
      ChatMessage.create({
        speaker: ChatMessage.getSpeaker({ actor }),
        content: `<p>${lines.join(" &mdash; ")} <em>from ${item.name}</em>.</p>`,
        whisper: ChatMessage.getWhisperRecipients?.("GM")?.map(u => u.id) ?? [],
      });
    }
  } catch (err) {
    console.warn(`${MOD} | resource auto-adjust failed`, err);
  }
});
