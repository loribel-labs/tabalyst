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

## Not translated

Tabalyst, Tabalyst Report, Scan, Insights, Dedup, JSON, CSV, UUID, URL, NFC, Tukey, Pearson,
option names (`--details`), settings (`deep.mode`), file names and commands.
