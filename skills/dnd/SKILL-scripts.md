# D&D Skill — Scripts Reference

Full syntax for all Python helper scripts. Load this file once at `/dm:dnd load`, then it stays in context for the session.

> **Path note:** commands below use `${CLAUDE_SKILL_DIR}` for the skill directory. This file is read verbatim, so that token is **not** auto-expanded here — substitute the absolute skill-dir path (from `SKILL.md`) before running any command, or it will fail with a broken `/scripts/…` path.

---

## Dice Script — `scripts/dice.py`

**MANDATORY.** Every die roll in play — player checks, NPC attacks, saves, damage, ability score gen, anything — must be produced by invoking this script via Bash. **Never sample dice mentally or with inline `random` calls.** The script routes rolls through a local physical-dice server that may surface them on the player's phone for them to cast; rolling in your head bypasses that and breaks the ritual. If the server isn't running the script falls back to local random — so there is no scenario where the script should be skipped.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py d20+5
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py 2d6+3
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py 4d6kh3        # ability score roll
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py d20 adv       # advantage
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py d20+3 dis     # disadvantage + modifier
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py d20 --silent  # returns integer only

# Always pass --label so the phone HUD shows what the roll is for:
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py d20+4 --label "Perception check"
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py d20+6 adv --label "Attack — Goblin Boss vs Piper"
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py 2d8+3 --label "Greataxe damage"

# Player rolls — pass --player <pc-name> to route to that player's phone tab:
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py d20+4 --label "Perception" --player piper
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py d20+6 adv --label "Attack" --player piper
# NPC / monster / DM-side rolls — omit --player (routes to the DM channel,
# which auto-rolls server-side if the DM has no tab open).
python3 ${CLAUDE_SKILL_DIR}/scripts/dice.py d20+5 --label "Goblin attack"
```

**Routing rule:** if the roll is **for a player character**, pass `--player <pc-name>` (lowercase, matches whatever name the player used in the URL). If the roll is for an NPC/monster/anything the DM resolves, omit `--player` so it doesn't ring the players' phones.

**Etiquette rule (important):** when invoking with `--player`, the player is not staring at their phone — they're listening to you narrate. **Always prompt them out loud before invoking**, so they pick up the phone. Pattern:

> *"Piper — make a Perception check. Cast it."*

Then run the command. The Bash call will block while the player picks up the phone, sees the prompt, and casts; the result returns to you afterward. Without the verbal prompt the player won't know to look, and the call will sit waiting for ~3 minutes before timing out into an auto-roll.

Flags nat 20 (CRITICAL HIT) and nat 1 (FUMBLE) automatically. If output contains `[auto]` the target's phone wasn't connected and the server rolled itself — no action needed, just narrate the result.

To force-skip the physical roller (e.g. high-volume NPC rolls you don't want to surface): `--auto` flag, or `DND_DICE_PHYSICAL=0 python3 ...`.

---

## Ability Scores Script — `scripts/ability-scores.py`
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ability-scores.py roll
python3 ${CLAUDE_SKILL_DIR}/scripts/ability-scores.py pointbuy
python3 ${CLAUDE_SKILL_DIR}/scripts/ability-scores.py pointbuy --check STR=15 DEX=10 CON=15 INT=8 WIS=11 CHA=12
python3 ${CLAUDE_SKILL_DIR}/scripts/ability-scores.py modifiers STR=15 DEX=10 CON=15 INT=8 WIS=11 CHA=12
```
Roll mode: generates 3 arrays (4d6kh3 × 6 each). Point buy mode: prints cost table; `--check` validates against the 27-point budget.

---

## XP Script — `scripts/xp.py`
Awards XP for combat and qualifying non-combat encounters. Reads character files from the campaign directory, updates XP, and pushes to the display sidebar. All tables (difficulty thresholds, CR→XP, monster multipliers, level advancement) are codified in the script — the DM only decides the difficulty tier or provides a monster list.

```bash
# Preview — no files modified:
python3 ${CLAUDE_SKILL_DIR}/scripts/xp.py calc --level 3 --players 2 --difficulty hard --type combat
python3 ${CLAUDE_SKILL_DIR}/scripts/xp.py calc --level 3 --players 2 --monsters "goblin:1/4:3,hobgoblin:1:1"

# Award after a combat encounter — difficulty-rated (use when full monster list is unavailable):
python3 ${CLAUDE_SKILL_DIR}/scripts/xp.py award \
  --campaign <name> --characters "Max of Thraxx,Ethros the 19th" --difficulty hard --type combat

# Award after a combat encounter — exact CR calculation (preferred for standard combats):
python3 ${CLAUDE_SKILL_DIR}/scripts/xp.py award \
  --campaign <name> --characters "Max of Thraxx,Ethros the 19th" \
  --monsters "goblin:1/4:3,hobgoblin:1:1" --note "Ambush in the alley"

# Award for a qualifying non-combat encounter:
python3 ${CLAUDE_SKILL_DIR}/scripts/xp.py award \
  --campaign <name> --characters "Max of Thraxx,Ethros the 19th" --difficulty medium --type noncombat \
  --note "guild informant interrogation"

# A PC whose player missed the session — same award, not counted in the split:
python3 ${CLAUDE_SKILL_DIR}/scripts/xp.py award \
  --campaign <name> --characters "Max of Thraxx,Ethros the 19th" --absent "Mara" \
  --difficulty hard --type combat
```

**Difficulty tiers:** `easy` `medium` `hard` `deadly`
**Encounter types:** `combat` `noncombat` (both use the same difficulty threshold table)
**Monster CR formats:** `1/4`, `0.25`, `1/2`, `0.5`, `1/8`, `0.125`, or integer (`1`, `5`, `10`)
**Monster count:** omit for 1 (e.g. `"dragon:10"`); explicit for groups (e.g. `"goblin:1/4:3"`)
**Monster multiplier** (applied automatically): ×1 (1), ×1.5 (2), ×2 (3–6), ×2.5 (7–10), ×3 (11–14), ×4 (15+)

`award` updates the character file XP field, flags LEVEL UP PENDING if a threshold is crossed, and pushes XP to the display via `push_stats.py`. The `--note` label prints to terminal only — not stored.

---

## Encounter Builder — `scripts/encounter.py`

Sizes a fight for the PCs who are actually present, with the 5e encounter budget done by the script.

```bash
# The fiction says who is there — how many of each make it hard for this party?
python3 ${CLAUDE_SKILL_DIR}/scripts/encounter.py build --campaign $CAMP --difficulty hard --with hobgoblin --with goblin

# Nothing decided yet — a few differently shaped groups to choose from
python3 ${CLAUDE_SKILL_DIR}/scripts/encounter.py build --campaign $CAMP --difficulty medium --type undead
python3 ${CLAUDE_SKILL_DIR}/scripts/encounter.py build --party 5,5,4,4 --difficulty deadly --type fiend,undead --options 5

# How hard is this group?
python3 ${CLAUDE_SKILL_DIR}/scripts/encounter.py rate --campaign $CAMP --monsters "goblin:4,hobgoblin"
```

- **Party:** `--campaign` reads the levels from the sheets and leaves out the PCs in `absent:`; or `--party 3,3,2`; or `--level 3 --players 4`.
- **`--with NAME`** (repeatable, Italian names understood): the script finds the counts. If those creatures cannot make that difficulty it prints the closest group and says so.
- **Without `--with`:** one creature, a pair, a pack, a leader with followers — each option of a single creature type. `--type` narrows the types, `--exclude dragon,lich` keeps names out, `--max-cr N` caps one creature (default: party level + 1), `--seed` repeats the draw.
- Every result prints the XP maths, the party's four thresholds, the `--monsters "…"` string for `xp.py award` and the combatants (AC, HP, DEX) ready for `combat.py init` — add the PCs to that list.
- Names come out in the campaign's language (`language:` Session Flag, or `--lang it`).

**When to use it:** before any fight you are preparing or improvising — choose the creatures for the story, let the script choose the numbers. Pick the difficulty from the scene and the `difficulty` table dial, not from habit: most fights medium, a hard one where the stakes are, deadly rarely and telegraphed. The budget ignores terrain, surprise and a party that is already hurt: shift one step down when the PCs are low on resources. Read the stat block with `lookup.py monster` before running a creature you have not used.

---

## Random Encounters — `scripts/wander.py`

A table for each zone of the region; the checks fall due as the clock moves, in the zone where the party is. For the DM only: nothing reaches the players' screens.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/wander.py zone "Bosco di Cenere" --places "Carbonaia, La Rocca Muta" --every 4 << 'DNDEND'
2-4   | Un orso bruno affamato               | brown bear
5-8   | 2d4 lupi a caccia                     | wolf:2d4
9-13  | Carbonai che tornano al villaggio
14-16 | Tracce fresche di qualcosa di grosso
17-20 | Una pattuglia di 1d4+1 cultisti       | cultist:1d4+1
DNDEND
python3 ${CLAUDE_SKILL_DIR}/scripts/wander.py zones                  # all of them; → marks the party's
python3 ${CLAUDE_SKILL_DIR}/scripts/wander.py show ["Bosco di Cenere"]
python3 ${CLAUDE_SKILL_DIR}/scripts/wander.py here "Bosco di Cenere" # pin the zone (here --auto: follow the region map again)
python3 ${CLAUDE_SKILL_DIR}/scripts/wander.py check --hours 8        # time that passed without calendar.py
python3 ${CLAUDE_SKILL_DIR}/scripts/wander.py roll                   # a row now, no d20 check
python3 ${CLAUDE_SKILL_DIR}/scripts/wander.py pause|resume|remove "Bosco di Cenere"
python3 ${CLAUDE_SKILL_DIR}/scripts/wander.py history
```

- Rows: `range | what happens | monsters`. The ranges must cover the die exactly (`--die d12+d8` 2-20 by default — the middle rows come up most; `d20`, `d100`, `d8` work too). Dice in the text are rolled when the row comes up; the same expression in the monsters column is the same roll ("2d4 lupi" and `wolf:2d4` are the same wolves).
- The monsters column is encounter.py's `--monsters` with dice allowed in the counts (SRD names, Italian too). The line rates the group for the PCs present and gives the `encounter.py rate --monsters` string; a creature from the Monster Manual notes is fine in the text — leave the column empty.
- The zone is the one whose `--places` include where the region map puts the party (`region_map.py here / travel`); a place belongs to one zone. `--every` hours between checks (DMG: every hour where it is busy, 4-8 hours, `--every 12` for one by day and one at night), `--on` the d20 threshold (18).
- `calendar.py advance` and `rest` print `⚔ ENCOUNTER in …` lines (and how many checks were quiet). They are for you, and the line says it: the party hears of it first — signs at a distance, then their choice (SKILL.md → *On the road, a fight never comes out of nowhere*); only an ambush by hidden creatures that beats the watch (`travel.py watch`) starts with surprise.

---

## Combat Script — `scripts/combat.py`
```bash
# Roll initiative and print tracker
python3 ${CLAUDE_SKILL_DIR}/scripts/combat.py init '<JSON>'
# JSON: [{"name":"Flerb","dex_mod":0,"hp":12,"ac":16,"type":"pc"}, ...]

# The players roll their own on the display; monsters are rolled hidden; the tracker starts by itself
python3 ${CLAUDE_SKILL_DIR}/scripts/combat.py init '<JSON>' --phones [--timeout 60]

# Reprint tracker from saved state
python3 ${CLAUDE_SKILL_DIR}/scripts/combat.py tracker '<JSON>' <round_num>

# Resolve a single attack
python3 ${CLAUDE_SKILL_DIR}/scripts/combat.py attack --atk 4 --ac 15 --dmg 2d6+2
```
`init` outputs `STATE_JSON:` line — store in `state.md` under `## Active Combat` between turns.

**`--phones`** opens an initiative roll on the display and waits. A browser bound to a character (PIN login or `?char=`) shows that player a big **Roll d20 +N** button and buzzes; the table screen lists the PCs with a small button beside each one still to roll, for players without a phone. Every roll is made by the server and appears to all as it lands; the monsters' rolls stay hidden until the end. When the last PC is in — or `--timeout` seconds have passed, and the missing are rolled for — the order is shown on every screen, written in the story as one line (`⚔ Lio 19 · Goblin 1 15 · …`), and the script pushes `--turn-order` itself (music, "your turn" on the first player's phone). Ties: higher modifier first, then the PC.
- `"init_mod": N` on a combatant replaces `dex_mod` as the initiative bonus (Alert, Jack of All Trades…).
- If the display is not running the script says so and rolls for everyone as without `--phones`.
- `python3 ${CLAUDE_SKILL_DIR}/display/initiative.py cancel` closes a roll nobody will finish; `status` shows it.

---

## Character Script — `scripts/character.py`
```bash
# Full stat block from raw scores
python3 ${CLAUDE_SKILL_DIR}/scripts/character.py calc --class fighter --level 1 \
    STR=15 DEX=10 CON=15 INT=9 WIS=11 CHA=14 \
    --proficient STR CON Athletics Intimidation Perception Survival

# Level-up HP and bonus calculation
python3 ${CLAUDE_SKILL_DIR}/scripts/character.py levelup --class fighter --from 1 --hp-roll 7 --con-mod 2

# XP tracking
python3 ${CLAUDE_SKILL_DIR}/scripts/character.py xp --level 1 --gained 150
```

---

## Inventory Script — `scripts/inventory.py`

Coins and items on the character sheet (`## Equipment & Inventory`), **applied by the script, not remembered**: it makes change, refuses a purchase the purse cannot cover, and exits non-zero without touching the file when a name or an item does not match. It also pushes the change to the display. Never edit the `**Currency:**` line or an item list by hand.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py show  "Aldric"
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py gain  "Aldric" 12gp 5sp            # found, earned, rewarded
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py pay   "Aldric" 3sp                 # toll, bribe, a round of ale
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py add   "Aldric" "Chiave di ferro"   # picked up
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py add   "Aldric" "Pozione di guarigione" --qty 2
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py add   "Aldric" "Spada corta" --section weapons   # weapons | armour | gear
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py remove "Aldric" "Pozione di guarigione"          # drunk, lost, broken
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py buy   "Aldric" "Lanterna schermabile" --price 5gp   # pays and adds, or neither
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py sell  "Aldric" "Spada corta" --price 5gp
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py give  "Aldric" "Mira" --item "Chiave di ferro"
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py give  "Aldric" "Mira" --coins 10gp
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py split 137gp 4sp --among "Aldric,Mira,Lio"       # loot in equal shares
```

- Coins: `pp gp ep sp cp` (Italian `mp mo me ma mr` are read too). `--price` is the price of **one**; `--qty N` buys or sells N.
- Several of an item are written `Name ×N`; adding one more of an item already on the sheet raises the count.
- `remove` / `sell` / `give --item` match the exact name first, then a unique part of it (`"pozione"`). An ambiguous or missing match changes nothing and lists the candidates — pick one and run it again.
- A character is named by the whole name, or by a part only one character of the campaign has (`"Berta"` for Berta Tully); a part two characters share is refused.
- `split` reports any copper left over; hand it to someone with `gain`.
- `--campaign NAME` (before the subcommand) works on a campaign other than the active one.

---

## Encumbrance — `scripts/encumbrance.py`

What a character carries, weighed from the sheet: every item under `## Equipment & Inventory` is looked up in the SRD equipment (English or Italian names, plurals, packs by their contents), coins weigh 1 lb per 50, and Strength sets the limits (PHB 2014 p. 176). `inventory.py` runs it after every item change: the load goes on the character's card and a `⚠` line says what it costs.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/encumbrance.py show "Ajeje"         # every item, its weight, the total and the limits
python3 ${CLAUDE_SKILL_DIR}/scripts/encumbrance.py party                # one line per character, with the unknown items
python3 ${CLAUDE_SKILL_DIR}/scripts/encumbrance.py weight "Fiaschetta di grappa" 0.5kg    # lb or kg; a bare number is kg at an Italian table
python3 ${CLAUDE_SKILL_DIR}/scripts/encumbrance.py weight "Fiaschetta di grappa" --forget
python3 ${CLAUDE_SKILL_DIR}/scripts/encumbrance.py push                 # everyone's load to the display (after a load or a --clear)
```

- **Standard rule** (default): capacity STR × 15 lb; beyond it, speed 5 ft. **Variant rule** (`encumbrance: variant` in `state.md`): over STR × 5 → speed −10 ft; over STR × 10 → speed −20 ft and disadvantage on ability checks, attack rolls and saving throws that use STR, DEX or CON.
- Heavy armour worn without its Strength (e.g. chain mail, STR 13) costs 10 ft in the standard rule; the variant ignores the armour's Strength (PHB p. 176). Powerful Build doubles every limit.
- Weights set with `weight` live in `<campaign>/weights.json` and count for every character; an item still unknown weighs nothing.
- Italian tables read kilograms (1 lb = 0.5 kg, as the Italian Player's Handbook does); the display converts by the screen's language.

---

## Treasure — `scripts/loot.py`

Random treasure by challenge rating, handed out through `inventory.py` so it lands on the sheets.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/loot.py roll --cr 1/4 --monsters 4          # what four goblins carried
python3 ${CLAUDE_SKILL_DIR}/scripts/loot.py roll --cr 3 --hoard                 # a lair, a vault, a real chest
python3 ${CLAUDE_SKILL_DIR}/scripts/loot.py roll --level 5 --hoard              # by party level, with no CR to go by
python3 ${CLAUDE_SKILL_DIR}/scripts/loot.py set --coins 340gp 20sp --item "Chiave d'argento" --item "Granato (100 mo) x2"
python3 ${CLAUDE_SKILL_DIR}/scripts/loot.py show
python3 ${CLAUDE_SKILL_DIR}/scripts/loot.py take --among "Aldric,Mira,Lio" --item "2:Mira" --item "3:Lio"
python3 ${CLAUDE_SKILL_DIR}/scripts/loot.py take --to "Aldric"                  # everything left, to one character
python3 ${CLAUDE_SKILL_DIR}/scripts/loot.py drop                                # the party leaves it there
```

- `roll` prints the pile numbered and keeps it in `<campaign>/loot.json`; nothing is on a sheet until `take`. `set` does the same for a treasure the adventure prescribes.
- `take`: `--among` splits the coins in equal shares (the odd copper goes to the first name); `--item N:NAME` gives numbered item N (`N:NAME:2` = two of a stack); `--items-to NAME` gives every item left; `--to NAME` gives everything. What nobody took stays for a later `take`. The same options on `roll` / `set` hand it out at once.
- Individual treasure is coins only; a hoard adds gems or art objects (written with their value, to be sold with `inventory.py sell`) and magic items drawn from the SRD by rarity — a spell scroll comes with its spell. Four tiers: CR 0–4, 5–10, 11–16, 17+.
- Names are written in the campaign's language: the `language:` Session Flag in `state.md` (e.g. `- language: it`), or `--lang it`. `--seed` repeats a roll. `--campaign NAME` (before the subcommand) works on a campaign other than the active one.
- A wrong name or number changes nothing and says why.

**How to use it:** roll, narrate what the characters find (look a magic item up with `lookup.py` before describing it — unidentified items are described, not named), let the players say who takes what, then `take`. Do not roll for every kill: individual treasure for creatures that would carry coins, a hoard at the end of a lair or an adventure node. If a rolled item does not fit the place or would unbalance the party, `drop` and `set` what does.

---

## Stats Display Script — `display/push_stats.py`
Pushes character and combat stats to the sidebar. Players merged by name; partial updates work.

```bash
# Full stats push (on /dm:dnd load — use --replace-players to clear stale characters):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --replace-players --json '{
  "players": [{
    "name": "Flerb", "race": "Tiefling", "class": "Fighter", "level": 1, "background": "Soldier",
    "hp": {"current": 12, "max": 12, "temp": 0},
    "xp": {"current": 220, "next": 300},
    "ac": 16, "initiative": "+0", "speed": 30,
    "hit_dice": {"remaining": 1, "max": 1, "die": "d10"},
    "second_wind": true,
    "ability_scores": {
      "str": {"score": 15, "mod": "+2"}, "dex": {"score": 10, "mod": "+0"},
      "con": {"score": 15, "mod": "+2"}, "int": {"score": 9, "mod": "-1"},
      "wis": {"score": 11, "mod": "+0"}, "cha": {"score": 14, "mod": "+2"}
    },
    "sheet": {
      "attacks": [
        {"name": "Longsword", "bonus": "+4", "damage": "1d8+2", "type": "Slashing", "notes": "Versatile (1d10)"},
        {"name": "Handaxe",   "bonus": "+4", "damage": "1d6+2", "type": "Slashing", "notes": "Thrown 20/60 ft"}
      ],
      "spells": null,
      "features": [
        {"name": "Second Wind",  "text": "Bonus action: regain 1d10+level HP. Recharges on short/long rest."},
        {"name": "Action Surge", "text": "Once per rest: take an additional action on your turn."}
      ],
      "inventory": ["Longsword", "Handaxe ×2", "Chain Mail", "Shield", "Explorer'\''s Pack", "15 gp"]
    }
  }]
}'

# sheet sub-keys: attacks, spells ({slots, save_dc, attack_bonus, cantrips, prepared} or null),
# features ([{name, text}]), inventory ([strings])
# sheet is optional — omit if you only need the stats sidebar without the full sheet modal

# Partial updates (use whenever values change mid-session):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --hp 7 12
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --xp 220 300
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --second-wind false

# Temp HP (Symbiotic Entity, Aid, etc.):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --temp-hp 8   # set
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --temp-hp 0   # clear

# Hit dice (short rest):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --hit-dice-use          # spend one
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --hit-dice-restore 2    # restore N

# Conditions — full replace:
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --conditions "Poisoned,Frightened"
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --conditions ""          # clear all

# Conditions — granular (preferred mid-session):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --conditions-add "Poisoned"
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --conditions-add "Poisoned:3r"   # ends by itself: 3r / 10m / 1h
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --conditions-remove "Poisoned"

# Death saves — the track starts by itself at 0 HP and ends with any healing; the player rolls from the phone
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --death-save failure   # hit while down
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --death-save crit      # critical hit: two failures
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --death-save stable    # Spare the Dying, Medicine DC 10
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --death-save reset     # also: start, success
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --death-save call      # outside a fight: offer the next roll

# Concentration:
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --concentrate "Bless"
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --concentrate ""        # clear

# Spell slots — full replace (on /dm:dnd load):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb \
  --spell-slots '{"1":{"used":1,"max":4},"2":{"used":0,"max":2}}'

# Spell slots — granular (preferred mid-session):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --slot-use 1      # expend one 1st-level slot
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --slot-restore 2  # restore one 2nd-level slot

# Inventory — granular (preferred to full --sheet rewrite):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --inventory-add "Iron key"
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --player Flerb --inventory-remove "Folded paper"

# Faction standings (party-wide — REQUIRED at /dm:dnd load to show faction panel):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py \
  --factions '[{"name":"Pale Court","standing":"Allied"},{"name":"Watch","standing":"Neutral"}]'
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --factions '[]'   # clear all

# Combat turn order (on /dm:dnd combat start):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --turn-order \
  '{"order":["Goblin 1","Flerb","Goblin 2"],"current":"Goblin 1","round":1}'

# Advance turn pointer:
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --turn-current "Flerb"

# New round:
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --turn-current "Goblin 1" --turn-round 2

# A creature died (tracker.py hp / hit at 0 HP does it by itself; a dead PC leaves by itself too):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --turn-remove "Goblin 2"

# Combat ended:
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --turn-clear

# Where the party is — background, particles and background music for everyone.
# One of: tavern city castle temple forest mountain desert swamp ocean mine cave
#         dungeon ruins crypt fire arcane night
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --scene tavern

# World time clock — only for a campaign with no calendar.json; otherwise calendar.py sends it (see Calendar Script):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --world-time \
  '{"date":"19 Ashveil 1312 AR","day_name":"Moonday","time":"morning","season":"Long Hollow","weather":"calm"}'

# Clear display (use push_stats.py, NOT curl — raw curl lacks the auth token in LAN mode):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --clear

# Autorun cycle countdown (shown in party input panel):
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --autorun-waiting true --autorun-cycle 60
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --autorun-waiting false   # hide after turn resolves

# N-player threshold — auto-fire when N players (not all) are ready:
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --autorun-threshold 2   # fire when 2 ready
python3 ${CLAUDE_SKILL_DIR}/display/push_stats.py --autorun-threshold 0   # reset to player count
# While the initiative tracker runs (--turn-order), threshold 0 means 1: the active
# player's message goes through without waiting for the others. Changing the
# threshold or starting the fight also releases messages already waiting.
```

**Player input queue — `display/check_input.py`:**
```bash
# Called at the start of each turn BEFORE processing the player's message.
# Drains any actions queued from the display companion (e.g. iPad) and prints them.
# Output: "[Max of Thraxx]: I draw my rapier" — empty if nothing queued. Clears the display indicator.
python3 ${CLAUDE_SKILL_DIR}/display/check_input.py
```

If `check_input.py` returns output, prepend it to the player's terminal input when forming the turn:
- Only queued input: treat as the full player action this turn
- Queued input + terminal input: merge as `[Character]: <queued>\n[Character]: <terminal>`
- Empty queue: proceed as normal (use only terminal input)

---

**When to push stats:**
- `/dm:dnd load` → `--replace-players --json` (full stats) + `--spell-slots` + `--factions` + `--scene` (where the party is), then `calendar.py -c <campaign> push` for the clock and the calendar (`--world-time` by hand only when the campaign has no calendar)
- Party arrives somewhere new (inn, town, castle, mine, crypt, forest, ship…) → `--scene NAME`, before narrating the arrival. It sets the music too, so push it every time the place really changes — not for a room inside the same place. Combat music is automatic with `--turn-order` / `--turn-clear`.
- **Ambient sounds** play under the music by themselves: the place's (`--scene`: chatter in an inn or a town, crickets at night or in a swamp, the river by the sea, drips in caves, mines, dungeons and crypts, the crackle of `fire`) and the weather's (the calendar's rain, storm, wind or snow — not under ground). When the fiction differs, set them by hand: `python3 ${CLAUDE_SKILL_DIR}/display/ambience.py rain|storm|wind` (weather) or `fire|river|night|cave|crowd` (place) — a campfire in the forest, a storm that the calendar did not roll — `ambience.py none [place|weather]` to silence, `ambience.py auto` to give it back to the scene and the calendar. They follow each device's music switch and volume.
- HP change → `--player NAME --hp <current> <max>`
- Temp HP gained/lost → `--player NAME --temp-hp N` (0 to clear)
- XP awarded → `--player NAME --xp <current> <next>`
- Second Wind used/recovered → `--player NAME --second-wind false/true`
- Hit die spent → `--player NAME --hit-dice-use`; restored → `--hit-dice-restore N`
- Spell slot used → `--player NAME --slot-use <level>`; restored → `--slot-restore <level>`
- Condition gained → `--player NAME --conditions-add "Name"`; removed → `--conditions-remove "Name"`
- Condition with a set length ("until the end of its next turn", "for 1 minute") → add it as `"Name:1r"` / `"Name:10r"` / `"Name:10m"` / `"Name:1h"`. The pill shows what is left; rounds go down each time the tracker reaches that character (`--turn-current`), minutes and hours run on the clock, and at zero the display removes the condition and announces it. A save that ends it early is still yours: `--conditions-remove`. Sending the same turn twice does not count twice
- Concentration started → `--player NAME --concentrate "Spell"`; ended → `--concentrate ""`
- PC at 0 HP → just push the HP: the death-save track appears on their card and their phone gets the roll on their turn (outside a fight: one roll when they drop, then one each time you push `--death-save call`). Hit while down → `--death-save failure` (`crit` on a critical hit); stabilised → `--death-save stable` at once, in the call that reports the check, not later with the narration; healed → push the HP, the track goes away. See SKILL.md → *Death saving throws*
- Item picked up → `scripts/inventory.py add NAME "Item"`; dropped/used → `inventory.py remove NAME "Item"` (they update the sheet file and the display together; the bare `push_stats.py --inventory-add/--inventory-remove` changes the display only)
- Coins gained or spent → `scripts/inventory.py gain / pay / buy / sell / split`
- Timed effect starts → `--effect-start "NAME:SPELL:DURATION[:conc]"` bundled with narration send
- Timed effect ends → `--effect-end "NAME:SPELL"` bundled with narration send
- Faction standing changes → `--factions '[...]'` (full replace)
- Combat start → `--turn-order`; each turn → `--turn-current`; a creature dies → it leaves the order (`tracker.py hp`/`hit` at 0 HP, or `--turn-remove "<name>"`; a PC dead on three failed death saves leaves by itself — a dying PC at 0 HP stays, it still rolls); end → `--turn-clear`. Push `--turn-current` the moment a turn starts, not after narrating it: it is what buzzes that player's phone ("your turn") and warns the next one.
- Level up → push updated full stats
- Long rest → restore HP, hit dice, spell slots, second wind; `calendar.py rest long` moves the clock
- Any rest or time advance → `calendar.py advance / rest / time` — it updates the display's clock and calendar itself

**Keep the clock honest.** The world clock is continuity, not decoration. Narrate consistently with the time you last pushed, and advance it *deliberately* when an action costs time — a brief exchange is a few minutes, a search or a shopping trip is longer, a rest or a journey longer still. Never let the time of day drift on its own or silently reset between scenes. If the clock and the fiction ever disagree, reconcile it to the truth with `calendar.py set` / `time` rather than compounding the error; setting it *backward* to the correct time is fine and undoes nothing, since timed effects run on their own round/minute/hour durations in `tracker.py`, independent of the wall clock.

---

## While you were away… — `display/missed.py`

A personal recap for a player who missed a session, on their own screen only.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/missed.py absent                    # the PCs in state.md → absent:
python3 ${CLAUDE_SKILL_DIR}/display/missed.py add "Lyra" --session 4 << 'DNDEND'
Mentre eri a Vallombra a farti ricucire la spalla, Hernio e Lio…

Ti hanno messo da parte 12 mo e…
DNDEND
python3 ${CLAUDE_SKILL_DIR}/display/missed.py add "Lyra" --title "Mentre eri a Vallombra…" --text "…"
python3 ${CLAUDE_SKILL_DIR}/display/missed.py list [--unread]           # every recap, read or not
python3 ${CLAUDE_SKILL_DIR}/display/missed.py show "Lyra"               # what Lyra will find
python3 ${CLAUDE_SKILL_DIR}/display/missed.py remove <id>
```

- Kept in `<campaign>/missed.json`, so it waits across sessions with the display off. Character names as on the sheets (a part of the name that means one PC is enough). 3000 characters at most, 120–250 words read best; blank lines separate paragraphs.
- When that player opens the display with their character (logged in, or `?char=` on this PC), the unread recaps open full screen — several missed sessions on one card, oldest first. *Listen* reads it with the narrator's voice; *Got it* marks it read. The menu keeps *While you were away* to read again. The shared table screen and the other players never get it.
- The DM's screen lists every recap and whether its player has read it.

---

## Previously on… — `display/recap.py`

The recap at the start of a session, as a full-screen card on every screen.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/recap.py << 'DNDEND'
La compagnia si è divisa all'alba…

Sulla collina, Hernio e Lyra…
DNDEND
python3 ${CLAUDE_SKILL_DIR}/display/recap.py --title "Nelle puntate precedenti di Corona di Cenere…" < recap.txt
python3 ${CLAUDE_SKILL_DIR}/display/recap.py show     # what is on the screens
python3 ${CLAUDE_SKILL_DIR}/display/recap.py clear    # take it away
```

- The title is *Previously on…* in each screen's language unless `--title` gives one. Blank lines separate paragraphs; 4000 characters at most, 120–220 words read best.
- The card opens by itself on every screen when it arrives, and at load on a device that has not seen it yet (for half a day). *Listen* reads it with the narrator's voice, and it reads by itself where *Auto Narrate* is on. The menu opens it again while it is there. It is not added to the story, so a replay does not repeat it.

---

## Votes — `display/vote.py`

A question on the players' phones; the table decides.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/vote.py open "Destra o sinistra?" --option Destra --option Sinistra
python3 ${CLAUDE_SKILL_DIR}/display/vote.py open "Chi entra per primo?" --option Lio --option Hernio --group Collina
python3 ${CLAUDE_SKILL_DIR}/display/vote.py open "Accettate l'offerta?" --option Sì --option No --only "Ajeje, Lyra" --secret
python3 ${CLAUDE_SKILL_DIR}/display/vote.py show     # the count so far
python3 ${CLAUDE_SKILL_DIR}/display/vote.py close    # end it now, print the result
python3 ${CLAUDE_SKILL_DIR}/display/vote.py clear    # take it off every screen, open or ended
```

- 2 to 8 answers. Without `--group` / `--only` every character at the table votes. A new `open` replaces the vote on the screens.
- Each voter answers on their own screen (the table / DM screen can vote for a player without a phone) and can change the answer while the vote is open. The count grows on every screen, or shows only at the end with `--secret`.
- When everybody has voted the vote ends: a line in the story (`🗳 Destra o sinistra? — Destra 3 · Sinistra 1`, for the voters only when they are a part of the table) and `[[VOTE: …]]` for you from `check_input.py` / `autorun_wait.py`. A vote you `close` prints its result at once and is not reported again.
- An ended vote stays in the players' menu with its result until the next one. When it is done with, `clear` takes it away; `push_stats.py --clear` (at every load) does it too, so last session's vote never greets the table.

---

## Downtime — `display/downtime.py`

What the characters do between adventures, chosen on the players' own screens. The stretch, the choices and the long projects live in `<campaign>/downtime.json`, so they wait for you even if the display is switched off in between.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/downtime.py open 7 --note "Una settimana a Vallombra, in attesa della neve"
python3 ${CLAUDE_SKILL_DIR}/display/downtime.py open 10 --only "Lyra, Hernio"   # only these characters
python3 ${CLAUDE_SKILL_DIR}/display/downtime.py show                            # who chose what so far
python3 ${CLAUDE_SKILL_DIR}/display/downtime.py close --charge                  # outcomes, projects moved on, costs paid
python3 ${CLAUDE_SKILL_DIR}/display/downtime.py close                           # the same, costs only reported
python3 ${CLAUDE_SKILL_DIR}/display/downtime.py cancel                          # close it with nothing done
python3 ${CLAUDE_SKILL_DIR}/display/downtime.py projects                        # the long projects, finished ones too
```

| Activity | What `close` works out (PHB 2014 p. 187) |
|---|---|
| craft | 5 gp of the item's value per day, raw materials for half of that; finished when the work reaches the price written in the choice ("Pozione di guarigione 50 mo"). Needs the tools' proficiency. |
| work | a modest lifestyle paid (wealthy with Performance, comfortable in a guild) |
| recuperate | at least 3 days: DC 15 Constitution save — one effect that stops HP recovery ends, or advantage against one disease or poison for 24 h |
| research | 1 gp a day; you decide what is found (one or two real leads) |
| train | a language or a tool: 250 days in all at 1 gp a day, with a teacher; the days add up across stretches |
| carouse | the lifestyle's cost; roll on your carousing table |
| business | running a business (DMG p. 129): with the party's stronghold, `close` rolls d100 + days (max 30) − 10 per unpaid debt on it — it costs 1½, 1 or ½ of the upkeep of those days, covers itself, or earns 1d6 / 2d8 / 3d10 × 5 gp into the common fund; without one, the line reminds you of the table |
| other | what the player wrote; you decide |

- When every player has chosen, `[[DOWNTIME: every player has chosen … Lyra: train (Elfico); …]]` arrives with `check_input.py` — information, not an action.
- `close --charge` pays each cost with `inventory.py pay`; one that cannot be paid is reported and left to you.
- `--campaign NAME` works on another campaign; only the campaign on the display talks to the display.

---

## Stronghold — `display/stronghold.py`

The party's own place, in `<campaign>/stronghold.json` (DMG 2014 pp. 127-129). Every screen has an **Our stronghold** panel: the works, the upkeep and when it is due, the staff, the improvements, what happened.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py kinds        # cost, days, upkeep, staff for each kind
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py found "Torre di Vallombra" --kind tower --place Vallombra --build --pay fund
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py found "La Rana Ubriaca" --kind inn_town --place Brezza   # owned already
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py show
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py present on   # someone of the party oversees the works (off: a third of the pace)
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py pass 7       # days that pass without calendar.py
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py upkeep [pay] [--from "Lyra"]
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py hire "Berta" --role castellana [--wage 2gp]   /   fire "Berta"
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py improve "Biblioteca" --cost 500gp --days 20 [--upkeep 1gp] [--pay fund]
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py business 10 --by Lyra     # what downtime.py close does for "business"
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py set --upkeep 30gp --skilled 10 --untrained 2 --place "…" --note "…"
python3 ${CLAUDE_SKILL_DIR}/display/stronghold.py close
```

- Kinds: `abbey`, `farm`, `guildhall`, `hunting_lodge`, `inn_rural`, `inn_town`, `keep`, `noble_estate`, `outpost`, `palace`, `shop`, `temple_large`, `temple_small`, `tower`, `trading_post` (Italian names work: `torre`, `locanda`, `fortezza`…), or `custom` with `--upkeep`. The ones not in the DMG's building table need `--cost` and `--days` to be built.
- The upkeep in the table already pays the staff; `--wage` on a named hireling adds to it, and so does a finished improvement's `--upkeep`.
- Time: `calendar.py advance` / `rest` call it (`Stronghold:` lines). Works: one day per day with `present on`, one in three without (DMG: each day away adds three). Upkeep: counted from the day it stands, billed every 30 days from the common fund (`treasury.py`); what the fund cannot cover becomes a debt (`⚠ Stronghold: … NOT paid`) and each unpaid bill gives −10 to business rolls until `upkeep pay` settles everything.
- `--pay fund` on `found --build` and `improve` takes the cost from the common fund (refused, with nothing changed, if it is short); without it the cost is yours to apply.

---

## Group Checks — `display/group_check.py`

The same check for several characters at once, each with their own bonus; the group succeeds when at least half succeed (PHB 2014 p. 175).

```bash
python3 ${CLAUDE_SKILL_DIR}/display/group_check.py Stealth --dc 13
python3 ${CLAUDE_SKILL_DIR}/display/group_check.py Furtività --dc 13 --group Collina      # a split party's group
python3 ${CLAUDE_SKILL_DIR}/display/group_check.py Athletics --dc 15 --who "Lyra, Hernio"
python3 ${CLAUDE_SKILL_DIR}/display/group_check.py Survival --dc 12 --advantage advantage
python3 ${CLAUDE_SKILL_DIR}/display/group_check.py Strength --dc 10                      # a plain ability check
```

- Skills and abilities in English or Italian. The bonus is the skill's row on the sheet, else the ability modifier. Disadvantage comes by itself from an exhaustion level in the sheet's Conditions and, for Stealth, from armour the AC line says hampers it; `--advantage` applies to everyone (advantage and disadvantage cancel).
- One request per phone (a player without a phone rolls on the table screen). The script waits up to `--timeout` seconds (180), prints each roll (`Lyra: 15 (d20 12+3) — success`) and `→ 3 of 4 succeed …: the GROUP SUCCEEDS`, and puts `🎲 Prova di gruppo — Furtività (CD 13): 3 su 4 ci riescono — RIUSCITA` in the story (in the campaign's language).
- **Help:** any roll you ask of a character shows on the other players' phones as "🤝 Help <name>". A tap gives that roll advantage (or cancels its disadvantage) — the server rolls it with advantage whatever the phone sends — and the result says `helped by <name>` (in `send.py --wait` output too). In a group check the helper's own roll is dropped and the script lists them as `helped instead of rolling`. One helper per roll.

---

## Chases — `display/chase.py`

A quarry and its pursuers on one line, kept by the display (DMG 2014 pp. 252-255). Every runner's phone has a Chase panel: the line, the distances, whose turn; on their own turn **run** (speed), **dash** (twice it) or **give up**.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/chase.py start --quarry "Ladro:speed=9,con=1,dex=3,stealth=5" --pursuers "Lyra, Hernio, Guardia" --gap 18 --setting urban
python3 ${CLAUDE_SKILL_DIR}/display/chase.py start --quarry "Lyra, Hernio" --pursuers "Thug:2" --gap 12 --setting wild
python3 ${CLAUDE_SKILL_DIR}/display/chase.py act "Ladro" dash        # a creature's turn: move | dash | stop
python3 ${CLAUDE_SKILL_DIR}/display/chase.py adjust "Hernio" -3      # a complication cost 3 m (+3 for a shortcut)
python3 ${CLAUDE_SKILL_DIR}/display/chase.py sight off               # out of the lead pursuer's sight: escape checks this round
python3 ${CLAUDE_SKILL_DIR}/display/chase.py cover crowded|normal|open
python3 ${CLAUDE_SKILL_DIR}/display/chase.py mark "Lyra" escaped     # escaped | caught | out | in
python3 ${CLAUDE_SKILL_DIR}/display/chase.py show
python3 ${CLAUDE_SKILL_DIR}/display/chase.py end
```

- Who runs: a name with a sheet is a PC (speed, CON, DEX, Stealth, passive Perception from the sheet); anything else is a creature, `Name:key=value,…` (`speed` in metres, `con`, `dex`, `stealth`, `passive`) or a name the SRD knows (`Thug:2` = two thugs). Initiative is d20 + DEX, rolled at the start.
- Dashes: 3 + CON modifier are free; each one after asks a DC 10 Constitution save (rolled by the display) or a level of exhaustion — level 2 halves the speed, 5 takes the runner out. Those levels go with a short or long rest afterwards (DMG): apply them on the sheet when they matter after the chase.
- Complications: at the end of each turn a d20, 1-10 = the urban or wilderness complication of that number for the NEXT runner; it shows on that runner's phone with its check and what a failure costs. Ask the roll, then apply the failure (`adjust`, damage with the usual tools, a condition).
- Caught: a pursuer stops at the first quarry it reaches and catches that one only; a quarry that has not had its first turn yet is never caught — the pursuer ends on its heels (`[[CHASE: … on X's heels …]]`) and X still takes its turn. `start` warns when a pursuer's dash covers the whole lead: make `--gap` bigger.
- Escape: at the end of a round with `sight off`, each quarry rolls Dexterity (Stealth) against the pursuers' best passive Perception (advantage with `cover crowded`, disadvantage with `open`); creatures roll by themselves, a PC quarry is asked (a line tells you the DC) and you `mark` the result. `sight` goes back on at every new round.
- A player's turn reaches you as `[[CHASE: Lyra dashes 18 m; complication for Guardia (crowd): …. Now Guardia's turn: chase.py act "Guardia" move|dash|stop.]]` from `check_input.py`, and ends an autorun wait. Your own `act` prints the same at once.

---

## Attacks — `scripts/attacks.py`

The weapons and attack spells of a sheet's `## Attacks` table, rolled to hit and for damage in one go. The players' **Attacks** panel is built on it; from the command line it serves roll_mode auto.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/attacks.py -c $CAMP list "Lyra"
python3 ${CLAUDE_SKILL_DIR}/scripts/attacks.py -c $CAMP roll "Lyra" "stocco" --target "Goblin 1" [--advantage|--disadvantage] [--extra]
python3 ${CLAUDE_SKILL_DIR}/scripts/attacks.py -c $CAMP roll "Ajeje" "martello" --alt 1     # the Versatile damage from the notes
```

- **What it reads.** `| Name | Attack Bonus | Damage | Type | Notes |`. The first dice expression of Damage is the damage; a Notes part with another one (`Versatile: 1d10+4 a due mani`) is an alternative (`--alt 1`), one written `+1d6` (`Attacco furtivo +1d6`) an extra (`--extra`). A row with no bonus cannot be rolled. A bonus written as a DC (`CD 12`, `DC 13`) makes the row a save attack: no d20, the damage rolled once (no critical), the ability read from the row (`TS Destrezza`, `DEX save`; abbreviations only in capitals), `metà`/`half` in the notes = half on a success, `nessun danno`/`no damage` = nothing.
- **A natural 20** doubles every damage die (the extra too); the bonus is added once. Advantage rolls two d20 and keeps the higher.
- **From the panel** the server writes the line in the story (`⚔ Lyra → Goblin 1 · Stocco: 19 per colpire (d20 14 +5) · 6 danni (perforante, 1d8+3: 3)`) and stages the player's action, ready, in the same language (`⚔ Stocco → Goblin 1: 19 per colpire (d20 14 +5) · 6 danni (…)` — *do not roll again*; see SKILL.md → *Attacks from the phone*). The panel's target list is the initiative order minus the party.
- **Ammunition.** A row whose name is a bow, a crossbow, a sling or a blowgun (or whose notes say *Munizioni* / *Ammunition* and name one) spends one piece of its kind with every roll, from the panel and from `roll` alike, and the line ends with what is left (`· frecce rimaste: 18`). With none left the roll is refused; with no number on the sheet it is rolled and nothing is spent.

## Wild Shape and Polymorph — `display/shapes.py`

A character in a creature's body (PHB 2014 pp. 66-67 for Wild Shape; Polymorph p. 266, Animal Shapes p. 212, Shapechange p. 274, True Polymorph p. 283). The form comes from the SRD, in the campaign's language: AC, hit points, speed, attacks and traits. Kept in `<campaign>/shapes.json`.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/shapes.py wild "Rovo" "lupo"                    # [--moon] [--free]
python3 ${CLAUDE_SKILL_DIR}/display/shapes.py spell "Lyra" "orso bruno" --spell polymorph --by "Vardamir"   # [--cr N]
python3 ${CLAUDE_SKILL_DIR}/display/shapes.py spell "Rovo" "tigre" --spell animal-shapes   # shapechange | true-polymorph
python3 ${CLAUDE_SKILL_DIR}/display/shapes.py hit "Rovo" 9          # heal "Rovo" 4
python3 ${CLAUDE_SKILL_DIR}/display/shapes.py end "Rovo"            # bonus action, the spell ends, concentration broken
python3 ${CLAUDE_SKILL_DIR}/display/shapes.py rest "Rovo"           # Wild Shape uses back by hand
python3 ${CLAUDE_SKILL_DIR}/display/shapes.py list | show "Rovo"
```

- **Wild Shape** reads the druid level and the circle from the sheet's `**Class:**` (`Druido (Circolo della Luna)`, or `--moon`): 2nd level CR 1/4, no flying or swimming speed; 4th CR 1/2, no flying; 8th CR 1; the Circle of the Moon CR 1 from the 2nd level and level ÷ 3 from the 6th (the flying and swimming limits still apply). Two uses, back after a short or long rest (`rest.py` and the Rest panel do it by themselves; unlimited at 20th); it lasts half the druid level in hours.
- **Spells:** `polymorph` and `true-polymorph` take a form of CR up to the target's level (`--cr` when the sheet has none), beasts only for Polymorph; `animal-shapes` a beast of CR 4 or less, Large or smaller, for 24 hours; `shapechange` any creature but constructs and undead. `--by` names the caster whose concentration holds it — when it breaks, `end`.
- **Hit points.** While the form lasts **any HP push for that character is damage (or healing) to the form**: `combat.py`/`push_stats.py --hp` as usual, and the display keeps the character's own hit points under it. When the form drops to 0 the character is back and the damage left over comes off their own (not unconscious unless that brings them to 0); `check_input.py` gives you `[[SHAPE: … is back in their own shape …]]`. Damage to a concentrating character in a form still asks the concentration save. `hit`/`heal` do the same from the command line.
- **The table:** the player's card shows the form and its hit points (`🐾 Lupo 9/11`), every screen gets a notice when someone changes shape or comes back, and the **Attacks panel rolls the form's attacks** (the bite, not the sword). When the form's hours are over, `calendar.py advance` ends it and prints `🐾 Shapes: …`.
- What the form keeps is the rule's, not the script's: Wild Shape keeps INT, WIS and CHA, skills and save proficiencies, cannot cast spells but keeps concentration; Polymorph replaces the mental scores too and allows no speech or spells. Say it when it matters.

## Ammunition — `scripts/ammo.py`

Arrows, bolts, sling bullets and blowgun needles counted on the sheet (PHB 2014 p. 146): one piece per attack, half of what was spent found again after the battle with a minute of searching.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ammo.py -c $CAMP show "Lyra"                  # what is left, line by line
python3 ${CLAUDE_SKILL_DIR}/scripts/ammo.py -c $CAMP spend "Lyra" [--kind arrow] [--n 2]
python3 ${CLAUDE_SKILL_DIR}/scripts/ammo.py -c $CAMP spent                        # what this fight has cost
python3 ${CLAUDE_SKILL_DIR}/scripts/ammo.py -c $CAMP recover [--who "Lyra"]       # half back, rounded down
python3 ${CLAUDE_SKILL_DIR}/scripts/ammo.py -c $CAMP recover --none               # nothing can be found
```

- **What it reads.** Any equipment line with the kind's word and a number: `Frecce ×20`, `20 frecce`, `Faretra con 20 frecce`, `Arco corto con faretra e 20 frecce`, `Frecce (20)`, `Aghi: 5`. Kinds: `arrow` (frecce), `bolt` (quadrelli), `bullet` (proiettili da fionda), `needle` (aghi da cerbottana). Spending rewrites only that number; a line that is only the ammunition goes with the last piece. Magic ones (`Frecce +1 ×2`) are spent last; what comes back goes to the plain ones.
- **The fight's count** is kept in `<campaign>/ammo.json` until `recover`; `tracker.py clear` runs it at the end of the encounter and prints `🏹 Lyra finds again 2 of 5 arrows`.

---

## Rests — `scripts/rest.py`

Short and long rests on the sheet, and on the players' own screens.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/rest.py open short                       # every character at the table rests
python3 ${CLAUDE_SKILL_DIR}/scripts/rest.py open long --only "Lyra, Hernio"  # only these
python3 ${CLAUDE_SKILL_DIR}/scripts/rest.py status                           # who has finished
python3 ${CLAUDE_SKILL_DIR}/scripts/rest.py close                            # end it now (prints who had not finished)
python3 ${CLAUDE_SKILL_DIR}/scripts/rest.py -c $CAMP show "Ajeje"            # HP and Hit Dice
python3 ${CLAUDE_SKILL_DIR}/scripts/rest.py -c $CAMP hd "Ajeje" --count 2    # spend Hit Dice, rolled here
python3 ${CLAUDE_SKILL_DIR}/scripts/rest.py -c $CAMP short "Ajeje"           # the short rest is over for Ajeje
python3 ${CLAUDE_SKILL_DIR}/scripts/rest.py -c $CAMP long "Ajeje"            # a long rest
```

- **What it reads.** `**HP:** 6 / 17 | **Temp HP:** 4`, `**Hit Dice:** 2d10 (remaining: 2)`, `**Death Saves:** …`, the CON column of the Ability Scores table, the Spell Slots table, and *Warlock* in the Class. When the display holds a live HP or Hit Dice count (your `--stat-hp` pushes), that count wins over the sheet's — keep the sheet lines in this format.
- **A Hit Die** heals the die plus CON (never less than 0), up to the maximum; it is refused at full HP or with none left. **The end of a short rest** gives a Warlock's pact slots back and sets Second Wind ready on the display. **A long rest**: HP to the maximum, temporary HP gone, half the Hit Dice back (at least one; all of them under ruleset 2024), every spell slot back, death saves cleared.
- **From the screens.** `open` shows the Rest panel on each resting player's screen (the DM's screen can act for any of them). What they do arrives as `[[REST: Ajeje spent a Hit Die: d10 rolled 4 +3 CON = 7 HP — now 13/17 HP, 1 of 2 Hit Dice left. Already on the sheet and the display.]]`, `[[REST: … finished the short rest …]]`, `[[REST: … finished the long rest …]]`, and `[[REST: the long rest is over for everybody …]]` when the last one is done (the rest then closes by itself).
- A mistake (no Hit Dice left, HP already full, no HP line on the sheet) changes nothing and exits non-zero.

---

## Spellbook — `scripts/spellbook.py`

A caster's spells and slots, read from and written to the character sheet. The players' **Spellbook** panel is built on it.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/spellbook.py -c $CAMP show "Vardamir"
python3 ${CLAUDE_SKILL_DIR}/scripts/spellbook.py -c $CAMP cast "Vardamir" "parola guaritrice"      # a slot of the spell's level
python3 ${CLAUDE_SKILL_DIR}/scripts/spellbook.py -c $CAMP cast "Vardamir" "cura ferite" --level 2   # a higher slot
python3 ${CLAUDE_SKILL_DIR}/scripts/spellbook.py -c $CAMP restore "Vardamir" --level 1              # one slot back
python3 ${CLAUDE_SKILL_DIR}/scripts/spellbook.py -c $CAMP restore "Vardamir"                        # all of them: a long rest
```

- **What it reads.** Slots from the table under `## Spell Slots` (`| 1st | 3 | 1 |` = level, total, used); the line in italics under it (casting ability, save DC, attack bonus) is shown as it is. Spells from the bullets under `## Known Spells / Cantrips`: `- **Cantrips:** a, b` / `- **1st level:** c, d` (Italian labels — *Trucchetti*, *1° livello* — are read the same way). A note in brackets after a name is kept as a note.
- **What the SRD adds.** For a spell the SRD has (Italian names understood): level, casting time, range, duration, components, concentration, ritual, and the full text on the panel, in the display's language. A spell that is not in the SRD is listed with the level its line gives; its text is yours to tell.
- `cast` marks one slot of the spell's level (`--level N` for a higher one), refuses when none is left or the spell is not on the sheet, and costs nothing for a cantrip. `restore` gives one slot of `--level` back, or all of them. Both write the sheet and send the new count to the display. A character or a spell can be named by any part of the name that means one only. A mistake changes nothing.
- **From the panel.** A player opens *Spellbook* on their own screen (the DM's screen can open any caster's), reads a spell and casts it with two taps. The server checks the slot against the display's live count, marks the sheet, updates the party cards, sets concentration if the spell needs it and leaves you a line: `[[SPELL: Vardamir cast Parola guaritrice from the spellbook with a 1st-level slot (1 of 3 left) — the slot is already marked … do not mark it again …]]`. Letting go of concentration from the panel sends `[[SPELL: Vardamir stopped concentrating on …]]`. When a PC who is concentrating takes damage (an HP push that lowers HP or temporary HP), the display puts the Constitution save on their screen (DC 10 or half the damage; modifier from the sheet's Saving Throws; advantage with War Caster) and reports `[[CONCENTRATION: Lyra took 13 damage and rolled 7 … against DC 10: concentration on Benedizione is broken …]]` — the spell is already cleared on the display. At 0 HP it ends with no roll. These arrive with the next `check_input.py`, like shop sales.
- **Keeping it right.** When a character learns a spell or gains slots (level up), edit those two sections of the sheet in the same format. After a long rest run `restore "<Char>"` for every caster. Do not also use `send.py --stat-slot-use` for a cast already made from the panel or with `spellbook.py cast`.

---

## Shop — `display/shop.py`

Put a shop's price list on the players' screens. Each player buys from their own phone (tap **Buy**, then **Confirm**) and the display applies the purchase at once with `inventory.py`: coins off the sheet with change, item on it, stock down. Nothing to add up, nothing to remember.

```bash
# One item per line:  name | price | stock | note      (stock and note optional)
python3 ${CLAUDE_SKILL_DIR}/display/shop.py open "Emporio di Brakka" --keeper "Brakka" --note "Odore di spezie" << 'DNDEND'
Corda di canapa (15 m) | 1gp
Pozione di guarigione | 50gp | 3 | sigillo di cera rossa
Razioni (1 giorno) | 5sp
[weapons] Spada corta | 10gp | 1
[armour] Scudo | 10gp
DNDEND

# Only who is inside sees it (Aerendyl and Finocchio stayed at the inn):
python3 ${CLAUDE_SKILL_DIR}/display/shop.py open "Fucina di Ugo" --only "Berta Tully" << 'DNDEND'
Chiodi da rocciatore (10) | 5cp
DNDEND

python3 ${CLAUDE_SKILL_DIR}/display/shop.py show     # what is on sale now, with the stock left
python3 ${CLAUDE_SKILL_DIR}/display/shop.py close    # when the party leaves
```

- **Only the characters inside see it:** `--only "A, B"` or `--group <name>` (split party). The others' screens show nothing and the server refuses their purchases. No `--only`/`--group` = every screen: right only when the whole party is in the shop.
- Prices in `pp gp ep sp cp` (Italian `mp mo me ma mr` too). No stock = it never runs out. `[weapons]` / `[armour]` in front of a name files the item in that list of the buyer's sheet.
- Use SRD prices as the baseline and move them for the place (frontier markup, a grateful merchant's discount). To change a price or restock, `open` the shop again with the new list — it replaces the old one.
- **What was sold** reaches you with the next `check_input.py` / `autorun_wait.py` as `[[SHOP: Aldric bought Corda di canapa (15 m) for 1gp at "Emporio di Brakka" — already paid and added to the sheet …]]`. It is information, not an action: **do not charge or add it again**; mention it in the narration only if it matters.
- Haggling, selling to the merchant, and anything not on the list are ordinary actions: play them out, then apply the result with `inventory.py buy --price … / sell --price …`.
- Open a shop when the party walks into one and wants to look at the goods; close it when they leave. Keep the list to what this shop would really stock (10–20 lines), not the whole equipment chapter.

---

## Common Fund — `display/treasury.py`

The party's own purse, in `<campaign>/treasury.json`: coins that belong to the group, with who moved what and why.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/treasury.py add 120gp --reason "Ricompensa del borgomastro"   # creates the fund the first time
python3 ${CLAUDE_SKILL_DIR}/display/treasury.py spend 2gp 5sp --reason "Due notti alla Rana Ubriaca"
python3 ${CLAUDE_SKILL_DIR}/display/treasury.py deposit "Lyra" 10gp       # from Lyra's sheet into the fund
python3 ${CLAUDE_SKILL_DIR}/display/treasury.py withdraw "Hernio" 5gp     # from the fund onto Hernio's sheet
python3 ${CLAUDE_SKILL_DIR}/display/treasury.py show                      # the coins and the last movements
python3 ${CLAUDE_SKILL_DIR}/display/treasury.py history --all
python3 ${CLAUDE_SKILL_DIR}/display/treasury.py close                     # no fund any more (prints what was left)
```

- Coins in `pp gp ep sp cp` (`mp mo me ma mr` too); change is made as on a sheet. `spend`, `withdraw` and a purchase refuse what the fund cannot cover, and nothing moves.
- From the phone: the **Common fund** panel shows the coins and the history; a character puts in or takes out an amount of one coin. At an open shop the buyer chooses **I pay** or **Common fund**: the fund pays, the item goes on the buyer's sheet, and the `[[SHOP: …]]` line says it was paid from the fund.
- What the players do reaches you as `[[TREASURY: …]]` lines from `check_input.py` — already applied, information only. Your own `add` / `spend` are not reported back.
- No fund, no panel: it exists from the first `add` or `deposit`.

---

## Tracker Script — `scripts/tracker.py`

**Legendary creatures:** `tracker.py -c <campaign> legendary "<name>" set [--as "Adult Red Dragon"] [--actions 3] [--resist 3] [--lair]` — with `--as` (or a name the SRD knows exactly) the options and their costs and the 3 legendary actions / 3 Legendary Resistances come from the SRD. `use ["Wing Attack" | --cost 2]` spends actions (refused when not enough are left), `resist` spends a Legendary Resistance, `lair "<action>"` records the lair action (refused if it is the one used last round), `reset` for a new day, `off`. When the turn moves with `push_stats.py --turn-current` / `--turn-round`, push_stats prints: the actions back at the start of the creature's turn; after every other creature's turn, that a legendary action may follow and which options it can still pay; the lair action at initiative count 20, losing ties (from the initiative numbers `combat.py init` puts in the turn order). `status` and the DM's screen show what is left; `clear` refills the actions and forgets the last lair action, but keeps Legendary Resistance for the day.

**Morale (DMG p. 273, optional — `morale: on` in state.md's Session Flags):** `tracker.py -c <campaign> morale "<name>" set --group <band> [--leader] [--as "<SRD creature>" | --wis N --cha N] [--fearless]`; `morale "<name or band>" roll [--dis | --fail]` (Wisdom save DC 10; a band rolls with its leader, else its best Charisma; marks who broke); `morale "<name>" off`. With the flag, `hit` and `hp` print `🏳 Morale: …` lines when a check is due (half HP for the first time; the leader down; half the band down, said once) and the DM's screen tags the creature `🏳 morale?`; without it nothing is prompted.
Tracks conditions, concentration, timed effects, and death saves. State persists at `~/.claude/dnd/campaigns/<name>/tracker.json`.

```bash
CAMP=my-campaign

# Timed effects — duration: 10r (rounds), 60m (minutes), 8h (hours), indef
# Append 'conc' to mark as concentration (auto-sets concentration field)
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP effect start "Max of Thraxx" "Web" 10r conc
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP effect start "Ethros the 19th" "Disguise Self" 1h
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP effect start "Ethros the 19th" "Hunter's Mark" indef
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP effect end   "Max of Thraxx" "Web"   # narrative end (broken/dispelled)
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP effect tick  "Max of Thraxx"         # call on actor's turn — decrements rounds, prints expiry

# Conditions — an optional duration (3r / 10m / 1h) makes it end by itself on `effect tick`
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP condition add "Ethros the 19th" poisoned
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP condition add "Ethros the 19th" frightened 3r
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP condition remove "Ethros the 19th" poisoned
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP condition clear "Ethros the 19th"

# Concentration (auto-clears previous if switching spells)
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP concentrate "Max of Thraxx" "Bless"
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP concentrate "Max of Thraxx" break
# Hit points (and AC) of monsters and NPCs, shown on the DM's screen (/dm-screen); `clear` empties them
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP hp "Isolda" 29 --max 52 --ac 14
# Damage to a monster or an NPC: off its HP when set; when it concentrates, rolls its CON save
# (DC 10 or half the damage) and breaks the concentration on a failure — at 0 HP (or --down) it just ends
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP hit "Isolda" 14 --con 3          # --adv for War Caster

# Death saves
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP saves "Ethros the 19th" success
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP saves "Ethros the 19th" failure
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP saves "Ethros the 19th" stable
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP saves "Ethros the 19th" reset

# Status / clear
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP status
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP status "Ethros the 19th"
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP clear           # conditions + concentration + effects
python3 ${CLAUDE_SKILL_DIR}/scripts/tracker.py -c $CAMP clear --all     # also clears death saves
```

**When to run:** condition applied/removed; caster begins/loses concentration (immediately, not end of turn); PC drops to 0 HP; each death save rolled; end of encounter → `clear`. With the display running the death saves are rolled and counted there (SKILL.md → *Death saving throws*): `saves` is for a table with no display, and each step it records is mirrored on the display's card.

---

## Calendar Script — `scripts/calendar.py`

The in-world date and time, and with them the season, the moon, the weather and what is coming. **Every command that changes something also updates the display** — the world clock and the players' Calendar panel — so there is no separate `--world-time` push to remember.

```bash
# One-time setup, from the Calendar block of world.md (run during /dm:dnd new, or at the first load):
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP init \
    --date "15 Harvestmoon 1247" --time "morning" --era "AR" \
    --months "Frostfall,Deepwinter,Thawmonth,Seedtime,Bloomtide,Highsun,Harvestmoon,Duskfall" \
    --month-length 30 \
    --day-names "Sunday,Moonday,Ironday,Windday,Earthday,Fireday,Starday" \
    --seasons "Winter:Frostfall,Deepwinter;Spring:Thawmonth,Seedtime;Summer:Bloomtide,Highsun;Autumn:Harvestmoon,Duskfall" \
    --moon "Selune:28" --full-moon "20 Harvestmoon 1247" \
    --climate temperate                      # cold | temperate | warm | arid

# Add or change era / seasons / moon / climate later — only what you pass changes:
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP setup --moon "Vela:29" --full-moon "16 Brumosa 1147"

# Time advancement
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP advance 8 hours
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP advance 30 minutes   # minutes add up; the hour turns at 60
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP advance 2 days
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP rest short   # +1 hour
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP rest long    # +8 hours

# Query / manual set
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP now          # date, season, weather, moon, next events
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP set "22 Harvestmoon 1247" evening
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP time night   # dawn morning midday afternoon dusk evening night midnight

# Weather — keys: clear cloudy overcast fog rain storm snow windy · freezing cold mild warm hot
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP weather roll                 # from season and climate
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP weather set fog cold --text "nebbia che non si alza"
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP weather auto on              # every new day rolls its own
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP weather set snow freezing --wind strong --precip heavy --extreme cold

# Coming events
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP event add "Notte delle Lanterne Basse" "30 Brumosa" --yearly --note "festa di Morwen"
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP event add "Dieta d'Inverno" "21 Lungabuio 1147"
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP event add "Il rito della Confraternita" "16 Brumosa 1147" --secret
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP event remove "Dieta d'Inverno"
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP events

# Send the clock and the calendar to the display again (after /dm:dnd load or a --clear)
python3 ${CLAUDE_SKILL_DIR}/scripts/calendar.py -c $CAMP push
```

- **Seasons** say which months they hold. The weather roll needs to know which is the winter: names like Winter / Inverno / Hiver are recognised, anything else takes `Name=winter:Month,…` (`winter`, `spring`, `summer`, `autumn`).
- **Moon:** a cycle length and the date of one full moon; the script and the players' calendar work out every phase from that.
- **Weather** is stored as keys the display translates into each player's language; `--text` replaces them with your own words (keep the key right — it picks the icon and the sky). With `weather auto on` the script rolls when a day begins and prints the result: **narrate it**. Yesterday's weather often lingers. Without it, the script reminds you at each new day that the weather is still what you last set. A roll also gives the wind (`none`/`light`/`strong`), the precipitation (`none`/`light`/`heavy`) and an extreme cold or heat, with the DMG's d20s (p. 109); `weather set` takes them as `--wind`, `--precip`, `--extreme cold|heat` (without them, what the key says: a storm is strong wind and heavy rain). Whatever does something to the game is printed as `⚠ …` lines — see *Weather effects* below.
- **Events** the players know about go on their calendar with the days to go; `--secret` ones are yours alone and are never sent. `--yearly` for a recurring feast (a date with no year). When time advances the script prints `★ TODAY: …` for an event that has come and `★ PASSED …` for one skipped over, and `☾ … is full tonight` — act on them.
- A campaign with an old `calendar.json` keeps working; `setup` adds what it lacks.

**When to run:** after every rest; after significant travel or time skip; when the time of day changes in the fiction (`time`); when the weather changes (`weather set`, or leave it to `weather auto on`); when the party learns of a dated event (`event add`); when manually updating `state.md` date — use `calendar.py set` to keep them in sync.

## Weather effects — `scripts/weather.py`

What the calendar's weather does to the game (DMG 2014 pp. 109-110), and the hours out in extreme cold or heat.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/weather.py -c $CAMP show                      # today's weather and what it does
python3 ${CLAUDE_SKILL_DIR}/scripts/weather.py -c $CAMP expose --hours 3          # everyone at the table, out in it 3 hours
python3 ${CLAUDE_SKILL_DIR}/scripts/weather.py -c $CAMP expose --hours 2 --only "Lyra, Hernio" --gear "Lyra" --adapted "Berta"
python3 ${CLAUDE_SKILL_DIR}/scripts/weather.py -c $CAMP expose --hours 4 --no-water --start 3   # heat, from the 3rd hour
python3 ${CLAUDE_SKILL_DIR}/scripts/weather.py -c $CAMP expose --hours 1 --roll   # roll behind the screen, not on the phones
```

| Weather | Effect |
|---|---|
| strong wind | disadvantage on ranged weapon attacks and on Perception by hearing; open flames go out, fog is blown away; flying without magic: land at the end of the turn or fall |
| heavy rain or snow | lightly obscured: disadvantage on Perception by sight; pouring rain also puts out open flames and disadvantages hearing |
| fog | lightly obscured (PHB p. 183 — dense fog is heavily obscured: say so) |
| storm (strong wind + heavy rain) | at sea, no landmarks but a lighthouse, and disadvantage to find the way |
| extreme cold | DC 10 Constitution save at the end of every hour exposed, or a level of exhaustion; resistance or immunity to cold, cold-weather gear, adapted creatures succeed |
| extreme heat, no drinkable water | Constitution save at the end of every hour, DC 5 the first hour and +1 each hour after, or a level of exhaustion; disadvantage in medium or heavy armour or heavy clothing; resistance or immunity to fire, adapted creatures succeed |

- **Applied by itself:** the Attacks panel rolls ranged weapons (bows, crossbows, slings, rows whose notes say *a distanza*) with disadvantage in a strong wind — an advantage cancels it; `travel.py` takes 5 off the lookouts' passive Perception in wind, heavy rain or snow and fog (not on top of the fast pace's −5); `travel.py navigate` at sea in a storm rolls with disadvantage. Every screen shows the effects under the weather in the calendar, with a notice when they start; the DM's screen has them on its top line.
- **Exposure.** `calendar.py advance`/`rest` in extreme weather prints `❄ Extreme cold: … weather.py expose --hours N` — run it for those who were out in it, not for a party under a roof. It reads protection from the sheets (resistance, *Abiti da freddo* / cold-weather gear, medium or heavy armour for the heat's disadvantage); `--gear` and `--adapted` name the ones the sheet does not show. The saves go to the phones one hour at a time (`--roll` rolls them here); each failure adds a level of exhaustion on the display. In heat, with water in `supplies.py` (or not counted) nothing is rolled: pass `--no-water` when they have none.

---

## Supplies — `scripts/supplies.py`

The party's food, water and light, kept in `<campaign>/supplies.json` and spent by the clock: `calendar.py advance` and `calendar.py rest` burn the lit lights and, while the party is on the march, eat each new day's share. Every screen has a **Supplies** panel (days of food and water left, the stock, what is burning and for how long). A campaign without the file is never touched.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py set rations 30 water 20 torches 10 oil 2   # Italian: razioni acqua torce olio candele
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py add torches 5          # bought, found, foraged
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py use rations 2          # eaten or lost outside the clock
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py mouths 6               # who eats from it, animals included
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py march on --hot         # on the road: each day eats (hot: double water)
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py march off              # in town, at an inn
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py light torch --keep     # --keep lights the next one when it burns out
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py light lantern          # 6 hours on a flask of oil
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py light torch --by Lyra  # who holds it: the battle map lights around her
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py carry torch Hernio     # a burning one changes hands
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py douse all              # or: douse torch
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py pass 90m               # time with no calendar (90m, 3h, 2d)
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py day 2                  # two days eaten now, marching or not
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py show
python3 ${CLAUDE_SKILL_DIR}/scripts/supplies.py push
```

- Rations and water are person-days: `water 20` feeds 4 people for 5 days (a waterskin holds about half a day). Torch 1 hour, candle 1 hour, lantern or lamp (`light lamp`) 6 hours per flask (PHB 2014).
- Shortages print `⚠ FOOD:` / `⚠ WATER:` with the rule (PHB p. 185): without food a character lasts 3 + CON modifier days (at least 1), then gains a level of exhaustion per day; with half the water, a DC 15 Constitution save at the end of the day or a level of exhaustion; with less than half, a level automatically; a character already exhausted takes two levels in either case. Exhaustion from hunger or thirst does not go until they eat or drink the full amount. `⚠ NO LIGHT` when the last light goes out.
- `-c NAME` works on another campaign; only the campaign on the display talks to it.

---

## On the Road — `display/travel.py`

A journey played hour by hour: the pace (PHB 2014 p. 182), the roles on the march chosen from the phones (pp. 182-183) and getting lost (DMG 2014 p. 111). Kept in `<campaign>/travel.json`; every screen has an **On the road** panel while it is on, the DM's screen a section with the secret part.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/travel.py start --pace normal --to "Cripta di Vessar" --terrain foresta
python3 ${CLAUDE_SKILL_DIR}/display/travel.py pace fast             # veloce | normale | lento too
python3 ${CLAUDE_SKILL_DIR}/display/travel.py role "Lyra" guide     # players choose on the phone; the DM may set one too
python3 ${CLAUDE_SKILL_DIR}/display/travel.py watch                 # passive Perception of those keeping watch
python3 ${CLAUDE_SKILL_DIR}/display/travel.py navigate              # the guide's Survival check, DC from the terrain
python3 ${CLAUDE_SKILL_DIR}/display/travel.py navigate --terrain montagna --map
python3 ${CLAUDE_SKILL_DIR}/display/travel.py navigate --dc 12 --total 9   # already rolled (no display, behind the screen)
python3 ${CLAUDE_SKILL_DIR}/display/travel.py reveal                # the players realise they are lost
python3 ${CLAUDE_SKILL_DIR}/display/travel.py found --at "Carbonaia" # back on the map, there
python3 ${CLAUDE_SKILL_DIR}/display/travel.py forage --dc limitate  # 10 abundant, 15 limited, 20 scarce
python3 ${CLAUDE_SKILL_DIR}/display/travel.py show
python3 ${CLAUDE_SKILL_DIR}/display/travel.py stop
```

- **Pace:** fast 6 km/h, 48 km a day, −5 to passive Perception, no foraging; normal 4.5 km/h, 36 km; slow 3 km/h, 24 km, the party can move stealthily. `region_map.py travel` adds the days at the pace kept.
- **Roles:** guide (one), lookout, mapper (no check), forager. Lookouts and whoever picked nothing keep watch; guides, mappers and foragers do not (PHB p. 183). When everybody has a role you get `[[MARCH: …]]` from `check_input.py` / `autorun_wait.py`. A player taps their role again to let it go.
- **Navigating:** DC 5 grassland, prairie, fields; 10 arctic, desert, hills, open sea with clear skies (`sea-clear`); 15 forest, jungle, swamp, mountain, open sea under clouds (`sea-overcast`). +5 at a slow pace, −5 at a fast one; `--map` for advantage; the sheet's exhaustion gives disadvantage. Roll only off the roads. The roll goes to the guide's phone and the script waits for it (`--timeout`, default 180 s).
- **Lost:** a failed check marks the party lost near the place it left, a secret on the DM's screen. `reveal` tells the table (a line in the story) and turns the party's flag on the region map into a question mark with no distances; `region_map.py travel` refuses until they are found. After 1d6 hours `calendar.py advance` prints `🧭 Travel: … may try again`; `navigate` before then needs `--force`. A success puts them back where they were; `found --at PLACE` (or `region_map.py here`) puts them somewhere else.
- **Foraging:** each forager's Wisdom (Survival); a success finds (1d6 + WIS) × 0.5 kg of food and (1d6 + WIS) × 4 l of water — that many person-days of rations and of water, added to `supplies.json` when the party keeps one.

---

## Vehicles — `display/vehicles.py`

Carts, barges and ships (PHB 2014 pp. 155-157, DMG 2014 p. 119), kept in `<campaign>/vehicles.json`; every screen has a **Vehicles** panel (the one aboard on top, with its speed, hit points, crew and cargo).

```bash
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py kinds                                   # the books' table
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py add "Chiatta di Bortolo" --kind keelboat --owner "Bortolo"
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py add "Carro" --kind wagon --pulled-by "2 cavalli da tiro"
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py board "Chiatta" --current down          # up | none; --headwind
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py leave
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py hit "Chiatta" 14
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py repair "Chiatta" 6 --pay fund           # or --pay "Lyra"
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py cargo "Chiatta" add "10 barili di vino"  # cargo … remove "barili"
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py set "Chiatta" --crew 1 --note "fa acqua a poppa"
python3 ${CLAUDE_SKILL_DIR}/display/vehicles.py list | show "Chiatta" | remove "Carro"
```

| Kind | | km/h | Crew | Passengers | Hold | AC | HP | Threshold |
|---|---|---|---|---|---|---|---|---|
| `rowboat` | barca a remi | 2.25 | 1 | 3 | — | 11 | 50 | — |
| `keelboat` | barcone | 1.5 | 1 | 6 | 0.5 t | 15 | 100 | 10 |
| `longship` | nave lunga | 4.5 | 40 | 150 | 10 t | 15 | 300 | 15 |
| `sailing-ship` | nave a vela | 3 | 20 | 20 | 100 t | 15 | 300 | 15 |
| `warship` | nave da guerra | 3.75 | 60 | 60 | 200 t | 15 | 500 | 20 |
| `galley` | galea | 6 | 80 | — | 150 t | 15 | 500 | 20 |
| `airship` | aeronave | 12 | 10 | 20 | 1 t | 13 | 300 | — |

`cart` (carretto), `wagon` (carro), `carriage` (carrozza), `chariot` (biga), `sled` (slitta) have no speed of their own: they go at the pace of the animals pulling them, which carry five times their capacity, the vehicle's weight included (`--pulled-by "2 cavalli da tiro, 1 mulo"`).

- **Aboard** (`board`), `region_map.py travel` counts the route at the vessel's speed after the walking time: `— aboard Chiatta: 6 hours; downstream: +4.5 km/h [aboard: calendar.py advance 6 hours]` — advance the calendar by that, not by the walking days. A sailing vessel with its full crew goes day and night in shifts; one short of crew, or a rowed boat, 8 hours a day. On a river `--current down` adds 4.5 km/h, `up` takes it off (a boat that cannot make headway is refused: tow it from the bank); `--headwind` halves a sailing vessel's speed when the day's wind is strong (weather.py). A route with a land road prints `⚠ by land, where the keelboat does not go`. Aboard a cart nothing changes: the travel pace is the animals'.
- **Damage** below the damage threshold does nothing; at 0 hit points the vessel sinks or breaks up. Repairs in port: 1 hit point a day for 20 gp each — `--pay fund` takes it from the common fund (treasury.py), `--pay "<name>"` from a sheet.
- **In a dead calm** a sailing ship moves by oars; at sea the lookout sees 15 km in clear weather, half that under clouds (DMG p. 119) — narrate them, the script does not count them.

---

## Diseases, Poisons and Madness — `display/afflictions.py`

Afflictions with a course (SRD; DMG 2014 pp. 256-260), kept in `<campaign>/afflictions.json` and moved by the clock: `calendar.py advance`, `rest` and `time` call it, and at every **dawn** (06:00) the saves due go to the phones; the display settles each one as it comes back, applies the conditions (exhaustion, poisoned, unconscious…) and the damage (temporary hit points first; damage to a concentrating character opens its concentration save), asks the next one due, and tells you with `[[AFFLICTION: …]]` (check_input.py / autorun_wait.py). Every screen has an **Ailments** panel with its own character's (the DM's screen shows everyone's, incubating ones too).

```bash
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py list                                  # the catalogue, English / Italian names
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py expose Lyra "veleno di serpente"      # the save on the phone, then the effect
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py expose Lyra "epidemia fognaria" --total 8   # already rolled
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py add Lyra "febbre da gallina"          # the save already failed
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py custom Hernio "Febbre di palude" --dc 12 --onset 2d --effect "Brividi e deliri"
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py madness Lyra short                    # long | indefinite (breve, lunga, indefinita)
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py madness Lyra long --save WIS --dc 15  # resisted on a made save
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py treat Lyra "vista putrefatta"         # a dose of eyebright before the night
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py cure Lyra "epidemia fognaria"         # or --all
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py resolve Lyra "epidemia fognaria" --total 12   # a dawn save with no phone
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py ask                                   # send the saves still due again
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py dawn                                  # a dawn, for a campaign with no calendar
python3 ${CLAUDE_SKILL_DIR}/display/afflictions.py show [--who Lyra]
```

- **Diseases:** sewer plague (DC 11, symptoms in 1d4 days: exhaustion 1; each dawn a failed save +1 level, a made one -1, below 1 it is over), cackle fever (DC 13, 1d4 hours: exhaustion 1 that stays; a made save lowers the DC by 1d6, at 0 it is over; three failures add an indefinite madness; stress saves are yours to ask), sight rot (DC 15, a day: -1 to sight, 1 worse each dawn, blinded at -5; `treat` stops a night's worsening, three doses cure). `custom` models: `exhaustion` (default), `dc_drop`, `successes --need N`, `worsen`. Incubation is a secret: `expose`/`add` print when the symptoms will show; the players learn of it then.
- **Poisons:** the SRD's fourteen and the PHB's basic poison. Damage is rolled by the script (half on a made save where the SRD says so); conditions last their hours on the campaign clock (`hours` / 1d10-minute ones also count down in rounds on the display). Pale tincture asks a save every day from the day after the dose until seven successes; midnight tears do nothing until midnight. Effects that repeat every turn (burnt othur fumes, crawler mucus) are printed for you to run in combat.
- **Madness:** short (1d10 minutes; paralyzed, incapacitated, frightened, stunned or unconscious where the table says so, counted in rounds), long (1d10 × 10 hours), indefinite (until cured: a flaw for the player to play). The effect is read from the SRD's tables in the table's language (`--d100 N` picks a row).
- **The book says "after a long rest"** for the disease saves: at this table they come at dawn, once a day, which is when the night's rest ends. A save asked while the display was off stays due: `ask` sends it again (also after `/dm:dnd load`), or `resolve --total N`.
- Without a calendar nothing runs by itself: `dawn` for each new day, `cure` when a timed effect is over.

---

## Traps — `scripts/trap.py`

Traps kept in `<campaign>/traps.json`, with the rules done for you (SRD 5.1 *Traps*, DMG 2014 pp. 120-123).

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py presets                    # the SRD sample traps, with their numbers
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py rate --level 3             # save DC, attack bonus, damage by severity
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py add "Dardi del corridoio" --preset poison-darts --where "Corridoio est" --at 7,3
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py add "Lastra instabile" --spot 12 --investigate 12 --disarm 13 --fail-springs \
    --save DEX --dc 13 --damage "2d10 bludgeoning" --half --condition prone --trigger "lastra a pressione"
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py add "Glifo" --magic --investigate 15 --disarm 15 --save DEX --dc 15 --damage "5d8 thunder" --half
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py list [--all]
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py show "dardi"
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py pass "dardi" [--who "Lyra, Hernio"] [--tell "Noti dei forellini nel muro."]
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py check "dardi" search Lyra            # also investigate, disarm
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py check "glifo" disarm Vardamir --arcana
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py check "lastra" disarm Lio --no-tools # an edged tool, at disadvantage (trip wires)
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py check "dardi" search Lyra --roll 17  # rolled already · --here: roll it here
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py spring "dardi" --targets "Lyra, Hernio, Goblin 1" --ac "Goblin 1:15" --save-bonus "Goblin 1:+0"
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py set "dardi" --status found          # or --spot/--disarm N, --where, --note, --at
python3 ${CLAUDE_SKILL_DIR}/scripts/trap.py remove "dardi"
```

- **Presets** (SRD): `collapsing-roof`, `falling-net`, `fire-breathing-statue` (magic), `simple-pit`, `hidden-pit`, `locking-pit`, `spiked-pit`, `poison-darts`, `poison-needle`, `rolling-sphere` (a complex trap: initiative +8, see its note), `sphere-of-annihilation` (magic). Italian names work (`dardi`, `ago`, `fossa-nascosta`, `crollo-del-soffitto`…). Explicit options change a preset's numbers.
- **The effect** is up to three parts: `--attack N [--shots N] --hit-damage "1d4 piercing"` (several shots pick random targets), `--save ABILITY --dc N` with `--damage` / `--save-damage` (`--half` for half on a success) and `--condition` for a failed save, and damage with no roll (`--damage` without a save). Damage is dice and a type joined by `+`: `"1 piercing + 2d10 poison"`. A save that rides on a hit (poisoned darts) is rolled once per hit.
- **pass**: every PC present (not in `absent:`) unless `--who`; passive Perception from the sheet against the spot DC. A trap with only an Investigation DC (the needle) is not noticed in passing.
- **check**: the modifier comes from the sheet — the skill's bonus, or thieves' tools (`Tool proficiencies: Arnesi da scasso (+7, …)`, else DEX + proficiency, else plain DEX). The roll goes to the player's phone and waits for it; without the display, or under `roll_mode: auto`, use `--here` or `--roll N`. Search and Investigate success → **found**; disarm success → **disarmed**; a failed disarm on a `--fail-springs` trap → **sprung** (then `spring` it on whoever is in reach).
- **spring**: PCs' AC and saves from their sheets; foes' AC from `tracker.py hp … --ac` or `--ac NAME:N`, their save bonus `--save-bonus NAME:N` (default +0). The PCs' saves are asked on their phones all at once (`--here` rolls them here). A natural 20 on a trap's attack doubles its dice, a natural 1 misses. It prints one line per target with the total damage and the conditions, then the trap is **sprung** (`--resets` traps go back to **armed**).
- Statuses: armed, noticed (someone's passive Perception caught it), found, disarmed, sprung. The DM's screen shows them all, armed first.

---

## Campaign Search — `scripts/campaign_search.py`
Keyword search across campaign files. Use this **before** loading full files into context when looking up a specific past event, NPC detail, or plot thread.

```bash
CAMP=my-campaign

# Search all default files (state, log, archive, world, npcs):
python3 ${CLAUDE_SKILL_DIR}/scripts/campaign_search.py -c $CAMP Lasswater

# Narrow to specific files:
python3 ${CLAUDE_SKILL_DIR}/scripts/campaign_search.py -c $CAMP "merchant letter" --files log,archive

# Multi-keyword AND search:
python3 ${CLAUDE_SKILL_DIR}/scripts/campaign_search.py -c $CAMP VARETH Kel

# More context lines around each match:
python3 ${CLAUDE_SKILL_DIR}/scripts/campaign_search.py -c $CAMP Harwick -C 6
```

File keys: `state`, `log`, `archive`, `world`, `seeds`, `npcs`, `npcsfull`
Default files searched: state, log, archive, world, npcs

**When to use:** Any time a player asks about a past event, NPC detail, location, or plot thread that may not be in active context. Run this first — only escalate to a full `Read` if the search returns insufficient context.

---

## State Archive — `scripts/archive.py`

The cold half of `state.md`, in `<campaign>/state-archive.md`: same `## ` headings, one `### ` entry per faction, session or chapter, newest first. When to ask it and the re-reads that are mandatory: SKILL.md → *The archive*.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/archive.py -c <name> index                                  # sections and entries, with sizes (load, resume)
python3 ${CLAUDE_SKILL_DIR}/scripts/archive.py -c <name> show "Faction Moves" "Figli dell'Inverno"   # one entry (or a whole section without the second name)
python3 ${CLAUDE_SKILL_DIR}/scripts/archive.py -c <name> grep Solmund "Corvo Basso"             # every archived line naming any term, with where it is
python3 ${CLAUDE_SKILL_DIR}/scripts/archive.py -c <name> all                                    # the whole archive: the prep only
python3 ${CLAUDE_SKILL_DIR}/scripts/archive.py -c <name> rotate [--keep-sessions 2] [--dry-run]  # at save
python3 ${CLAUDE_SKILL_DIR}/scripts/archive.py -c <name> move "Live State Flags" --bullet "sabotatore"   # or --entry "<### heading>"
python3 ${CLAUDE_SKILL_DIR}/scripts/archive.py -c <name> add "Campaign Arc" --entry "Steering notes s1-s11" << 'EOF'
…text cut from state.md…
EOF
```

- `rotate` moves what carries a session number older than the last N sessions: `## Faction Moves` bullets (`- **Sessione 7 — <faction>:** …`, filed under `### <faction>`; a trailing `(…)` after the name is dropped), `## Recent Events` bullets (filed under `### Sessione N`), and every `### ` entry of `## Continuity Archive`. Bullets without a session number stay. Each section of state.md keeps one line saying where its older entries went. Run twice, it moves nothing.
- `move` and `add` are for what needs judgement: a flag that no longer holds, a closed arc chapter, old steering notes. Nothing is ever deleted; the archive is written before state.md, so a crash in between can duplicate a line, never lose one.
- `show` matches a section or entry by its start (`"Gilda"` finds *Gilda degli Ingranaggi*), case-insensitive. `grep` skips headings and prints `[Section › Entry] line`.
- Without `state-archive.md` the reads print a one-line note and nothing else.

---

## Session Log Entry — `scripts/session_log.py`

One entry of `session-log.md`, so a resume does not read the whole log again.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/session_log.py current  --campaign <name>   # tonight's entry: the "(in corso" one, else the newest
python3 ${CLAUDE_SKILL_DIR}/scripts/session_log.py entry 12 --campaign <name>   # the entry of session 12
python3 ${CLAUDE_SKILL_DIR}/scripts/session_log.py headings --campaign <name>   # the "## " headings only
```

Exit 2 when the log or the entry is missing. `--file PATH` reads another log (`session-log-archive.md`).

---

## Session Recap — `scripts/session_recap.py`

Deterministic state-diff between two character snapshots. Computes the mechanical change set (HP/temp/level/hit dice/death saves/conditions/concentration/exhaustion/inspiration/spell slots) from data so narration never recomputes it — recaps are the single thing an LLM is most likely to hallucinate. Reads `<campaign>/characters/*.md` and merges live `tracker.json` conditions/concentration. Zero LLM calls.

```bash
CAMP=my-campaign

# Snapshot the party now — sets the baseline (writes to <campaign>/.recap/,
# rolling last → prev). Run this at session START (e.g. /dm:dnd load) so there
# is a baseline to diff against later.
python3 ${CLAUDE_SKILL_DIR}/scripts/session_recap.py snapshot --campaign $CAMP

# Diff the baseline against current state → one-paragraph summary, then ADVANCE
# the baseline to "now" so the next diff chains from here. Run at /dm:dnd save
# (end of session) for a since-start recap, or each turn for a since-last-turn
# recap — either way it advances, so consecutive diffs never re-report old deltas.
python3 ${CLAUDE_SKILL_DIR}/scripts/session_recap.py diff --campaign $CAMP
# → "Aldric: took 18 damage (30→12 HP); gained Poisoned; spent 2 level 1 slots."

# Same comparison without moving the baseline (ad-hoc "what changed so far?"):
python3 ${CLAUDE_SKILL_DIR}/scripts/session_recap.py diff --campaign $CAMP --no-roll

# Structured change list instead of prose:
python3 ${CLAUDE_SKILL_DIR}/scripts/session_recap.py diff --campaign $CAMP --json

# Diff two snapshot files directly (no campaign lookup):
python3 ${CLAUDE_SKILL_DIR}/scripts/session_recap.py diff-files before.json after.json
```

---

## Oracle — `scripts/oracle.py`

Dice-driven solo/improv oracles (Mythic chaos factor, Ironsworn yes/no, Random Event Focus, scene-meaning word pairs). Keeps pacing transparent and rollable instead of invented. Rolls are stdlib-random and seedable (`--seed N`). The chaos factor persists in `state.md → ## Session Flags` as `chaos_factor: N`. Zero LLM calls.

```bash
CAMP=my-campaign

# Chaos factor (1-9): show / set / adjust (persisted to state.md)
python3 ${CLAUDE_SKILL_DIR}/scripts/oracle.py chaos --campaign $CAMP
python3 ${CLAUDE_SKILL_DIR}/scripts/oracle.py chaos set --campaign $CAMP --value 7
python3 ${CLAUDE_SKILL_DIR}/scripts/oracle.py chaos adjust --campaign $CAMP --pc-lost

# Yes/no oracle — likelihood + chaos modifier → verdict + d100
python3 ${CLAUDE_SKILL_DIR}/scripts/oracle.py ask --likelihood likely --campaign $CAMP
# → "NO-BUT  (d100=82, likelihood=likely, chaos=8)"

# Random Event Focus (d100 → direction label)
python3 ${CLAUDE_SKILL_DIR}/scripts/oracle.py event

# Scene-meaning word pair (action / subject)
python3 ${CLAUDE_SKILL_DIR}/scripts/oracle.py scene
```

Likelihoods: `sure-thing`, `likely`, `50/50`, `unlikely`, `no-way`. Verdict suffixes: `-and` (extreme, on doubles), `-but` (qualified, near threshold).

---

## Deterministic Graph Extraction — `scripts/graph_extract_deterministic.py`

Zero-LLM relationship extractor. Pattern-matches session-log sentences against the bundled verb-table seed (`data/graph/verb_table_seed.yaml`) and emits typed edge proposals in the exact shape `campaign_graph.py` consumes. ~50% recall (clean subject-verb-object only), ~95% precision, no Claude API call. Usually driven through `campaign_graph.py extract --deterministic` rather than directly:

```bash
CAMP=my-campaign

# Propose edges (stdout), no writes:
python3 ${CLAUDE_SKILL_DIR}/scripts/campaign_graph.py extract --campaign $CAMP --deterministic

# One-shot auto-apply high-confidence proposals into graph.json (idempotent):
python3 ${CLAUDE_SKILL_DIR}/scripts/campaign_graph.py extract --campaign $CAMP \
    --deterministic --apply --min-confidence high
```

---

## Data Commands — `scripts/sync_srd.py`, `scripts/build_srd.py`, and `scripts/lookup.py`

Dataset is bundled at `${CLAUDE_SKILL_DIR}/data/dnd5e_srd.json`. No runtime download required.

```bash
# Check / rebuild dataset (only needed when upstream sources update):
python3 ${CLAUDE_SKILL_DIR}/scripts/sync_srd.py             # rebuild if 5e-bits or FoundryVTT has new commits
python3 ${CLAUDE_SKILL_DIR}/scripts/sync_srd.py --check     # check upstream SHAs, don't rebuild
python3 ${CLAUDE_SKILL_DIR}/scripts/sync_srd.py --force     # always rebuild
python3 ${CLAUDE_SKILL_DIR}/scripts/build_srd.py --status   # show current dataset metadata

# Lookup during play (CLI):
python3 ${CLAUDE_SKILL_DIR}/scripts/lookup.py spell "fireball"
python3 ${CLAUDE_SKILL_DIR}/scripts/lookup.py item "cloak of protection"
python3 ${CLAUDE_SKILL_DIR}/scripts/lookup.py feature "sneak attack"
python3 ${CLAUDE_SKILL_DIR}/scripts/lookup.py condition "poisoned"
python3 ${CLAUDE_SKILL_DIR}/scripts/lookup.py monster "goblin"
python3 ${CLAUDE_SKILL_DIR}/scripts/lookup.py monster "dragon" --all   # all fuzzy matches
python3 ${CLAUDE_SKILL_DIR}/scripts/lookup.py rule "opportunity attacks"     # rules of play, one heading per card
python3 ${CLAUDE_SKILL_DIR}/scripts/lookup.py rule "attacco di opportunità" --lang it  # Italian name; Italian card first, then the original
python3 ${CLAUDE_SKILL_DIR}/scripts/lookup.py rule "reaction" --all          # every heading that matches

# Programmatic (used by display companion /srd-lookup endpoint):
from lookup import lookup, lookup_record, lookup_with_level, suggest
lookup("fireball", category="spell")                  # → formatted string
lookup_with_level("sneak attack", category="feature", level=3)  # → level-resolved string
suggest("poisonned", category="condition")            # → [("Poisoned", "conditions"), ...]
```

**Did-you-mean recovery.** A mistyped name doesn't dead-end. When a lookup misses, the CLI prints a `Did you mean: …?` line and the display's SRD modal offers tappable near-miss chips — both powered by `suggest()`, which fuzzy-matches the query against real names (`poisonned` → Poisoned, `fireballl` → Fireball, `gobblin` → Goblin). Suggestions respect the category when one is given, and search all categories otherwise. Use the suggested name rather than guessing at a spelling.

**Rules of play (`rule`).** The SRD 5.1 rule sections — the order of combat, actions, movement and position, making an attack (opportunity attacks, two-weapon fighting, grappling, shoving), cover, damage and healing (death saves), mounted and underwater combat, ability checks, the environment (falling, suffocating, vision), resting, spellcasting (casting time, concentration, areas), objects, poisons, traps, diseases, madness — one record per heading, the card headed by where it sits (`_Making an Attack › Melee Attacks_`). A name that repeats elsewhere carries its parent: `Reactions` is the combat rule, `Reactions (Casting Time)` the spell one. 2014 text; a 2024 dataset carries it as a 2014 fallback until 5e-bits ships 2024 rule sections. Not part of the uncategorized search — ask for `rule` explicitly. Every rule is translated into Italian (`data/i18n/it/rules.NN.json`, distances and weights in metric as in the Italian books): `--lang it` prints the Italian card above the English one.

**When to use:** combat (monster stat blocks before using them; any turn rule you are not certain of — `rule` before ruling); spellcasting (range, components, duration, at-higher-levels); conditions (rule text before applying); loot and equipment; NPC generation (monster stat block as mechanical base). The display companion's character sheet modal handles lookups automatically during play — these CLI calls are for DM reference outside the UI.

---

## Display Companion Setup (one-time)

```bash
cd ${CLAUDE_SKILL_DIR}/display
pip3 install -r requirements.txt
```

```
Terminal (run claude directly — no wrapper needed)
    ↓ send.py calls per narration block / dice roll / stat change
Flask on https://localhost:5001 (dnd-display-app.py — HTTPS, self-signed cert)
    ↓ Server-Sent Events
Browser tab → Chromecast → TV
```

**Start the display:**
```bash
bash ${CLAUDE_SKILL_DIR}/display/start-display.sh          # localhost
bash ${CLAUDE_SKILL_DIR}/display/start-display.sh --lan    # LAN mode (phones, tablets)
open https://localhost:5001                                  # open browser before /dm:dnd load
```

`start-display.sh` always force-kills any previous instance before starting — no manual pre-kill needed.

**Load a campaign:**
```
/dm:dnd load <campaign-name>   # skill auto-detects running display, pushes party stats
```

The DM skill sends each narration block, dice result, and stat update via `send.py` calls (see Active DM Mode in SKILL.md for full send sequence and stat flag reference).

Open the browser tab and Chromecast it *before* running `/dm:dnd load` so the browser is connected when the opening narration streams in. The display buffers the last 60 chunks and replays them to reconnecting browsers.

**Scene detection:** server scans narration for keywords and shifts background gradient + particle type (17 scenes: tavern, dungeon, forest, crypt, arcane, ocean, etc.). Crossfades over ~2.5 s.

**Audio (Python-side):** `audio.py` auto-imported by `dnd-display-app.py`. Two toggles: Ambient (looping soundscape) and Effects (one-shot SFX). Both default off. Scene changes crossfade the ambient loop. All synthesis via numpy — no audio files needed.

---

## Secret Notes — `display/whisper.py`

A note only one player reads: it appears on that player's phone and nowhere else — not in the narration, not in the voice, not on the shared screen, not on the other phones.

```bash
# The others see just "the DM passes a note to Aldric" (good table tension):
python3 ${CLAUDE_SKILL_DIR}/display/whisper.py --to "Aldric" "Dietro l'arazzo senti qualcuno respirare."
# The others see nothing at all:
python3 ${CLAUDE_SKILL_DIR}/display/whisper.py --to "Aldric" --no-teaser "Il mercante ti fa l'occhiolino."
# A long note, or one full of quotes and apostrophes: on stdin, like send.py (safe in a `&&` chain)
python3 ${CLAUDE_SKILL_DIR}/display/whisper.py --to "Aldric" < note.txt
# Re-read the notes of this campaign (all, or one character's thread):
python3 ${CLAUDE_SKILL_DIR}/display/whisper.py --list --character "Aldric"
```

**When to use it** — whenever a fact belongs to one character and saying it aloud would hand it to the whole table:
- what only the PC who passed the check notices (Perception, Insight, Arcana);
- a vision, a dream, a telepathic voice, a patron's or deity's message;
- the command behind a charm or domination, a curse the others should not know about;
- a private aside from an NPC, or the answer to a secret note the player sent.

Narrate publicly only what everyone perceives ("Aldric si irrigidisce un istante"), then send the note. The player decides whether to tell the others — do not do it for them.

**Notes from players.** A player can write to the DM in secret from their phone (*Secret notes*). `check_input.py` and `autorun_wait.py` print each one as a line like:

```
[[SECRET NOTE from Mira — for the DM only, not a turn action. …]] Sfilo la chiave ad Aldric di nascosto.
```

It is not a turn action and not for the table: resolve it quietly (a hidden roll if it needs one), answer with `whisper.py --to "Mira"`, and keep the public narration free of anything the other characters could not perceive. A secret note ends an autorun wait early; after answering it, go back to waiting.

---

## Battle Maps — `display/map_render.py`

Write the layout as text; the image backend paints the terrain, the script draws grid, coordinates and tokens on top (exact squares), saves an SVG into `<campaign>/media/` and shows it on the display.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/map_render.py << 'DNDEND'
title: Cripta di Vessar
scale: 1 quadretto = 1,5 m
art: damp underground crypt, cracked grey flagstones, scattered bones, candlelight
---
############
#..A....g..#
#..B..%%...+
#~~~..&..<.#
####+#######
---
A: Aldric | pc
B: Mira | ally
g: Goblin arciere | foe
DNDEND

python3 ${CLAUDE_SKILL_DIR}/display/map_render.py --symbols   # print the full key
```

| Symbol | Meaning | Symbol | Meaning |
|---|---|---|---|
| `#` | wall | `.` | floor |
| space / `_` | off-map | `+` | door (orients itself to the wall) |
| `~` | water | `^` | trap / hazard |
| `*` | tree / bush | `%` | difficult terrain |
| `,` | grass / open ground | `=` | furniture (table, altar, crate) |
| `&` | pillar / statue | `<` `>` | stairs up / down |
| `!` | fire / brazier | letter | token |

Tokens are letters. Legend line `X: Name | side`, side ∈ `pc`, `ally`, `npc`, `foe`, `neutral`. Unlisted letters: UPPERCASE = pc, lowercase = foe. Header and legend are optional; `---` separates the three parts. Max 60×60 — keep maps ≤ 20×15 so they read on a phone.

**Effects** — what just happened on the field, as extra lines in the legend part. Coordinates are the map's ruler (column,row, from 1):

```
@ 9,8 r1 fire | Esplosione di cenere      # 9,8 and one square around it (3×3)
@ 4,2-6,3 magic | Portale                 # rectangle, corner to corner
@ 12,5 light                              # one square, no legend entry
```

Kinds: `fire` `magic` `cold` `poison` `acid` `lightning` `dark` `light` `blood` `smoke` (aliases: explosion→fire, portal/arcane→magic, ice→cold, shadow→dark, holy/radiant→light, fog→smoke, gas→poison). Effects are drawn over the art and under the tokens and never change the terrain, so a re-send with an effect uses the cached painting and is instant. Labelled effects are listed in the map legend. Leave the line out on the next re-send once the effect is gone.

**Areas of effect** — a spell's real template (PHB 2014 p. 204), with the exact shape and size:

```
@ 9,8 sphere 20ft fire | Palla di fuoco       # centred on square 9,8 (cylinder: the same on the map)
@ 3,4 cone 15ft E cold | Cono di freddo       # from the side of 3,4 facing east
@ 3,4 line 30ft x5ft NE lightning | Fulmine   # length, then width (default 5 ft)
@ 6,6 cube 10ft SE magic | Onda tonante       # from the side or corner of 6,6
```

Sizes in feet (`20ft`, or a bare number), metres (`6m`) or squares (`4q`); the `scale:` line sets the size of a square (5 ft = 1,5 m when it says nothing). Directions `N NE E SE S SW W NW` (Italian `O`, `NO`, `SO` too); shapes and kinds have Italian names as well (`sfera cilindro cono linea cubo`, `fuoco freddo fulmine veleno acido magia buio luce fumo`). For a cone, line or cube the origin square is the caster's: the area starts at its side (or corner, on a diagonal). The squares whose centre falls inside are tinted and the shape is outlined; the legend says which tokens are caught (`Palla di fuoco: g, h`) and the script prints, for you, `map_render: area — Palla di fuoco [sphere 20ft, 13 squares]: Goblin (foe), Hobgoblin (foe)`. **That list is who makes the save** — apply the spell to exactly those creatures, and say it.

When the fight is over the map leaves the players' Map panel by itself: `push_stats.py --turn-clear` puts every map sent so far away (they stay in the story). For a map shown outside a fight, `map_render.py --clear` does the same when the party leaves the place.

Re-sending a map with the same title (or `--name <id>`) marks the older copy in the feed as superseded. `--caption TEXT` overrides the caption, `--no-send` only saves, `--out file.svg` writes a plain map elsewhere.

**Fog of war** — for a place the party is exploring, add `fog: on` to the header and write the **whole** map, rooms not yet entered and creatures not yet seen included:

```
title: Cripta di Vessar
fog: on
sight: 6
---
###########
#..A#..g..#
#...+.....#
#...#..h..#
###########
---
A: Aldric | pc
g: Goblin arciere | foe
h: Hobgoblin | foe
? 7,2-9,3
```

- The script works out what the `pc` and `ally` tokens see from where they stand: up to `sight` squares (default 12), stopped by walls `#` and doors `+`. A door the party opened is drawn as floor `.`; a creature's own sight does not count.
- What they saw on earlier sends of the same title stays on the map, dimmed; what they never saw is dark. Kept in `media/fog-<map>.json`. `fog: reset` forgets it (a new level under the same title); a map of a different size starts from nothing.
- A `foe`, `npc` or `neutral` token standing where nobody is looking is **left out of the picture** — token, name and legend line — and the script tells you which on stderr (`fog hides 2 token(s)…`). It comes into view by itself when the party's tokens move.
- `? col,row-col,row` (or `? col,row r2`) in the legend part lights an area whatever the tokens see: a hall lit by a *Light* spell, a courtyard seen from a window.
- Fog does not change the terrain, so the painted art stays cached and a re-send is instant.
- Still yours to hide by not drawing: an unspotted trap, a secret door, an invisible creature — fog is about walls, not about Perception.

**Light and vision** (PHB 2014 pp. 183-185) — whenever the place is not in daylight (a dungeon, a night, a cellar), add `light:` to the header and put the light sources in the legend part:

```
title: Cripta di Vessar
fog: on
light: dark
---
###########
#..A#..g..#
#.B.+..!..#
#...#..h..#
###########
---
A: Aldric | pc
B: Lyra | pc
g: Goblin arciere | foe
h: Hobgoblin | foe
light A torch
light 2,4 candle
```

- `light: dark | dim | bright` (`buio | fioca | intensa`) is the place's own light; without the line the map works as before. Each square is then bright, dim or dark: the place's light raised by every source that reaches it in a straight line (walls and closed doors stop light).
- Sources: `light <col,row> <kind>` on a square, `light <letter> <kind>` carried by a token (it moves with it). Kinds with the PHB ranges: `candle` 1,5+1,5 m, `torch` 6+6 m, `lamp` 4,5+9 m, `lantern` (hooded) 9+9 m, `hooded-low` dim 1,5 m, `bullseye` cone 18+18 m (add a direction: `light A bullseye E`), the spells `light` 6+6 m, `daylight` 18+18 m, `continual-flame`, `dancing-lights` dim 3 m, `produce-flame` and `flame-blade` 3+3 m. Italian names work (`torcia`, `lanterna schermabile`, `luci danzanti`…). Any other size: `light 9,2 6m/6m` (bright, then dim beyond it). A `!` square (a fire, a brazier) shines 3+3 m by itself — the script's choice, the PHB gives no number for it.
- The torches burning in `supplies.py` that have a holder (`light torch --by Lyra`, `carry torch Lyra`) are put on that PC's token by themselves; one with no holder is reported, not guessed.
- Senses go after the side in a token's legend line: `| darkvision 18m`, `blindsight 3m`, `truesight 36m`, `devil's sight 36m` (Italian: `scurovisione`, `vista cieca`, `vista pura`, `vista del diavolo`; no range = 18 m darkvision). A PC with nothing written gets them from their sheet (`Darkvision` / `Scurovisione … 18 m`). **A creature gets its stat block's senses by itself**: the token's name as the book has it (English or Italian, `Goblin arciere 2` → *Goblin*) is looked up in the SRD, then in the Monster Manual notes in `~/.claude/dnd/riferimenti/mm` when they are on this PC, and the script prints what it found (`map_render: senses — g = Goblin (SRD): darkvision 60 ft`). A creature whose stat block has no darkvision has none. A named NPC: `| as Knight` (`| come Cavaliere`) points to the stat block it uses. Found in no book (a creature of your own): the script says so — decide its senses and write them, or `| none`. Senses written in the legend always win.
- A `dark` effect or template (`@ 9,8 sphere 15ft dark | Oscurità`) is **magical darkness**: no light gets in, darkvision does not see through it, only truesight, devil's sight and blindsight do.
- Without fog the map shades dim and dark squares for everyone. With `fog: on` it shows only what the party sees: bright as is, dim and darkvision-in-darkness shaded (lightly obscured), what is dark for every eye left dark — and a creature standing there is not drawn. A small key under the map says what the shades mean, in the campaign's language.
- The script prints, for you, who sees whom: `map_render: sight — Lyra (B, in dim light, darkvision 60 ft) sees: g (darkvision, grey); does not see: h` — and the same for each foe. Use it for the rules: **dim light or darkvision in darkness = lightly obscured**, disadvantage on Wisdom (Perception) checks that rely on sight; **not seen** = attack rolls against that creature have advantage and its own attacks disadvantage; a creature in darkness can try to Hide from those who do not see it. Tell the players when one of these applies.

**Terrain art.** `art:` (English, optional) describes the look; without it the look is guessed from the symbols. How it is made depends on the backend (`map_art` in `images.json`, or `--art`):

| Mode | Backend | Result |
|---|---|---|
| `paint` | local, gemini | the layout is repainted (img2img) — walls and doors stay where you drew them |
| `tiles` | any (pollinations) | one generated texture per terrain type (floor, wall, water, grass, rough), tiled per square |
| `auto` | — | paint on local/gemini, tiles otherwise (default) |
| `off` | — | plain vector map |

Doors, known traps and stairs stay marked on top of painted art; tokens always do. Art is cached per terrain + `art:` line, so re-sends with moved tokens are instant — keep `art:` identical for the same place. New terrain: the plain map is shown immediately, the art version supersedes it when ready (run it with `run_in_background: true`). A send overtaken by a newer one while its art was painting does not post its painted copy (`map_render: a newer map was sent …`), and a send that waited for the GPU reuses the art the other send just painted. Any art failure leaves the plain map (stderr line, exit 0).

**Cover** (PHB 2014 p. 196, on the grid as DMG p. 251 draws it). From the corner of the attacker's square that sees best, a line to each corner of the target's square: 1-2 blocked = **half cover** (+2 AC and Dexterity saves), 3-4 blocked = **three-quarters** (+5), all of them stopped by walls from every corner = **total** (cannot be targeted directly; an area of effect may still reach it). Walls `#`, doors `+`, pillars `&` and the void block a line; a creature, a tree `*` or furniture `=` in the way gives half cover at most. A line that only runs along a wall's edge or past its corner is clear; one between two walls, along their shared edge or where they touch corner to corner, is not.
- After every send the script prints `map_render: cover — Goblin 2 has half cover from Hernio` for each party member and foe that matter (foes from the party and the party from the foes).
- `map_render.py --cover "Lyra" "Goblin 1"` answers on the last map sent in the campaign (`--file` for another); names as in the legend, any unique part, or the token's letter.
- The last map sent is kept as `<campaign>/media/last-battle-map.txt`. The Attacks panel reads it: when the attacker and the target are both on it, the line carries the cover — `· mezza copertura: +2 alla CA del bersaglio (il tiro vale 15)` (compare that number with the AC), `+2 al TS Destrezza dei bersagli` for a save attack, or `copertura totale: secondo la mappa non si può bersagliare direttamente`. Re-send the map when people move, or the cover is the old one.

## Progress Clocks — `display/clock.py`

A circle cut in segments that fills as something gets closer: a ritual, the guards' patience, a collapsing bridge, the party's own progress on a long task. Every screen shows the public ones — small in the top bar, large in the **Clocks** panel — and a toast says when one moves.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/clock.py add "Il rito della Confraternita" 6 --kind danger --note "alla luna piena"
python3 ${CLAUDE_SKILL_DIR}/display/clock.py add "Scassinare il caveau" 4 --kind goal
python3 ${CLAUDE_SKILL_DIR}/display/clock.py add "I rinforzi arrivano" 8 --secret     # yours alone
python3 ${CLAUDE_SKILL_DIR}/display/clock.py tick "rito"          # one more segment; tick "rito" 2 for two
python3 ${CLAUDE_SKILL_DIR}/display/clock.py back "rito"          # the party bought time
python3 ${CLAUDE_SKILL_DIR}/display/clock.py set "rito" 5
python3 ${CLAUDE_SKILL_DIR}/display/clock.py reveal "rinforzi"    # the players see it from now on (hide: back to secret)
python3 ${CLAUDE_SKILL_DIR}/display/clock.py remove "caveau"
python3 ${CLAUDE_SKILL_DIR}/display/clock.py list                 # all of them, the secret ones too
python3 ${CLAUDE_SKILL_DIR}/display/clock.py clear
```

- 2 to 12 segments. Kinds: `danger` (red — something bad is coming), `goal` (green — the party's progress), `time` (a plain countdown; the default). Italian words work (`pericolo`, `obiettivo`, `tempo`).
- A name can be cut to any part that means one clock only. A wrong name or number changes nothing.
- Clocks live in `<campaign>/clocks.json` and are still there next session. `--campaign NAME` (before the subcommand) works on another campaign.
- When the last segment fills the script prints `★ FULL`: **what the clock was counting down to happens now** — narrate it, then `remove` the clock.

**When to use one:** whenever the fiction has "how long before…?" or "how close are we to…?" and the answer is not a date on the calendar. Size it by how many setbacks or steps it should take: 4 for something close, 6 for a scene-long pressure, 8 for a session-long one. Tick a danger clock when the party fails a roll, wastes time or makes noise — say why as you narrate — and a goal clock when they make real progress. Keep a clock `--secret` while the characters have no way to know it is running; reveal it the moment they do. Two or three running at once is plenty.

---

## Quests — `display/quests.py`

The party's quests, kept with the campaign in `<campaign>/quests.json`. Every change is saved and sent to the Quests panel of every screen; loading the campaign (`push_stats.py --set-campaign`) brings them back, so the list is never rebuilt by hand.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/quests.py add "La veglia di Oderico" --giver "Padre Oderico" --location "Cimitero della Collina"     --summary "Vegliare una notte con il prete sulla Collina." --reward "Cose mai dette a nessuno"     --objective "Vegliare una notte sulla Collina" --clue "Si alzano solo i morti col martellino"
python3 ${CLAUDE_SKILL_DIR}/display/quests.py add "Il sesto nome" --status threat --deadline "Luna piena: la notte del 16"
python3 ${CLAUDE_SKILL_DIR}/display/quests.py set "veglia" --summary "…" --deadline "Stanotte"   # "" empties a field; --name renames
python3 ${CLAUDE_SKILL_DIR}/display/quests.py objective "veglia" "Leggere i registri col martello"
python3 ${CLAUDE_SKILL_DIR}/display/quests.py done "veglia" "vegliare"            # tick a step; undo unticks it
python3 ${CLAUDE_SKILL_DIR}/display/quests.py clue "veglia" "Stanotte ci sarà anche Ser Bertrand"
python3 ${CLAUDE_SKILL_DIR}/display/quests.py drop "veglia" --objective "registri"  # or --clue
python3 ${CLAUDE_SKILL_DIR}/display/quests.py resolve "veglia"                    # also: fail, reopen, threat
python3 ${CLAUDE_SKILL_DIR}/display/quests.py remove "veglia"
python3 ${CLAUDE_SKILL_DIR}/display/quests.py list
python3 ${CLAUDE_SKILL_DIR}/display/quests.py show "veglia"
python3 ${CLAUDE_SKILL_DIR}/display/quests.py push                                # send them again, e.g. after a --clear
python3 ${CLAUDE_SKILL_DIR}/display/quests.py import                              # take in the quests the display is showing
```

- Status is `active` (default), `threat`, `resolved` or `failed`. The panel lists open quests first.
- A quest, an objective or a clue can be named by any part of its text that means one only. A wrong name changes nothing. What is already there is not added twice.
- `import` is for a campaign whose quests were pushed by hand until now: it copies the ones the display holds into the file, skipping those already there.
- `--campaign NAME` (before the subcommand) works on another campaign; only the campaign on the display talks to the display.

**How to keep it:** one quest per thing the party has agreed to do or is threatened by. Give every quest a `--summary` (what it is and why it matters) and add `--giver`, `--location`, `--reward`, `--deadline` when the characters know them. Tick an objective the moment it is achieved, add a clue the moment it is heard, change the summary when the situation turns. **Only what the party knows** — every player reads this panel. `state.md → ## Active Quests` stays your own working summary; update both at `/dm:dnd save`.

---

## Factions — `display/factions.py`

What each faction thinks of the party, as a score from -10 to +10 kept with the campaign in `<campaign>/factions.json`. Every change is saved and sent to the Factions panel of every screen (a bar, the standing word, and the last moves with their reasons); loading the campaign brings them back.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/factions.py add "Casa Valtrenna" --score -3 --leader "Ser Bertrand" --base "Il campo"     --goal "Riprendersi la corona" --attitude "Vi ha cacciati dal campo"
python3 ${CLAUDE_SKILL_DIR}/display/factions.py add "La Confraternita della Cenere" --standing hostile --secret
python3 ${CLAUDE_SKILL_DIR}/display/factions.py up "Valtrenna" 2 --reason "Avete riportato il frammento"   # down for worse
python3 ${CLAUDE_SKILL_DIR}/display/factions.py to "Valtrenna" 0 --reason "Patto davanti al prete"
python3 ${CLAUDE_SKILL_DIR}/display/factions.py set "Valtrenna" --attitude "…" --goal ""    # "" empties a field; --name renames
python3 ${CLAUDE_SKILL_DIR}/display/factions.py member "Valtrenna" "Ser Bertrand, il capofamiglia"
python3 ${CLAUDE_SKILL_DIR}/display/factions.py learn "Valtrenna" "Hanno un frammento della corona"
python3 ${CLAUDE_SKILL_DIR}/display/factions.py drop "Valtrenna" --member "Bertrand"        # or --known
python3 ${CLAUDE_SKILL_DIR}/display/factions.py reveal "Confraternita"                      # hide puts it back
python3 ${CLAUDE_SKILL_DIR}/display/factions.py remove "Valtrenna"
python3 ${CLAUDE_SKILL_DIR}/display/factions.py list                                        # all, with their history
python3 ${CLAUDE_SKILL_DIR}/display/factions.py show "Valtrenna"
python3 ${CLAUDE_SKILL_DIR}/display/factions.py push                                        # send them again, e.g. after a --clear
python3 ${CLAUDE_SKILL_DIR}/display/factions.py import                                      # take in the factions the display is showing
```

- Bands: -10…-6 Hostile, -5…-2 Suspicious, -1…+1 Neutral, +2…+5 Friendly, +6…+10 Allied. `--standing` (Italian words too: ostile, diffidente, neutrale, amichevole, alleata) puts a new faction in the middle of its band.
- Every move is kept with its `--reason`; the panel shows the last five. When a move crosses into another band the script prints `★ old → new`.
- A secret faction is never sent to the screens and moves silently; `reveal` shows it.
- `import` is for a campaign whose factions were pushed by hand until now: it reads their standing words into scores. After that, stop pushing `--factions`: the file wins at every load.
- `--campaign NAME` (before the subcommand) works on another campaign; only the campaign on the display talks to the display.

---

## Bestiary — `display/bestiary.py`

The party's own notebook of the creatures it has met: it starts empty and holds only what the characters have found out. Words only — no pictures. Every screen has a **Bestiary** panel; numbers the party has not earned yet show as `?`.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py meet "ghoul"                          # first sight, or met again
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py meet "ghoul" --count 3 --as "Divoratore di tombe"
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py meet "Goblin Capo"   # not in the SRD but in the Monster Manual notes: found there, --stat works
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py meet "La Custode" --custom --type "non morto"   # in no book
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py learn "ghoul" "Il suo tocco paralizza chi non è un elfo"
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py learn "ghoul" --immune veleno --weak radiante --resist "armi non magiche"
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py learn "ghoul" --stat ac --stat hp     # ac hp speed cr type all
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py learn "La Custode" --set ac=15 --set hp=52   # not in the SRD: numbers by hand
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py meet "animated armor" --as "Automa-sentinella"  # a custom page gets its stand-in SRD block
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py defeat "ghoul" 3
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py rename "ghoul" "Ghoul delle cripte"
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py forget "ghoul"
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py list
python3 ${CLAUDE_SKILL_DIR}/display/bestiary.py show "ghoul"
```

- `meet` finds the creature in the SRD (Italian names understood) and writes its name in the campaign's language (`language:` flag, or `--lang it` before the subcommand). `--as` is the name the party gives it; the entry still knows which SRD creature it is. `--custom` is for a creature of your own.
- `learn` adds a note in your words, what it resists / is immune to / is vulnerable to as the characters saw it, and — with `--stat` — the real numbers from the SRD. What the party already knew is not added twice.
- **A creature played with an SRD stand-in** (a brass automaton run as *animated armor*): meet it as `meet "<SRD creature>" --as "<its name>"`, so `--stat` has its block. A page already opened with `--custom` takes the block the same way — the next `meet "<SRD creature>" --as "<its name>"` ties it on, notes kept. A creature from the Monster Manual notes or one of your own has no SRD block: write its numbers with `learn --set ac=15 --set hp=52` (keys `ac hp speed cr type`).
- An entry can be named by any part of its name that means one entry only. A wrong name changes nothing.
- Stored in `<campaign>/bestiary.json`; `--campaign NAME` (before the subcommand) works on another campaign.

**How to keep it:** `meet` every kind of creature the first time the party sees it, right after describing it (and again at later encounters, with `--count`). `learn` only what happened at the table: the arrow that did nothing (`--resist`), the flame that hurt it twice as much (`--weak`), the ability it used on someone. Reveal a number with `--stat` when the party has fought it enough to judge, or a character passed the right check — never the whole block at first sight. `defeat` at the end of the fight. An NPC is not a monster: named people go in `npcs.md`, not here.

---

## People met — `display/people.py`

The party's own notebook of the people it has met: who someone is, where they met, what the characters found out and what was said to them. It starts empty. Every screen has a **People met** panel, with a search box once the list grows; a badge marks the pages that changed.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/people.py meet "Padre Oderico" --role "prete di Vallombra" --where "Cappella della Luce Vigile" --look "vecchio, tonaca rattoppata, una lanterna spenta al collo"
python3 ${CLAUDE_SKILL_DIR}/display/people.py card "oderico"            # his card on every screen again
python3 ${CLAUDE_SKILL_DIR}/display/people.py meet "L'Incappucciato" --role "adepto della Confraternita" --attitude hostile
python3 ${CLAUDE_SKILL_DIR}/display/people.py meet "Åsa" --role "madre di Ketil" --status prisoner   # met in a cage: status at once
python3 ${CLAUDE_SKILL_DIR}/display/people.py learn "oderico" "Compagno di seminario di Isolda Fenn"
python3 ${CLAUDE_SKILL_DIR}/display/people.py said "oderico" "A me risponde. A me ha sempre risposto."
python3 ${CLAUDE_SKILL_DIR}/display/people.py seen "oderico" "Cimitero della Collina"     # where the party last saw them
python3 ${CLAUDE_SKILL_DIR}/display/people.py set "oderico" --attitude friendly --faction "Chiesa di Morwen" --status missing
python3 ${CLAUDE_SKILL_DIR}/display/people.py meet "Gigi" --where "Il Mantice Rotto" --place "Ferrovalle" --quest "cantiere"
python3 ${CLAUDE_SKILL_DIR}/display/people.py set "gigi" --place "Ferrovalle"               # the heading the panel files them under
python3 ${CLAUDE_SKILL_DIR}/display/people.py link "oderico" "rogo della strega"           # a quest they are part of; unlink takes it away
python3 ${CLAUDE_SKILL_DIR}/display/people.py rename "incappucciato" "Nando"              # the party learns the name
python3 ${CLAUDE_SKILL_DIR}/display/people.py drop "oderico" --fact "seminario"           # or --said
python3 ${CLAUDE_SKILL_DIR}/display/people.py forget "nando"
python3 ${CLAUDE_SKILL_DIR}/display/people.py list
python3 ${CLAUDE_SKILL_DIR}/display/people.py show "oderico"
```

- `meet` opens a page; `meet` again with `--where` records where they were seen this time (the first place stays as where the party met them).
- **Attitude** (towards the party): `ally`, `friendly`, `neutral`, `wary`, `hostile`, or `""` for unknown. **Status:** `alive` (default), `dead`, `prisoner`, `missing`, `gone`. Italian words are understood (amico, ostile, morto, prigioniero, scomparso…).
- **Filed by place or by quest.** The panel groups people under a heading (the players switch: by place, by quest, A–Z). The place is `--place` — the town, region or dungeon, not the room: "Ferrovalle", not "Il Mantice Rotto" — else the region map's place named in `--where`, else `--where` as written. Give `--place` whenever `--where` is a street, an inn or a room inside a town. Quests are the `quests.py` quests they are linked to (`--quest` on `meet`, repeatable; `link`/`unlink`), named by any part of the quest's name; a person can be in several.
- A person can be named by any part of the name that means one page only. A wrong name changes nothing; what is already written is not added twice.
- `meet` with only a part of a known name (`"Ulf"` while «Arne e Ulf» has a page) and a `--role`, `--look`, `--faction` or `--place` is refused: it is most likely someone new, and meeting again would rewrite that page. Give the full name to meet the old page again, or `--new` to open a page for a different person. With no such field (only `--where`), a unique part still meets them again.
- Stored in `<campaign>/people.json`; `--campaign NAME` (before the subcommand) works on another campaign.

**How to keep it:** a page for everyone the party is likely to meet again, look for or talk about — not for every guard at a gate. Write the role as the characters would say it ("il prete", "il comandante dei Valtrenna"). Add a fact the moment it is learned and a quote when a line carries weight: a promise, a threat, a clue. Until the party knows a name, use what it calls the person and `rename` later. **Only what the characters know**: `npcs.md` stays yours, with the secrets. Monsters go in the Bestiary, not here.

- **The card.** A new page puts a card on every screen — the name, `--role`, `--look` (what they look like, one line) and where — until it is tapped away or for half a minute; the toast is not enough to tell the table who is talking. `card` shows it again for someone met before (with where they were last seen). `set --look` changes the looks.

## Rumors — `display/rumors.py`

What is said in the taverns, true, false or half true. You write them; the characters pick them up; the players see what they heard, never whether it is true. Kept in `<campaign>/rumors.json`; every screen has a **Rumors** panel, the DM's screen the truth of each one heard and how many are left.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/rumors.py seeds                     # what the campaign offers to write them from
python3 ${CLAUDE_SKILL_DIR}/display/rumors.py add "Dicono che l'Isola compri prigionieri" --truth true --about "segreto: anime" --where "Ferrovalle"
python3 ${CLAUDE_SKILL_DIR}/display/rumors.py add "La Gran Maestra è morta da anni" --truth false
python3 ${CLAUDE_SKILL_DIR}/display/rumors.py hear --who "Berta" [--where "Mantice Rotto"] [--dc 10]   # Charisma on her phone
python3 ${CLAUDE_SKILL_DIR}/display/rumors.py hear --who "Berta" --total 14                            # already rolled
python3 ${CLAUDE_SKILL_DIR}/display/rumors.py tell "Berta" "isola"      # one given by hand: by id or a part of the text
python3 ${CLAUDE_SKILL_DIR}/display/rumors.py list                      # all of them, with their truth and who heard them
python3 ${CLAUDE_SKILL_DIR}/display/rumors.py forget "isola"
```

- **Seeds** lists the secrets of `prep.md` not out yet (`- [ ]` under *Secrets*), the open quests, the factions, the clocks (secret ones too), the places only heard of on the region map and the people met. Write from them: a true rumor brings a secret out the cheap way, a half-true one twists it (a name wrong, a reason wrong), a false one is what someone wants believed.
- **Hearing** is a Charisma check, to find the people who talk (PHB 2014 p. 179); `--dc` as the place deserves (10 a busy tavern, 15 a wary village). Under the DC nothing; at it one rumor, 5 over two, 10 over three — a reading of the PHB, not a number from it. The ones nobody has heard come first; one with `--where` is said only where the name matches (default: where the region map has the party). The script prints them with their truth: **say them in the story**, in the voice of whoever tells them.
- **Carousing** in downtime (`downtime.py close`) brings each reveller one rumor without a check; the close line says which.

---

## Timeline — `display/timeline.py`

What has happened in the campaign, in the order of the world's own dates. Every screen has a **Timeline** panel: the events grouped by day, each day saying how long ago it was ("today", "yesterday", "5 days ago"), latest first or from the beginning.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/timeline.py add "Il rogo della strega è fermato" --note "Corradi è disarmato; Ada resta da Gunda" --session 3
python3 ${CLAUDE_SKILL_DIR}/display/timeline.py add "Arrivo a Vallombra" --date "12 Brumosa 1147" --time evening --session 1
python3 ${CLAUDE_SKILL_DIR}/display/timeline.py add "La Custode scrive al Duca" --date "9 Brumosa" --secret      # yours alone
python3 ${CLAUDE_SKILL_DIR}/display/timeline.py set "rogo" --time morning --note "…"      # also --title, --date, --session
python3 ${CLAUDE_SKILL_DIR}/display/timeline.py reveal "custode"                          # hide: back to secret
python3 ${CLAUDE_SKILL_DIR}/display/timeline.py remove "rogo"
python3 ${CLAUDE_SKILL_DIR}/display/timeline.py list                                      # all of them, the secret ones too
```

- **No `--date` = today**, at the time of day the campaign calendar is on (`calendar.py`). A date is written as the calendar writes it; leave the year out for the current one. A date the calendar does not have is refused.
- **Times of day:** `midnight dawn morning midday afternoon dusk evening night` (Italian words are understood). Within a day, events with no time come first, then by time of day, then in the order they were added.
- A campaign with no `calendar.json` can still keep a timeline: `--date` is then free text and the events stay in the order they were added.
- An event can be named by any part of its title that means one only. A wrong name changes nothing.
- Stored in `<campaign>/timeline.json`; `--campaign NAME` (before the subcommand) works on another campaign.

**How to keep it:** add an event when it happens, in the same turn — the date comes from the calendar, so keep the calendar moving (`calendar.py advance …`) and the timeline dates itself. Write titles as the party would remember them ("Il rogo della strega è fermato"), one line of `--note` for what changed. Pass `--session N` so the players can find the evening it was played. At the first load of a campaign that has none, fill it in from `session-log.md` with `--date`. **Only what the party knows** unless `--secret`: a secret event is your own note of when something happened off-stage, and becomes visible with `reveal` when the party learns of it.

---

## A Split Party — `display/split.py` and `send.py --group`

Who is with whom when the characters are in more than one place, so that each player reads their own character's scene only.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/split.py set "Collina: Hernio, Lyra" "Cappella: Lio, Vardamir" "Rocca: Ajeje"
python3 ${CLAUDE_SKILL_DIR}/display/split.py move "Ajeje" "Collina"       # joins another group — or goes off alone: move "Lio" "Sentiero"
python3 ${CLAUDE_SKILL_DIR}/display/split.py rename "Rocca" "Scala della Rocca"
python3 ${CLAUDE_SKILL_DIR}/display/split.py show
python3 ${CLAUDE_SKILL_DIR}/display/split.py join                         # everyone is together again

python3 ${CLAUDE_SKILL_DIR}/display/send.py --group Collina << 'DNDEND'  # only Hernio's and Lyra's players read this
I morti si voltano tutti insieme verso la montagna.
DNDEND
python3 ${CLAUDE_SKILL_DIR}/display/send.py --group Rocca --npc "L'adepto" << 'DNDEND'
«La Custode ti vuole vedere. Giù. Subito.»
DNDEND
python3 ${CLAUDE_SKILL_DIR}/display/send.py --only "Lio" << 'DNDEND'     # one character, split or not
Una voce che senti solo tu: «Figlio di Kalda.»
DNDEND
```

- A group is `"Name: Character, Character"`; the name is usually the place. Characters and groups can be written by any part of the name that means one only. A character is in one group; one left out of every group reads only what is sent to the whole table (`set` and `show` list them).
- `--group` / `--only` work with plain narration and with `--npc`, `--player`, `--action`, `--dice`, `--tutor` and `--image`. A wrong group or name sends **nothing** and exits 2 — it never falls back to sending to everyone.
- **Who sees what:** the players named get the piece; the other players get "… meanwhile, elsewhere …" (once, however many pieces follow); the DM's screen and the shared table screen get everything, with a line across the story — "Collina · Hernio, Lyra", then "The whole party" when the story is for everyone again. A reload or a late login replays to each player only their own scenes. Each player also sees who they are with (a pill in the top bar, a notice when the groups change).
- **Not hidden:** dice requests and their results, stats, party cards, handouts, the region map. Images sent with `--image --group` are.
- When the last two groups meet through `move`, the split ends by itself. `join` ends it at once.
- Stored in `<campaign>/split.json`; `--campaign NAME` (before the subcommand) works on another campaign.
- Session tail replay: an entry with an `only` list is replayed with `--only "<names, comma-separated>"`.

---

## Companions — `display/companion.py`

A small sheet for whatever travels with the party and has hit points but is not a player character: a mount, a familiar, an animal, a hired guard, a summoned creature. On the display each one is a chip on its owner's card (name and hit points) that opens into its own sheet; the **Companions** panel lists them all.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/companion.py add "Fulmine" --owner "Lyra" --kind mount --from "riding horse"
python3 ${CLAUDE_SKILL_DIR}/display/companion.py add "Nebbia" --owner "Vardamir" --kind familiar --from raven --note "vede con i suoi occhi"
python3 ${CLAUDE_SKILL_DIR}/display/companion.py add "Ser Bertrand" --kind ally --hp 27 --ac 16 --speed "9 m" \
    --attack "Spada lunga: +5 a colpire, 1d8+3 taglienti" --trait "Non abbandona mai un ferito"
python3 ${CLAUDE_SKILL_DIR}/display/companion.py hp "Fulmine" -5          # damage · +3 heals · =9 sets · full restores
python3 ${CLAUDE_SKILL_DIR}/display/companion.py set "Fulmine" --ac 12 --note "ferrato di fresco"
python3 ${CLAUDE_SKILL_DIR}/display/companion.py set "Nebbia" --owner ""  # with the whole party; --name renames
python3 ${CLAUDE_SKILL_DIR}/display/companion.py remove "Fulmine"
python3 ${CLAUDE_SKILL_DIR}/display/companion.py list
python3 ${CLAUDE_SKILL_DIR}/display/companion.py show "Fulmine"
```

- `--from` copies Armour Class, hit points, speed, attacks and traits from an SRD creature (Italian names understood), written in the campaign's language. Anything you pass (`--hp`, `--ac`, `--attack`…) replaces what was copied.
- Kinds: `mount`, `familiar`, `pet`, `ally` (also `cavalcatura`, `famiglio`, `animale`, `alleato`). `--owner` is the PC it belongs to; with no owner it is the party's and shows in the panel only.
- A name can be cut to any part that means one companion only. A mistake changes nothing.
- Stored in `<campaign>/companions.json`; `--campaign NAME` (before the subcommand) works on another campaign.

**Rules of use:** a companion is **never** added to the player list (`push_stats --player`) — that is for PCs. Its owner's player decides what a mount, familiar or pet does and you resolve it; an `ally` is an NPC you play. Apply every wound and every healing with `hp`, in the same Bash call as the narration that causes it; at 0 the script prints `★ DOWN`. In initiative a mount acts on its rider's turn, a familiar and an ally get their own entry in the `combat.py init` list as `"type":"npc"`. `remove` it when it dies, is dismissed or leaves.

---

## Puzzles — `display/puzzle.py`

A puzzle the players solve with their own hands, on their own screens. One at a time on the table; anyone may try, everyone sees each try, and the answer never leaves the display server. Needs the display running.

```bash
# A combination lock — wheels to turn
python3 ${CLAUDE_SKILL_DIR}/display/puzzle.py lock "Il forziere di Brakka" --code 3-7-1 --attempts 5 --hint "Le date sulla lapide"
python3 ${CLAUDE_SKILL_DIR}/display/puzzle.py lock "La porta delle rune" --code S-O-L --feedback
python3 ${CLAUDE_SKILL_DIR}/display/puzzle.py lock "Il sigillo" --code 2-5-8 --symbols runes     # places in ᚠᚢᚦᚨᚱᚲᚷᚹ

# A riddle — any accepted answer opens it (case, accents, punctuation and a leading article do not matter)
python3 ${CLAUDE_SKILL_DIR}/display/puzzle.py riddle "L'enigma della porta" --answer eco --answer "il rimbombo" << 'DNDEND'
Parlo senza bocca e sento senza orecchie.
Non ho corpo, ma prendo vita con il vento. Chi sono?
DNDEND

# A cipher — you write the message, the script scrambles it; the players turn a wheel until it reads true
python3 ${CLAUDE_SKILL_DIR}/display/puzzle.py cipher "Il biglietto del contrabbandiere" --plain "la chiave è sotto la terza pietra" --shift 7

python3 ${CLAUDE_SKILL_DIR}/display/puzzle.py hint                           # show the hint you stored (or: hint "a new one")
python3 ${CLAUDE_SKILL_DIR}/display/puzzle.py status                         # who tried what, attempts left
python3 ${CLAUDE_SKILL_DIR}/display/puzzle.py close                          # take it off the table
```

- `--attempts N` is the number of tries the **whole table** gets (default: no limit). `--feedback` makes a lock say how many wheels are right after a wrong try. `--text "…"` (or stdin) is what is written on the thing; `--hint` is kept until you run `hint`.
- A lock has 2 to 8 wheels of `digits`, `letters` or `runes` (guessed from the code).
- **When it is over you are told** with the next `check_input.py` / `autorun_wait.py` (it ends the autorun wait): `[[PUZZLE "…" SOLVED by Aldric (3-7-1) at try 2 …]]` or `[[PUZZLE "…" FAILED — the 5 attempts are spent …]]`. Narrate what opens, or the consequence, then `close`.
- Opening a new puzzle replaces the one on the table.

**How to use one:** the puzzle on the screen is the object in the fiction — the lock on the chest, the words carved over the door, the note in the dead man's pocket — so plant the clues in the world first (the numbers on a gravestone, a rhyme in a handout) and let the players connect them. Give limited attempts only when failing has a consequence you are ready to narrate (a needle trap, an alarm, a jammed mechanism); otherwise leave it open and use a clock for the pressure. If the table is stuck and the fun is draining, `hint` — do not let a puzzle stall the session. A character's Investigation or Arcana check can earn a hint; it never solves the puzzle for the players.

---

## Region Map — `display/region_map.py`

The map of the region, drawn on parchment as the party discovers it: places visited or heard of, roads with the days of travel, and a flag where the party is. Saved in `<campaign>/region.json`; every screen has it one tap away, and tapping a place shows what the party knows about it and how many days away it is. No image backend needed.

```bash
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py init "Valle di Cenere" --legend "I numeri sulle strade sono giorni di cammino"

# The first place needs a position on a 0–100 grid (x → east, y → south); start near the middle:
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py add "Sarvenna" --kind city --at 40,55 --note "Capitale del ducato"
# Every other place: where it is from one already on the map. It is placed and the road is drawn:
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py add "Cripta di Vessar" --kind dungeon --near "Sarvenna" --dir NE --days 2 --road trail
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py add "Porto Grigio" --kind port --near "Sarvenna" --dir W --days 3 --rumor

python3 ${CLAUDE_SKILL_DIR}/display/region_map.py road "Cripta di Vessar" "Porto Grigio" --days 4 --kind trail
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py here "Sarvenna"            # the party is here; shows the map
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py travel "Cripta di Vessar"  # shortest known route; moves the party
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py note "Sarvenna" "Il duca è morto; regge il siniscalco"
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py mark "Porto Grigio" visited   # or rumor: the place changes, the party stays, no postcard
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py here "Sarvenna" --quiet    # move the flag without a postcard (travel --quiet too)
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py list                       # places, coordinates, roads
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py remove "Porto Grigio"
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py show                       # put the map in the story now

# A small region — a village and what lies an hour or two around it — is counted in hours:
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py scale hours                # roads read in hours, places are set out again
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py add "Carbonaia" --near "Vallombra" --dir W --hours 1 --road trail
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py road "Carbonaia" "La Rocca Muta" --hours 3
python3 ${CLAUDE_SKILL_DIR}/display/region_map.py relayout                   # set every place at the distance its road says
```

- **Kinds:** `city town village castle tower ruin dungeon forest mountain lake port temple camp landmark` (Italian words — città, villaggio, rovine, cripta, bosco… — are understood). **Roads:** `road` (default), `trail`, `river`, `sea`. **Directions:** `N NE E SE S SW W NW`.
- **Add a place only when the characters learn it exists** — they arrive, read it on a handout, or an NPC names it. `--rumor` = heard of but never seen: drawn faint with a question mark; reaching it with `travel` or `here` makes it visited. Never put secrets on the map.
- **Keep it consistent with `world.md`**: same names, same directions and distances. Run `list` before adding if unsure where things are. Half days are fine (`--days 1.5`).
- `travel` follows the shortest route along the roads on the map, marks every place on the way as visited and prints the legs and the total days. **It does not move the calendar**: when the journey has been played (encounters, camps), advance it with `calendar.py -c <campaign> advance N days`. If no known road leads there, add one with `road` — or use `here` when the party gets there some other way (teleport, ship, captured).
- The map zooms out by itself when the known world outgrows the sheet. `note` text is shown to the players: write only what the party knows.
- **Days or hours.** A map counts in days unless you say `scale hours`. Use hours when most places are less than a day apart: in days anything under a day is drawn at the same minimum distance, so an hour and half a day look alike and everything huddles round the middle. In hours the roads are as long as they take (`--hours 1.5`; a day is 8 hours), the numbers on them read `1h`, `3h`, and the map is enlarged to fill the sheet. `scale hours` on an existing map sets the places out again along their roads, keeping the directions; give each road its hours first (`road A B --hours N`) or run `relayout` after. `--keep` changes the unit and leaves the places where they are. A far-off place (the capital, twelve days away) is better left in the legend than drawn on a map in hours. `travel` then prints hours and the `calendar.py … advance N hours` to run.
- **Without a postcard.** `here`, `travel` and `show` put the map in the story as a picture; that is right when the whole party moves. To update the map quietly — a place a scout has reached, a rumour confirmed, the flag moved in the middle of a scene — use `mark "<place>" visited|rumor` or add `--quiet` to `here` / `travel`: every screen's Region map changes, nothing is added to the story.

## Generated Images — `display/image_gen.py`

**In play, generate only `scene` images of places (plus battle maps via `map_render.py`)** — see `SKILL-situations.md` → *Images & Maps*. The other kinds below are for explicit player requests only.

Portraits, monsters, scenes and items. Backend (Pollinations / local Forge / Gemini / off) is set in `~/.config/claude-dnd/images.json` — setup: `docs/SKILL-images.md` at the plugin root.

```bash
# New NPC portrait (prompt: English, physical description only)
python3 ${CLAUDE_SKILL_DIR}/display/image_gen.py --kind portrait --subject "Vesna" \
  --prompt "half-elf innkeeper woman, 50s, grey braid, burn scar on left hand, wary eyes, leather apron" \
  --caption "Vesna, l'ostessa"

# Same subject again → re-shows the cached file, no generation, no --prompt needed
python3 ${CLAUDE_SKILL_DIR}/display/image_gen.py --kind portrait --subject "Vesna"

python3 ${CLAUDE_SKILL_DIR}/display/image_gen.py --kind monster --subject "Ghoul" --prompt "..."
python3 ${CLAUDE_SKILL_DIR}/display/image_gen.py --kind scene   --subject "Porto di Karsa" --prompt "..."

# A moment of the fight / a dramatic event — always a new image; the outcome, after the roll
python3 ${CLAUDE_SKILL_DIR}/display/image_gen.py --kind action --subject "Lllooo colpisce il segugio" \
  --prompt "stout dwarf warrior, braided black beard, chain mail, greataxe raised high, dark tavern" \
  --caption "Lllooo alza l'ascia"

# Two subjects: one --figure each (shape:position:size | its own description); --prompt = the whole scene.
python3 ${CLAUDE_SKILL_DIR}/display/image_gen.py --kind action --subject "Lllooo spacca il segugio" \
  --prompt "a dwarf warrior cleaving a fire elemental hound with a greataxe in a dark medieval tavern" \
  --figure "humanoid-short:left:large | stout dwarf warrior facing right, braided black beard, chain mail, swinging a huge greataxe" \
  --figure "quadruped:right:large | fire elemental hound facing left, body of cracked black charcoal and grey ash, glowing lava cracks" \
  --caption "L'ascia di Lllooo spacca il segugio"

python3 ${CLAUDE_SKILL_DIR}/display/image_gen.py --kind item    --subject "Lama di Vessar" --prompt "..."

python3 ${CLAUDE_SKILL_DIR}/display/image_gen.py --list      # this campaign's images + the prompts used
python3 ${CLAUDE_SKILL_DIR}/display/image_gen.py --status    # backend + keys (masked)
```

`--subject` is the cache key — always use the canonical name from `npcs.md`. `action` never reuses the cache (each call is the next `--vN` of its subject). `--figure` (repeatable, up to 4): on the local backend with `local_couple` each description is its own regional prompt (Forge Couple) and a light depth sketch places the silhouettes; elsewhere the descriptions are folded into the one prompt. `--compose SPEC` = positions only, one shared prompt. Kinds and framing: `portrait` head and shoulders · `monster` full body · `scene` wide establishing shot · `action` medium shot, motion · `item` single object. Keep prompts to one subject and one action (12–25 words); start PC prompts with their sheet's `**Image look:**` line. `--regenerate` makes a new version (`--v2`, …) when the old one is wrong. `--seed N` fixes the seed; the one used is stored in `media/index.json`. Exit code 1 + a stderr line on a backend failure; exit 0 with "images are off" when disabled.

---

## Handouts — `display/handout.py`

A document the party finds, shown as a sheet of paper in the story and kept in the players' **Documents** list (saved in `<campaign>/handouts.json`, so it is still there next session).

```bash
# Text from stdin (a heredoc keeps the line breaks), or --body for one line:
python3 ${CLAUDE_SKILL_DIR}/display/handout.py --title "Lettera trovata sul corriere" --kind letter --from "V." << 'DNDEND'
Ilde,
il carico parte alla terza luna. Nessuno deve sapere della cripta.
Brucia questa lettera.
DNDEND

# A picture already in <campaign>/media/ (image_gen.py --kind item, or a map rendered with --no-send):
python3 ${CLAUDE_SKILL_DIR}/display/handout.py --title "Mappa del contrabbandiere" --image mappa.png

python3 ${CLAUDE_SKILL_DIR}/display/handout.py --list            # id, kind, title
python3 ${CLAUDE_SKILL_DIR}/display/handout.py --show a1b2c3d4   # put an old one back on every screen
python3 ${CLAUDE_SKILL_DIR}/display/handout.py --remove a1b2c3d4 # the party lost it, or it burned
```

| `--kind` | Looks like | Use for |
|---|---|---|
| `letter` (default) | handwriting, signature bottom right | letters, messages, confessions |
| `notice` | centred capitals in a double frame | wanted posters, edicts, shop signs, contracts |
| `journal` | italic on ruled paper | diaries, logbooks, ledgers, research notes |
| `scroll` | centred text on dark parchment | prophecies, rituals, inscriptions, riddles |
| `note` | a small tilted scrap | hurried notes, passwords, a name on a napkin |

**When to use it:** whenever the characters hold a text in their hands and its exact wording matters — a clue to re-read, a riddle, a contract to sign, a list of names. Write the document itself, in the voice of whoever wrote it (title = what the players would call it; `--from` = the signature, if it has one); narrate the finding with `send.py` as usual and do not repeat the text in the narration. For a text only one character reads in secret, use `whisper.py` instead.

**In another language:** `--language Elfico` (English or Italian names: Elvish/Elfico, Dwarvish/Nanico, Infernal/Infernale, Thieves' Cant/Gergo dei ladri…, or one the campaign invented). Who can read it is worked out from the `**Languages:**` line of each sheet at the table when it is handed out; the script prints who. Everyone else's screen gets the text turned into the glyphs of that script — the server never sends them the words — with a note saying who can read it. The table screen and yours show the text with an "In Elfico" tag. `handout.py --reader <id> "Hernio"` lets one more character read it (comprehend languages, a dictionary, someone teaching them) and shows it again; `--list` shows each language and its readers.

---

## Continuity Autosave — `scripts/autosave_checkpoint.py`, `scripts/install_autosave_hook.py`

Behind-the-scenes continuity checkpoint for long sessions, so a context compaction never loses the player's place. Two layers; see the *Continuity micro-save* rule in SKILL.md and the `/dm:dnd autosave` command.

```bash
# Opt-in: register the Stop hook (writes ~/.claude/settings.json, idempotent)
python3 ${CLAUDE_SKILL_DIR}/scripts/install_autosave_hook.py
python3 ${CLAUDE_SKILL_DIR}/scripts/install_autosave_hook.py --uninstall
python3 ${CLAUDE_SKILL_DIR}/scripts/install_autosave_hook.py --status

# The hook target (also runnable by hand to force a snapshot or inspect state)
python3 ${CLAUDE_SKILL_DIR}/scripts/autosave_checkpoint.py --status
python3 ${CLAUDE_SKILL_DIR}/scripts/autosave_checkpoint.py --campaign <name> --snapshot-only
```

`autosave_checkpoint.py` runs as a Claude Code **Stop hook** (after each turn). It reads the active campaign from `<runtime-dir>/active-campaign.json` (written at `/dm:dnd load`) and the `autosave` flag from that campaign's `state.md`. It **no-ops** when no campaign is active (e.g. a non-D&D session), when `autosave: off`, or when already inside a hook-driven continuation. Every turn it snapshots `state.md` to the runtime dir; every N turns (default 10, `DND_AUTOSAVE_EVERY` to override) it emits a Stop-hook `block` decision that prompts the DM to flush continuity before yielding. The hook is **opt-in** — the in-model micro-save cadence works without it.

**When to use:** offer `install_autosave_hook.py` to players running long imported modules who hit compaction mid-session. The flag toggle (`/dm:dnd autosave on|off`) is the in-session control.

## Campaign Book — `scripts/campaign_book.py`

The chronicle of the campaign as a book to read, print or send: HTML and PDF.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/campaign_book.py --campaign <name>
python3 ${CLAUDE_SKILL_DIR}/scripts/campaign_book.py --campaign <name> --title "La Corona di Cenere" --sessions 1-4
python3 ${CLAUDE_SKILL_DIR}/scripts/campaign_book.py --campaign <name> --loot --portraits --out ~/Desktop
```

- **What goes in:** a cover, the party (from the character sheets), the region map, one chapter per session — from `session-log.md` and `session-log-archive.md`: the `### Recap`, `### Key Events`, `### Decisions Made` and the closing `### Session Recap` — with the place scenes and the last state of each battle map of that evening, and the handouts as an appendix.
- **What never goes in:** `### DM Calibration`, `### Open Threads`, `### XP Awarded`, DM notes, anything from `state.md` or `world.md`. `--loot` adds `### Loot & Changes`; `--portraits` adds the characters' portraits when the campaign has them.
- Written to `<campaign>/book/<name>.html` and `.pdf`; the display then shows every player a **Campaign book** entry that downloads the PDF (`--out DIR` writes elsewhere and is not offered). The PDF needs Chrome, Edge or Chromium, like the character sheet's; without one the HTML is still written.
- Headings are in the campaign's language (`language:` flag, or `--lang it`).

**When to run:** at `/dm:dnd end`, after the save, when the DM wants it — and whenever a player asks for "the story so far". Because the chapters are printed from the session log as it is, **write Recap, Key Events and Decisions as the players lived them**: what only you know (a false lead, an NPC's real motive) belongs in Open Threads or the DM notes, never there.

---

## Campaign Backup — `scripts/backup.py`

A dated zip of the campaign folder in `<DATA root>/backups/<campaign>/`, so a bad save or a wrong edit is never the only copy.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/backup.py save    --campaign <name> --label end   # every /dm:dnd end
python3 ${CLAUDE_SKILL_DIR}/scripts/backup.py list    --campaign <name>
python3 ${CLAUDE_SKILL_DIR}/scripts/backup.py restore --campaign <name> 1 --yes       # 1 = the newest
```

- It holds every file of the campaign except `media/` (pictures and maps are never edited and are most of the weight; `--media` for a complete copy) and the global roster sheets.
- The newest 20 are kept (`--keep N`, `0` = all). `--dest DIR` or `DND_BACKUP_DIR` puts them on another disk or in a synced folder.
- `restore` saves what is there now as `…-pre-restore.zip`, then puts the campaign back exactly as it was in the archive — files created since are removed, `media/` is left alone. It only runs with `--yes`: **ask the DM first, and stop the display before restoring** (it keeps writing `session_tail.json`). `--roster` also puts back the roster sheets.

**When to run:** at `/dm:dnd end` (step 1h); before anything that rewrites many files at once (a level-up of the whole party, a migration, an `npc rename`); whenever the DM asks. Not on every save — the point is a copy from *before* the session's edits went wrong.

---

## Usage Limit — `scripts/quota.py`

The real figure of the 5-hour usage limit, so the night never stops without warning. Claude Code passes it to the **status line** only (`rate_limits.five_hour.used_percentage` and `resets_at`, for subscribers); the status line saves it to `<runtime>/quota.json`, and this script and the display read it back.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/quota.py           # quota: 78% · reset 01:20 — warn (75%): …
python3 ${CLAUDE_SKILL_DIR}/scripts/quota.py --json    # {"pct": 78.0, "resets_at": 1794046031, "level": "warn"} or {}
```

- `fine` below 75%, `warn` from 75% (about an hour left: aim to close the scene), `save now` from 90% (close the scene and `/dm:dnd save`). SKILL.md → *Long sessions* says when to run it.
- `quota: unknown` when there is nothing to go on: no file, a window that has already reset, a file older than five hours without a reset time. Never a guess.
- The display shows a quiet pill to everyone (`quota 78% · 01:20`), amber from 75%, red from 90%, and nothing without data. It rereads the file every 20 seconds.
- **One-time setup — the status line must save the figure.** A status line written in shell adds one line:
  ```bash
  input=$(cat); echo "$input" | python3 ${CLAUDE_SKILL_DIR}/scripts/quota.py record
  ```
  A status line in another language writes `{"rate_limits": <the object it received>, "saved_at": <epoch seconds>}` to `<runtime>/quota.json` (`DND_RUNTIME_DIR`, else `<DND_CAMPAIGN_ROOT or ~/.claude/dnd>/.runtime`). The field names belong to Claude Code and may change: the reader accepts snake or camel case and a reset time in seconds, milliseconds or ISO.
- The file is local to the DM's PC: it is never part of a campaign or of its backups.

---

## Lazy Corpus — `scripts/corpus_check.py`

Imported (structured) campaigns keep the full module text as a lazily-loaded reference layer instead of inlining it. Layout:

```
<campaign>/
  world.md           # load-time core (Foundations, Three Truths, factions)
  world-nodes.md     # lazy: full Quest Seed Bank + Adventure Nodes (per-act read)
  arc.md             # lazy: full act/chapter tree (state.md holds current+next only)
  source-index.md    # chapter-id -> source file -> one-line scope
  source/<id>.md     # lazy: one file per chapter, the module's source text
```

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/corpus_check.py --campaign <name>
```

Validates that every chapter id in `source-index.md` has a matching `source/<id>.md` (and vice-versa) and that `arc.md` exists. Run it at the end of `/dm:dnd import`. A campaign with no `source/` layer (dynamic, sandbox, or a pre-v2.2.0 import) is reported as a clean no-op — nothing to validate, and its load path is unchanged.
