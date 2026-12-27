"""Let the SonarCloud api module resolve coverage paths written relative to the repository root.

coverage.xml lists files as api/app.py. The scanner indexes api/ as its own
module, so those paths do not match app.py inside that module and every api
file is reported with 0% coverage. Duplicating each api entry without the
api/ prefix lets the module resolve it; the root module keeps the originals.
"""

import copy
import sys
import xml.etree.ElementTree as ET

PREFIX = "api/"


def main(path):
    tree = ET.parse(path)
    added = 0
    for classes in tree.getroot().iter("classes"):
        existing = {cls.get("filename") for cls in classes}
        for cls in list(classes):
            filename = cls.get("filename", "")
            stripped = filename[len(PREFIX):]
            if filename.startswith(PREFIX) and stripped not in existing:
                duplicate = copy.deepcopy(cls)
                duplicate.set("filename", stripped)
                classes.append(duplicate)
                added += 1
    tree.write(path, encoding="utf-8", xml_declaration=True)
    print(f"Added {added} api-relative coverage entries to {path}")


if __name__ == "__main__":
    main(sys.argv[1])
