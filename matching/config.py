
"""Match score rules.

A skill only counts when proven by at least one linked project.
Required skills contribute 70% and preferred skills 30%.
If only one group exists, it uses the full score scale.
"""

EVIDENCE_VALUE = 1.0
LISTED_VALUE = 0.0
REQUIRED_SHARE = 0.7
PREFERRED_SHARE = 0.3
STRONG_FROM = 70
PARTIAL_FROM = 40
