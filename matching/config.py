"""Match score rules. Change the numbers here when the client confirms different rules.

Skill value:   a skill proven by a project counts EVIDENCE_VALUE,
               a skill that is only listed on the profile counts LISTED_VALUE,
               a missing skill counts 0.
Group shares:  required skills make up REQUIRED_SHARE of the score and preferred skills
               make up PREFERRED_SHARE. If an opening has only one group, that group is 100%.
Labels:        STRONG_FROM and above is "Strong match", PARTIAL_FROM and above is "Partial match".
"""

EVIDENCE_VALUE = 1.0
LISTED_VALUE = 0.5
REQUIRED_SHARE = 0.7
PREFERRED_SHARE = 0.3
STRONG_FROM = 70
PARTIAL_FROM = 40
