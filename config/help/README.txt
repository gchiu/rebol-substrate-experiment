config/help -- explanatory text for make menuconfig (GPK-2 C6)

Documentation only: the validator (scripts/glon-config.sh) never reads these
files, and nothing here decides a verdict.  One file per catalogue entry
(target-, profile-, option-, library-, dep-), topics (topic-), the HTTPS
warning (warning-https.txt) and the informational presets (preset-).

Format of an item or topic file:
  line 1         the one-line help (shown in checklists and lists)
  line 2         empty
  then           the full help, plain text
  "Limitations:" optional last section: "- " lines that the Review screen
                 collects for every selected item
A preset- file starts with "state: needs integration" and then the format
above: it describes something that cannot be built through the menu yet.
tests/config/help_test.sh requires a file for every catalogue entry.
