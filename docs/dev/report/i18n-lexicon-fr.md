# French words of the report

The words the French translation uses, so that one English term always has the same
French one (2026-12-23). Maintainer documentation, never published. Contract:
`docs/dev/report/i18n.md`.

Status: every term of this lexicon was accepted by the maintainer at gate 0 (review of lot 0).
A term added later is proposed here and reviewed with the lot that needs it.

## Rules of writing

- International French, « vous », present tense, short sentences.
- « courriel », not « e-mail ». No English term when a common French one exists.
- French quotation marks with no-break spaces, no-break space before `:`, `;`, `?`, `!`
  and `%`. No em dash.
- Titles take a capital on the first word only.
- A count agrees in number, zero is singular: « 0 colonne », « 2 colonnes ».
- An interpretation keeps its caution: « peut », « probablement ».
- An Error is « une erreur », an Issue « un point à vérifier »: the second is never called an
  error.
- Stay in French when speaking of the reader's data: « vos données », « votre fichier ».

## Structure of the report

| English | French | |
| --- | --- | --- |
| Understand data | Comprendre les données | |
| Data quality | Qualité des données | |
| Detailed analysis | Analyse détaillée | |
| Technical reference | Référence technique | |
| Dataset overview | Vue d'ensemble | |
| Dataset composition | Composition du jeu de données | |
| Highlights, Data highlights | Faits marquants | V |
| Key distributions | Distributions principales | |
| Column overview | Aperçu des colonnes | |
| Data preview | Aperçu des données | |
| Quality overview | Bilan de qualité | |
| Column quality | Qualité par colonne | |
| Observations | Observations | |
| By theme | Par thème | |
| Where to start | Par où commencer | V |
| Worth a question | À clarifier | V |
| In this file | Dans ce fichier | |
| JSON structure | Structure du JSON | |
| Transformations | Transformations | |
| Numeric analysis | Analyse des nombres | |
| Date analysis | Analyse des dates | |
| String analysis | Analyse des textes | |
| Detectors and formats | Détecteurs et formats | |
| Patterns | Formes | V |
| Relationships | Relations | |
| Insights (section of the report) | Analyses | V |
| Second pass | Seconde lecture | |
| Limits and diagnostics | Limites et diagnostics | |
| Analysis settings | Réglages de l'analyse | |
| Glossary | Glossaire | |

## Data

| English | French | |
| --- | --- | --- |
| Dataset | Jeu de données | V |
| Record | Enregistrement | V |
| Row | Ligne | |
| Column, field | Colonne, champ | |
| Cell | Cellule | |
| Value | Valeur | |
| Missing value, blank | Valeur manquante, cellule vide | V |
| Completeness | Taux de remplissage | |
| Distinct values | Valeurs distinctes | |
| Occurrence | Occurrence | |
| Frequency | Fréquence | |
| Duplicate record | Enregistrement en double | |
| Exact copy | Copie exacte | |
| Key, record identifier | Clé, identifiant de l'enregistrement | |
| Sample | Échantillon | |
| Source | Source | |

## Quality

| English | French | |
| --- | --- | --- |
| Error | Erreur | V |
| Issue | Point à vérifier | V |
| Finding | Constat | V |
| Remark, Info | Remarque | V |
| Confirmed issue | Problème confirmé | |
| Candidate anomaly | Anomalie possible | |
| Check | Contrôle | |
| Fix, Decide, Clean, Check (levels) | Corriger, Décider, Nettoyer, Vérifier | |
| None detected | Rien détecté | |
| Not assessed | Non évalué | |
| Partially assessed | Évalué en partie | |
| Not applicable | Sans objet | |
| Assessment failed | Évaluation échouée | |
| Invalid date | Date invalide | |
| Ambiguous date, number | Date ambiguë, nombre ambigu | |
| Type mismatch | Valeur hors du type | |
| Mixed types | Types mélangés | |
| Spelling variants | Variantes d'écriture | |
| Minority pattern, length | Forme rare, longueur rare | |
| ID repetitions | Répétitions de l'identifiant | |
| Surrounding whitespace | Espaces avant ou après le texte | |
| Repeated whitespace | Espaces répétés | |

## Themes and uses

Accepted by the maintainer on 2026-12-31. Read in a context of their own (`theme`, `use`).

| English | French | |
| --- | --- | --- |
| Completeness (theme) | Complétude | V |
| Uniqueness | Unicité | V |
| Validity | Validité | V |
| Consistency | Cohérence | V |
| Rare values | Valeurs rares | V |
| Identify, Group, Measure | Identifier, Regrouper, Mesurer | V |
| Place in time, Describe | Situer dans le temps, Décrire | V |

## Accuracy

| English | French | |
| --- | --- | --- |
| Accuracy | Précision | |
| Exact | Exact | |
| Estimated, est. | Estimé, est. | |
| Sample | Échantillon | |
| At least | Au moins | |
| Not computed | Non calculé | |
| Fingerprint | Empreinte | |
| Limited | Limité | |

## Families and types

| English | French | |
| --- | --- | --- |
| Identifier, ID | Identifiant | V |
| Unique ID | Identifiant unique | V |
| Categorical, category | Catégorie | |
| Enum | Liste de valeurs | V |
| Boolean | Oui/non | |
| Constant | Constante | |
| Numeric | Nombre | |
| Numeric (entry of the menu, `pgettext('menu', ...)`) | Nombres | |
| Integer | Entier | |
| Number | Nombre décimal | |
| Currency | Montant | |
| Currency (header of the markers of a column, `pgettext('marker', ...)`) | Devise | |
| Percentage | Pourcentage | |
| Quantity | Quantité | |
| Temporal | Date et heure | |
| Date, Datetime, Time | Date, Date et heure, Heure | |
| Contact, Email, Phone | Contact, Courriel, Téléphone | |
| Geographic, Postal code | Lieu, Code postal | |
| Web / Network, URL, IP address, UUID | Web et réseau, URL, Adresse IP, UUID | |
| Text | Texte | |
| Very short string | Texte très court | |
| Short string | Texte court | V |
| Medium string | Texte moyen | |
| Long string | Texte long | |
| Very long string | Texte très long | |
| Mixed, Empty, Unknown | Mélangé, Vide, Inconnu | |

## Figures

| English | French | |
| --- | --- | --- |
| Mean, average | Moyenne | |
| Median, middle value | Médiane, valeur du milieu | |
| Minimum, Maximum, Range | Minimum, Maximum, Étendue | |
| Quartiles | Quartiles | |
| Standard deviation | Écart type | |
| Outlier | Valeur extrême | |
| Skewness, Excess kurtosis | Asymétrie, Aplatissement | |
| Share | Part | |
| Count | Nombre | |
| Baseline, Lift | Référence, Gain | |
| pp (percentage points) | pts | |
| Purity | Pureté | |
| Strength: negligible, weak, moderate, strong | Force : négligeable, faible, modérée, forte | |
| Functional dependency | Dépendance fonctionnelle | |
| 1-1 equivalence | Équivalence un à un | |
| Correlation | Corrélation | |
| Cramér's V | V de Cramér | |
| Salience | Intérêt | |

## Compare

Added with the translation of the pages of Compare (2026-12-25), to be reviewed by the maintainer.

| English | French | |
| --- | --- | --- |
| Reference, compared file, starting file | Référence, fichier comparé, fichier de départ | |
| Deleted, added, modified, unchanged rows | Lignes supprimées, ajoutées, modifiées, inchangées | |
| Matched rows, alignment | Lignes appariées, appariement | |
| Rows left out | Lignes écartées | |
| Key column, repeated keys | Colonne clé, clés répétées | |
| Exact copy, conflict | Copie exacte, conflit | |
| Difference, different value | Différence, valeur différente | |
| Nature of a difference | Nature d'une différence | |
| Repeated change, distinct change | Changement répété, changement distinct | |
| Emptied, Filled | Valeur vidée, Valeur remplie | |
| Spaces, Letter case, Accents, Punctuation | Espaces, Casse, Accents, Ponctuation | |
| Same number, Same date | Même nombre, Même date | |
| Other number, Other date, Other text | Autre nombre, Autre date, Autre texte | |
| Ambiguous number, Ambiguous date | Nombre ambigu, Date ambiguë | |
| Leading zeros, Type changed | Zéros au début, Type changé | |
| At the start, since the start | Au départ, depuis le départ | |
| Repaired, Not touched | Réparée, Non touchée | |
| Changed, still different | Changée, toujours différente | |
| New difference | Nouvelle différence | |
| Reformatted date | Date reformatée | La même date, dans un autre format. |
| Repaired within tolerance | Réparée dans la tolérance | Un nombre assez proche de la référence, pas son texte exact. |
| Ignored column | Colonne ignorée | |
| Tolerance, within the tolerance | Tolérance, dans la tolérance | |
| Gap, largest gap | Écart, plus grand écart | |
| Increases, decreases | Hausses, baisses | Les écarts entre deux nombres. |
| Later dates, earlier dates | Dates plus tardives, plus anciennes | |
| Probable key changes | Clés probablement modifiées | Jamais « clés modifiées » seul : c’est un signalement. |
| Clue, same content, same key rewritten | Indice, même contenu, même clé réécrite | |
| Undecided (rows) | Non départagées | Plusieurs lignes conviennent, ou les indices se contredisent. |
| Emptied since the start | Vidées depuis le départ | |
| Duplicate, duplicates removed | Doublon, doublons supprimés | Une ligne qui répète une clé plus souvent que la référence. |
| Lost, restored, still missing rows | Lignes perdues, rétablies, toujours absentes | |
| Slice (of a file) | Tranche | |
| Heat map | Carte de chaleur | |
| Side by side, ranking | Côte à côte, classement | |
| Column added, removed, changed | Colonne ajoutée, retirée, changée | |
| Without a change found | Sans changement trouvé | |
| Range of numbers, range of dates | Étendue des nombres, étendue des dates | |
| New values, values gone | Valeurs nouvelles, valeurs disparues | |
| Not verifiable | Non vérifiable | |
| Distribution shift | Écart de distribution | La part des valeurs à changer d’intervalle ; jamais « dérive », qui juge. |
| Interval | Intervalle | |

## Not translated

Tabalyst, Tabalyst Report, Scan, Insights, Dedup, Compare, JSON, CSV, UUID, URL, NFC, Tukey, Pearson,
option names (`--details`), settings (`deep.mode`), file names and commands.
