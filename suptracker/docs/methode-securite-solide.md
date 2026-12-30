# When is a « sécurité » solid? Method note (24 December 2026)

Decision this note supports: a « vœu de sécurité » is called **solid from 80 %**, ten points above the 70 % threshold. Its zone does
not change under 80 %; its reliability becomes « moyenne ». Everything here is re-measured by `scripts/redteam_solide80.py`
(`--tableau` prints the table).

## 1. The question
The site calls a sécurité « solide » to tell a student that one vœu protects their list. The useful property is therefore not « the rate
was at least 70 % » but « **a rate read at this level is still at least 70 % at the next campaign** ». This describes the rate of a
formation. It is never a student's chance of admission.

## 2. Data
- Unit: one published line (a formation, a kind of bac, a pair of specialties or a series), with at least 20 candidates in both campaigns.
- Lines of the jury reports, 2025 to 2026: 6,069 bac général, 2,246 techno and 610 pro lines at 70 % or more.
- Rate of the fiche Parcoursup for the student's kind of bac, 2025 to 2026: 3,962, 3,046 and 2,076 formations.
- Replication: the ministry's rate for every candidate, 2022 to 2025 (about 5,400 formations a year).
- Lines of one formation look alike, so half-samples and intervals draw formations, never lines.

## 3. What was found
**The first idea, a 95 % margin of error, was tested and rejected.** It treats the candidates of one year as a random draw. From one
campaign to the next a rate moves by 12 to 16 points (standard deviation); the draw explains only 5 to 7 of them. The remaining 11 to 15
points are real movement: places, competitors, the candidates themselves. At the same level, more candidates do not help (measured
between 70 and 80 %, where the question was asked): between 70 and
80 % (bac général), 44 % of the rates hold with 20 to 99 candidates and 40 % with 250 or more. A margin of error would have called « solid »
a 76 % read on 300 candidates, which holds one time in two.

**What decides is the distance to the threshold.** Share of the rates still at 70 % or more at the next campaign:

| Published rate | 70-75 % | 75-80 % | 80-85 % | 85-90 % | 90 % and more | holds more often than not from |
|---|---|---|---|---|---|---|
| Report line, bac général | 38 % | 48 % | 64 % | 78 % | 94 % | 78 % |
| Report line, bac techno | 33 % | 40 % | 55 % | 65 % | 79 % | 80 % |
| Report line, bac pro | 27 % | 40 % | 54 % | 64 % | 80 % | 80 % |
| Fiche, bac général | 43 % | 57 % | 67 % | 75 % | 91 % | 76 % |
| Fiche, bac techno | 40 % | 45 % | 60 % | 69 % | 83 % | 80 % |
| Fiche, bac pro | 41 % | 53 % | 60 % | 67 % | 82 % | 74 % |

## 4. The rule, and why 80 %
Criterion: the lowest level from which a rate holds **more often than not**, in every kind of bac. It falls between 74 and 80 %; one level
for everybody, on the careful side, is 80 %.

- **Out of sample.** The level learnt on a random half of the formations is 78 % (bac général) and 80 % (techno, pro). On the other half,
  88 %, 71 % and 71 % of the rates hold from 80 %, against 43 %, 37 % and 32 % under it.
- **Other years.** With the ministry's rate, 80-85 % held 77 % of the time (2022 to 2023), 78 % (2023 to 2024) and 63 % (2024 to 2025, the
  year its calculation changed). Rates of 70-80 % held 55 to 68 % of the time in the two calm years, 43 to 54 % in the last one.
- **Rival rules** (margin, number of candidates, a combination) do no better at the same number of vœux withdrawn; this one needs one
  number and also applies where the number of candidates is not published.

## 4 bis. Two adjustments (audit 10, 24 December 2026)
Measured by check SO9, on rates of 80 % or more.

**Five admits of the student's bac, no longer ten.** The old floor withheld « solid » from every small BTS. Rates that still reach 70 % at
the next campaign (fiche, 2025 to 2026):

| Admits of the bac | bac général | bac techno | bac pro |
|---|---|---|---|
| 5 to 9 | 85 % (539) | 76 % (825) | 74 % (725) |
| 10 to 19 | 87 % (572) | 77 % (451) | 78 % (416) |

Under 5 admits the share of admits at the student's level has no meaning: the floor stays there.

**A bac général is asked for the previous campaign too,** as a techno and a pro already were. On the ministry's rates, a rate of 80 % or
more whose previous campaign was under 70 % held 64 % (2023) and 60 % (2024) of the time, against 93 % and 83 % for the others. The rule
reads the bac général rate the fiche Parcoursup published for that campaign. When it published none, nothing is held against the
formation: no figure is not a low figure.

**One solid safety is not enough.** Among solid safeties, one rate in 10 to 25 falls under 50 % at the next campaign; two at once, less
than one time in a hundred. The list says to aim for two. This counts formations, never a student's chances.

## 4 ter. A bac techno or pro read on the whole route (26 December 2026)
A report publishes a line for the large series only. Without one, or when the student gives no series, the zone reads the rate the fiche
publishes for every bac techno (or pro), and until now it was never solid: such a student had **no solid sécurité at all**.

**80 % at two campaigns was the first proposal, and it was rejected.** It holds for the route's own rate, not for these students. Measured
on their lines of 2026 (students with no line of their own in 2025, mostly the pooled « Autres » line), in formations whose route reached
the level in 2024 (estimate) and 2025 (fiche):

| Level, two campaigns running | bac techno: 70 % or more | under 50 % | bac pro: 70 % or more | under 50 % |
|---|---|---|---|---|
| 80 % | 66 % (975 lines) | 15 % | 60 % (546) | 17 % |
| **90 %** | **77 % (599)** | **9 %** | **68 % (288)** | **15 %** |
| 95 % | 80 % (458) | 8 % | 74 % (176) | 13 % |
| For comparison, the student's own line at 80 % (2025 to 2026) | 71 % (1,615) | 9 % | 70 % (391) | 11 % |

**The rule: 90 %, at the campaign read and at the one before, both published by the fiche.** For a bac techno it protects at least as well as
the student's own line. For a bac pro it holds about as often (95 % interval, formations drawn: 62 to 74 %), but falls under 50 % a little
more often. The student's own line still comes first: when it is published, it decides alone. Everything else stays (two campaigns, 5
admits, the share of admits). Measured again by `scripts/redteam_solide_voies.py --real --tableau`.

Limits: one transition only; the first of its two campaigns is our estimate, since the fiches of 2024 do not exist; few lines for the open
licences of a bac pro (25).

## 4 quater. « Cible » and « ambitieux » near a threshold (27 December 2026)
A sécurité has been kept away from its threshold since 24 December. A « cible » at 68 % still said « fiabilité : forte ». The zones read
without hesitation, bac général, two transitions (targets 2023 and 2024), kept their category at the next campaign as follows:

| Distance to the nearest threshold (30 or 70 %) | cible | ambitieux |
|---|---|---|
| under 5 points | 63 % (8,084) | 48 % (3,847) |
| 5 to 10 points | 77 % (9,100) | 69 % (4,208) |
| 10 points or more | 86 % (20,866) | 91 % (9,270) |

The rates the fiches publish, 2025 to 2026, 20 candidates or more both years: how many stayed on their side of the threshold.

| | bac général | bac techno | bac pro |
|---|---|---|---|
| ambitieux, 25 to 30 % | 55 % | 55 % | 59 % |
| ambitieux, 20 % or less | 86 % | 89 % | 88 % |
| cible, 30 to 35 % or 65 to 70 % | 59 % | 55 % | 55 % |
| cible, 40 to 60 % | 79 % | 76 % | 70 % |

**The rule.** Under 5 points from the threshold that holds the zone, the reliability is « moyenne » at best. The category, the rate and the
solid sécurité do not change. Only the side where the rate decides counts: an « ambitieux » from 30 % and a « cible » from 70 % hold to the
admits' share, not to the rate. About one « forte » in five of these two categories becomes « moyenne ».

**Corrected on 30 December 2026.** The rule read the rate only, so it also lowered zones the rate does not hold: a « cible » at 68 % with 40 %
of the admits at the student's level or lower is still a « cible » at 72 %. It now asks whether crossing the threshold would change the zone, at the share
the zone is read on. The same back-test (bac général, targets 2023 and 2024, readings without hesitation), how many kept their category:

| Under 5 points from a threshold | cible | ambitieux |
|---|---|---|
| the rate decides (« moyenne ») | 63 % (5,865) | 46 % (2,830) |
| the share of admits holds the zone (« forte » again) | 79 % (242) | 76 % (132) |
| 5 points or more away | 83 % (23,515) | 84 % (10,339) |

« Forte » again, bac général: 0 to 50 formations with a mention, 141 to 160 without one. Bac techno and pro: 0 to 2 with a mention, 44 (STMG) and 63
(bac pro) without one. None is lowered.

**Rejected.** Ten points instead of five: the 5-10 band holds 69 to 77 % of the time, close to the zones in general, and the word « forte »
would become rare. The « Autres » line is not touched here: its zones held as often as a named pair's (82 % and 80 % for a cible). For a
sécurité from 80 to 90 % it is another matter: see 4 sexies.

Re-measured by `scripts/redteam_fiabilite.py` (FB7).

## 4 quinquies. The measured stability, said by type of formation and level of the rate (27 December 2026)
One word, « fiabilité : forte », covered very different facts. The owner decided to say the measure beside a solid sécurité. Rates published
in 2025, with 20 candidates in both campaigns and 5 admits of the bac: how many were still at 70 % or more in 2026, by the level of the 2025 rate.
In brackets, the rates counted, on the warehouse of 28 December 2026 (the daily harvest of the fiches moves a few). The upper end of a band is left out (85 % reads « from 85 to 90 % »).

The rate read on the fiche (the whole bac, one rate a formation):

| Bac | Type | rate from 80 to 85 % | from 85 to 90 % | 90 % or more |
|---|---|---|---|---|
| bac général | Licences | 70 % (86) | 75 % (76) | 97 % (1,159) |
| bac général | BTS | 60 % (60) | 68 % (53) | 84 % (183) |
| bac général | BUT | 67 % (88) from 80 to 90 % | 67 % (52) | 88 % (95) |
| bac général | Preparatory classes | 89 % (57) | 98 % (80) | 99 % (164) |
| bac général | Engineering schools | 96 % (51) from 80 to 90 % | 96 % (51) from 80 to 90 % | 100 % (54) |
| bac techno | Licences | too few | too few | 88 % (443) |
| bac techno | BTS | 59 % (165) | 65 % (141) | 79 % (461) |
| bac techno | BUT | 73 % (64) from 80 to 90 % | 73 % (64) from 80 to 90 % | too few |
| bac pro | Licences | too few | too few | 85 % (257) |
| bac pro | BTS | 63 % (185) | 68 % (152) | 81 % (523) |

The student's own line of the jury's report (a pair, a series, a specialty; one formation can publish several lines, and the rates are counted):

| Bac | Type | rate from 80 to 85 % | from 85 to 90 % | 90 % or more |
|---|---|---|---|---|
| bac général | Licences | 64 % (222) | 75 % (219) | 95 % (2,236) |
| bac général | BTS | 53 % (60) from 80 to 90 % | 53 % (60) from 80 to 90 % | 72 % (86) |
| bac général | BUT | 51 % (68) | 66 % (100) | 93 % (199) |
| bac général | Preparatory classes | 86 % (104) | 97 % (143) | 99 % (366) |
| bac général | Nursing (IFSI) | 40 % (97) | 64 % (118) | too few |
| bac général | Engineering schools | 96 % (69) from 80 to 90 % | 96 % (69) from 80 to 90 % | 100 % (92) |
| bac techno | Licences | too few | too few | 77 % (267) |
| bac techno | BTS | 54 % (160) | 60 % (112) | 77 % (386) |
| bac techno | BUT | 64 % (61) | 72 % (108) from 80 to 90 % | 96 % (57) |
| bac pro | BTS | 55 % (86) | 61 % (62) | 80 % (196) |

**Why by level.** The distance to the threshold decides (section 3). One figure from 80 to 100 % said 94 in 100 beside a licence at 83 %, where
70 is the measure, and 67 in 100 beside an IFSI pair at 82 %, where it is 40.

**What the page says.** The band that holds the rate the zone reads, with its bounds in the sentence. A band under 50 formations is not said: the
page takes 80 to 90 % instead when that one is large enough (written in the cell), else it stays silent. A bac techno or pro read on the fiche is
solid only from 90 %, so it always reads the last column. The subject of the sentence is the rates, never the formations nor a student's
chance; « Pourquoi cette zone ? » adds how many rates, of how many formations. It is said to be our calculation, with its source.

**Under 70 in 100: « fiabilité : moyenne » (owner, 28 December 2026).** A sécurité whose band held fewer than 70 times in 100 (the rounded
figure the page prints) is no longer solid: it is « moyenne » at best, « Pourquoi cette zone ? » says why with the figure, and « Mes vœux », Plan B
and « Compléter ma liste » no longer count it as a solid one. Measured on the warehouse of 28 December: 194 of 2,488 solid sécurités for a bac
général with maths and physics and a mention bien, 58 of 1,455 (HGGSP and SES, assez bien), 14 of 198 (HGGSP and HLP, no mention), 42 of 451 for an
STI2D. The figure is one transition of one year; the next campaign moves the bands by itself.

**What it leaves out.** « Autre formation » mixes too many diplomas. PASS has no transition published and the L.AS have too few (103 lines, 82 in
100): both stay silent, never on the licences' figure. Our rule also asks the previous campaign at 70 % or more. The fiches of 2024 do not
exist, so this condition is not in the figure; nor is the 90 % asked at two campaigns of a bac techno or pro. With the ministry's rate of
2024 in the place of the missing fiches, the figures from 80 % were up to 12 points higher: what is shown is on the careful side.

Computed from the warehouse by `tenue.py`, so the next campaign replaces it by itself: each source reads its latest transition published by at
least half as many formations as its largest, so a harvest that has just started neither replaces nor empties the measure; re-derived by `scripts/redteam_tenue.py`, which also
checks these tables against the warehouse.

## 4 sexies. From 80 to 90 % without a measure: « moyenne » (owner, 30 December 2026)
Until then a silent band changed nothing: a sécurité that nobody had measured kept the best word. An audit of 30 December found the cost on the
report's pooled « Autres » line, read when the student's pair has no line of its own. Rates of the bac général, 2025 to 2026, 20 candidates in
both campaigns: how many of those from 80 to 90 % were still at 70 % or more (in brackets, the rates counted).

| « Autres » line, 80 to 90 % in 2025 | held | | « Autres » line, 80 to 90 % in 2025 | held |
|---|---|---|---|---|
| Licences | 60 % (91) | | Preparatory classes | 81 % (53) |
| BUT | 51 % (41) | | Engineering schools | 96 % (56) |
| BTS | 31 % (29) | | Business schools | 86 % (21) |
| Nursing (IFSI) | 11 % (35) | | **All** | **62 % (345)** |

At 90 % and more the same line held 90 % of the time (916 rates).

**The rule.** From 80 to 90 %, when no band is served for the rate the zone reads (4 quinquies), the reliability is « moyenne » at best, so
the sécurité is no longer solid (`tenue.muette`, `lec.muet`, `ZONE_RULES.mesure_access`). It applies to every source and every bac: the « Autres »
line, a type under 50 formations or never measured (PASS, L.AS, « Autre formation », EFTS), the report's total, the all-candidates rate of 2025.
The zone and the rate do not move. A measured band keeps its result, from 90 % nothing changes, and the reason given is the true one: the
site has no proof for this case. Not « not measured »: the table above measures the « Autres » line. Not that such rates held badly either: that is said
only with a served band.

**Three types are spared**: preparatory classes, engineering and business schools, at every source, because their rates held 70 times in 100 or
more on that line. The proof is the bac général's: from 80 to 90 % the « Autres » line gives one such rate at both campaigns for a bac pro and seven for a bac techno, so the
pages say « dont les taux ont mieux tenu pour le bac général ». They are named in `tenue.EPARGNEES` and not derived at serving time: 21 rates of business schools are under the floor of 50
the site asks of its own measures. TN10 of `scripts/redteam_tenue.py` measures the three again on every warehouse and fails under 70 in 100: the owner
then decides again. The proof is one transition of one line. On the all-candidates rate of 2025 the preparatory classes held 15 times in 30 only;
no preparatory class is in that case today.

**What it changes**, for the profiles measured on the warehouse of 31 December 2026 (solid sécurités lost, of those there were):

| Profiles measured | lost | of |
|---|---|---|
| Bac général, two specialities, a mention (16 profiles) | 104 to 214 (7 to 11 %) | 1,394 to 2,326 |
| Bac général, two specialities, no mention (9) | 16 to 28 | 181 to 194 |
| Bac général without its two specialities, a mention (4) | 68 to 109 (68: assez bien) | 1,556 to 2,324 |
| Bac général without its two specialities, no mention (1) | 14 | 199 |
| Bac techno (5) | 0 to 13 | 256 to 536 |
| Bac pro (2) | none | 15 and 182 |

With two sécurités drawn at random in the profile's own ones, the lists that say « aucun vœu de sécurité solide » go from 31-44 % to 35-48 % with a mention.

**Not extended**, as told to the owner: at 90 % and more, families that held less keep « forte » (« Autres » line: 31 of 45 for the BTS, 11 of 21 for the
L.AS). It reverses the decision of 27 December (« Autres » line unchanged), which rested on the « cible » measure.

## 4 septies. The campaign before, for a bac techno or pro: the published rate first (30 December 2026)
Such a sécurité is solid only if the campaign before reached 70 % too (15 December). The test read our estimate of 2025, although the fiche
publishes the rate of 2025. It now reads the published rate (20 candidates, counted like the ministry), our estimate only where there is none. It corrects
both ways: 27820 (licence AES, Périgueux), 100 % on the fiche two campaigns running, was held back by an estimate of 59 %; 14565 loses « forte », its fiche
published 66 % for 2025. Solid sécurités, on the warehouse of 30 December 2026: STI2D assez bien 407 to 419 (14 gained, 2 lost), STMG without a mention 256 to 262, ST2S assez bien 385
to 394 (10 gained, 1 lost), bac techno without a series, bien 536 to 547, bac pro assez bien 182 to 183, bac pro without a mention 15, unchanged.
« Pourquoi cette zone ? » names the figure read, because the page may also show our estimate on the other side of 70 % (10310: 46 % estimated, 78 % published).

## 5. Limits
- One full transition only for the reports and the fiches, a year when rates fell by 3 to 5 points on average. In a calm year 80 % is careful.
- The 2026 reports and fiches have not yet been checked against the ministry's file.
- « Solid » is not certain: for a bac techno or pro, about three rates in ten from 80 % fell under 70 %. Their other two conditions stay
  (the student's own line, two campaigns); their joint effect cannot be measured before a third campaign.
- The level was chosen on the data that motivated it; the half-sample test limits this, only new data can settle it.

## 6. Written before the next data
When the 2027 rates are published, `redteam_solide80.py` (SO5) measures 2026 to 2027 by itself. The level stays at 80 % if, for each group
of 300 lines or more, the learnt level is between 72 and 84 %, at least two rates in three hold from 80 %, and the gap with the rates under
80 % is at least 20 points. Otherwise the check fails and the owner decides again.
