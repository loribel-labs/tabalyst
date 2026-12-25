# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The sentences of the diagnostics a scan raises when it reaches a limit of its settings.

The scan writes them in English, since it runs outside any page. The Report writes the same
sentence again from the code and the figures when it prints one, so that its words follow the
language of the page (contract ``docs/dev/report/i18n.md`` 4). A figure is a setting, shown
as it is written in the configuration file, never grouped by thousands.
"""

from __future__ import annotations

from tabalyst.i18n import N_, gettext

LIMIT_TEXTS = {
    "field_limit": N_(
        "More than {max_fields} field paths: later paths are not tracked and their "
        "observations are counted in structure.untracked_observations. Raise "
        "limits.max_fields to track them."
    ),
    "depth_limit": N_(
        "Content deeper than {max_depth} levels was not analyzed and is counted in "
        "structure.depth_truncated_observations. Raise limits.max_depth to analyze it."
    ),
    "global_budget": N_(
        "More than {max_tracked_values} distinct values were stored for the whole scan: "
        "the largest frequency tables were released and their table-based measures are "
        "limited with reason global_budget. Raise limits.max_tracked_values to keep them."
    ),
    "sample_budget": N_(
        "The samples of {count} fields were cut to fit limits.max_sample_memory "
        "({max_sample_memory} bytes): their sample is smaller than the size asked for and "
        "its KMV estimate less precise. Raise limits.max_sample_memory to keep them."
    ),
    "record_budget": N_(
        "More than {max_tracked_records} distinct records were stored for duplicate "
        "detection: later records were compared with the stored ones only, so duplicate "
        "counts are lower bounds with reason record_budget. Raise "
        "limits.max_tracked_records to count them exactly."
    ),
    "measures_limited": N_(
        "Some measures of {field} are limited: {measures}. The status of each measure "
        "gives its reason."
    ),
}


def english_limit_text(code: str, **figures: object) -> str:
    """The sentence the scan stores for the diagnostic ``code``: always English."""
    return LIMIT_TEXTS[code].format(**figures)


def limit_text(code: str, **figures: object) -> str:
    """The same sentence in the language of the page being rendered."""
    return gettext(LIMIT_TEXTS[code]).format(**figures)
