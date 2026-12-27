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

**Rejected.** Ten points instead of five: the 5-10 band holds 69 to 77 % of the time, close to the zones in general, and the word « forte »
would become rare. The « Autres » line is not touched: its zones held as often as a named pair's (82 % and 80 % for a cible).

Re-measured by `scripts/redteam_fiabilite.py` (FB7).

## 4 quinquies. The measured stability, said by type of formation (27 December 2026)
One word, « fiabilité : forte », covered very different facts. The owner decided to say the measure beside a solid sécurité. Rates of 80 % or
more in 2025, with 20 candidates in both campaigns and 5 admits of the bac: how many were still at 70 % or more in 2026.

| Rate read on the fiche (the whole bac) | bac général | bac techno | bac pro |
|---|---|---|---|
| Licences, L.AS, PASS | 94 % (1,321) | 85 % (475) | 81 % (280) |
| BTS | 76 % (296) | 72 % (767) | 75 % (860) |
| BUT | 78 % (183) | 79 % (99) | too few |
| Preparatory classes | 97 % (301) | too few | too few |
| Nursing (IFSI) | 63 % (62) | too few | too few |

The student's own line of the jury's report has its own figures (BTS: 64 %, 69 % and 70 %), said only when the zone reads that line. Under 50
formations nothing is said. The sentence counts published rates of formations, never a student's chance.

**What it leaves out.** Our rule also asks the previous campaign at 70 % or more. The fiches of 2024 do not exist, so this condition is not in
the figure. With the ministry's rate of 2024 in its place, the figures are up to 12 points higher: what is shown is on the careful side.

Computed from the warehouse by `tenue.py`, so the next campaign replaces it by itself; re-derived by `scripts/redteam_tenue.py`.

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
