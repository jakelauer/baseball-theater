"""Make an adversarial-check assignment: python3 lab/mkadv.py <name> "<targets>" < specifics-on-stdin"""
import sys, pathlib
d = pathlib.Path(__file__).parent / "assignments"
t = (d / "ADV_TEMPLATE.md").read_text().replace("TARGETS", sys.argv[2]).replace("SPECIFIC", sys.stdin.read())
(d / f"{sys.argv[1]}.md").write_text(t)
