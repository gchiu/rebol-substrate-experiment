# Classroom release candidate — 20261211-srs9-pilot-06

Status: candidate only; not deployed to the live classroom.
Base: 20261210-srs9-pilot-04, presentation-only changes.

## Identity

build:        20261211-srs9-pilot-06
host.js:      7d6333fc96ccd018a8c3765bb1f6e5855dd1f1c61f00d5625d1485709f39ba53
style.css:    f6544007b6900883a6641cd63e2abdf66c38aa8a0f66c7c2feca93b7c2b8b1c1
student/app.js: 95b593a363f6972dbe7a38fb6880f378c68777cdd8a8959165cfe93b68859a01
version.js:  75354b23fcdbe614d994577a09832c9c59e1438fe2c0c65d0ddbf54875b15dcc
cloud.js:    1fbb8a91717a16fde51e6f5456a8b78c40c8e06f85460c422c4f0d071bd93554 (unchanged)
learner.js:  b768e02394bd1309cd70c76e5e7dfeb49e941ea8fd5cd50303198a8cf7e27333 (unchanged)
scheduler.js: c13fb2863876843d8f271c4a98c70b23406c3dd6b8307e5b920d2f274b8bc9d0 (unchanged)
curriculum:  cdeb90b1c91878a6c98d4dbc6b3b210485ee31e2484c87c4f11cba4295dcfc84 (unchanged)

Full candidate tree on the host:
/var/tmp/glon-card-accounts-stage/candidate-pilot-06/web

Candidate endpoint (temporary, isolated DB copy):
https://160.30.240.168:9467/student/ (outer basic auth canto:test)
The candidate teacher credential is in the mode-0600 file
candidate-pilot-06/private-candidate-teacher.txt on the host; the operator can
relay it. It is not in this bundle.

## What this bundle contains

Changed files from pilot-04 plus all 70 corrected prompt-roles, the updated
tests/tutorial.js, generator/audit tools, and the teacher dashboard filter.
The candidate tree already carries Claude's final tutorial 01d1f17a /
tut-20261211b; tutorial assets are not duplicated in this bundle.

## Dashboard cleanup

The bundle now includes `web/classroom/progress.html` with the active/archived/
all-accounts filter. It must be deployed together with the player so the pilot-06
release does not restore the old 230-row manage table. The live database cleanup
is separate from this presentation file.

## Final tutorial

Claude's final tutorial 01d1f17a / tut-20261211b is installed in the candidate:
36 images, 77.04 s video, 23 cues, TESTED-BUILD.json names pilot-06, and
tests/tutorial.js passes 20/20 after the "Reading the prompt" update.
Deployment installs this player, the final tutorial and the dashboard filter
together, then runs the live tutorial/frame checks and closes G13.
