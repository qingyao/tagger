# -*- coding: utf-8 -*-
"""Quick test of the Python interface; runs under Python 2 and 3.

  python3 tests/test_tagger.py

expected.json was recorded with the Python 2 tagger from before the port
(commit 3773f78). To record it again from another tagger folder:

  python2 tests/test_tagger.py --record <tagger folder>
"""

from __future__ import print_function

import io
import itertools
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
TAGGER = os.path.dirname(HERE)
DATA = os.path.join(TAGGER, "data")
TYPES_TO_TAG = [9606, -26]
STYLES = {1: "background-color: #FB8072; color:black;", 2: "background-color: #FDB462; color:black;", 3: "background-color: #D9D9D9; color:black;", 4: "background-color: #8DD3C7; color:black;"}
TYPES = {1: "x >= 0", 2: "x == -1", 3: "x in (-2, -3)", 4: "x < -3"}
SCRIPT = "<script src=\"reflect.js\" type=\"text/javascript\"></script>\n"

# Written as escapes so that this file reads the same in Python 2 and 3.
ALPHA, BETA, ITALIC_ALPHA, E_ACUTE = u"\u03b1", u"\u03b2", u"\U0001d6fc", u"\u00e9"
DOCUMENTS = {
	"ascii": u"CDK1 and PLK1 bind HDAC6.",
	"greek": u"The " + ALPHA + u"-subunit and CDK1; " + BETA + u"-catenin, PLK1.",
	"accents": u"M" + E_ACUTE + u"ni" + E_ACUTE + u"re disease and CDK1 (r" + E_ACUTE + u"sum" + E_ACUTE + u") PLK1",
	"four_byte": ITALIC_ALPHA + u" = 0.05, CDK1; " + ITALIC_ALPHA + u"PLK1 " + ITALIC_ALPHA + u" PLK1",
	"ends_in_greek": u"Kinase CK2" + ALPHA + u" and GSK3" + BETA,
	"empty": u"",
	"no_match": u"Nothing " + ALPHA + u" here.",
	"html": u"<!DOCTYPE html>\n<html><head><title>CDK1 " + ALPHA + u"</title></head>\n<body class=\"" + BETA + u"\"><p>" + ALPHA + u" CDK1 &amp; <b>PLK1</b></p>\n<a href=\"CDK1\">HDAC6</a></body></html>",
	"reflect": u"<p>" + ALPHA + u" <span onMouseOver=\"startReflectPopupTimer('x')\">CDK1</span> PLK1</p>",
}
# Names that are not in the bundled dictionary: (name, type, identifier).
EXTRA_NAMES = [(u"CK2" + ALPHA, 9606, "ENSP00000217244"), (u"GSK3" + BETA, 9606, "ENSP00000324806"), (u"M" + E_ACUTE + u"ni" + E_ACUTE + u"re disease", -26, "DOID:9849")]


def native(text):
	"""The str type of the running Python, which is what names have to be."""
	return text.encode("utf8") if sys.version_info[0] == 2 else text


def plain(value):
	"""Python 2 returns UTF-8 bytes where Python 3 returns text; record both as text."""
	return value.decode("utf8") if isinstance(value, bytes) else value


RE_ITEM = re.compile("<item>.*?</item>", re.S)


def normalize(call, result):
	"""Sort entries whose order depends on dicts and sets, which differ between Python 2 and 3."""
	if call.startswith("entities_xml"):
		return [RE_ITEM.sub("", result), sorted(RE_ITEM.findall(result))]
	if call.startswith("entities_"):
		return sorted(result.split("\n"))
	if "html" in call:
		lines = []
		for is_entry, group in itertools.groupby(result.split("\n"), lambda line: line.startswith("  <span")):
			lines += sorted(group) if is_entry else group
		return lines
	return result


def record(module, folder):
	"""Return the results of all calls as {call: result}."""
	results = {}
	tagger = module.Tagger(java_script=SCRIPT)
	tagger.set_styles(STYLES, TYPES)
	tagger.load_names(os.path.join(DATA, "test_entities.tsv"), os.path.join(DATA, "test_names.tsv"))
	changelog = os.path.join(folder, "changelog.tsv")
	tagger.load_changelog(changelog)
	for name, entity_type, identifier in EXTRA_NAMES:
		tagger.add_name(native(name), entity_type, identifier)
		results["resolve %r" % identifier] = tagger.resolve_name(native(name))
		results["check %r" % identifier] = [bool(tagger.check_name(native(name), entity_type, identifier)), bool(tagger.check_name(native(name), 1, identifier))]

	for name, text in DOCUMENTS.items():
		document = text.encode("utf8")
		for kind, value in (("bytes", document), ("text", text)):
			call = lambda method: "%s %s %s" % (method, name, kind)
			matches = tagger.get_matches(value, "1", TYPES_TO_TAG)
			results[call("matches")] = matches
			results[call("overlap")] = tagger.get_matches(value, "1", TYPES_TO_TAG, allow_overlap=True, protect_tags=False)
			results[call("matched")] = [plain(value[start:stop+1]) for start, stop, entities in matches]
			for format in ("xml", "tsv", "csv", "ssv"):
				results[call("entities_" + format)] = plain(tagger.get_entities(value, "1", TYPES_TO_TAG, format=format))
			results[call("html")] = plain(tagger.get_html(value, "http://example.org/a.html", TYPES_TO_TAG, basename="reflect", add_events=True, force_important=True))
			results[call("html_classes")] = plain(tagger.get_html(value, None, TYPES_TO_TAG, extra_classes=True))
		results["utf8_coordinates " + name] = tagger.get_matches(document, "1", TYPES_TO_TAG, utf8_coordinates=True)
		results["jsonld " + name] = plain(tagger.get_jsonld(document, "utf-8", "1", None, TYPES_TO_TAG))
		results["jsonld_index " + name] = plain(tagger.get_jsonld(document, "utf-8", None, 0, TYPES_TO_TAG))

	# Block and allow names, for one document and (after five of them) for all.
	name = native(EXTRA_NAMES[0][0])
	document = DOCUMENTS["ends_in_greek"].encode("utf8")
	blocked = lambda: [bool(tagger.is_blocked(name, str(i))) for i in range(7)]
	results["blocked before"] = blocked()
	for i in range(5):
		tagger.block_name(name, str(i))
		results["blocked %d" % i] = blocked()
	tagger.allow_name(name, "2")
	results["blocked after"] = blocked()
	results["matches blocked"] = [tagger.get_matches(document, str(i), TYPES_TO_TAG) for i in range(7)]
	tagger.add_name(name, 9606, EXTRA_NAMES[0][2], "3")
	results["matches document type"] = tagger.get_matches(document, "3", [])

	with io.open(changelog, encoding="utf8") as handle:
		results["changelog"] = [line.split(u"\t", 1)[1] for line in handle]
	reloaded = module.Tagger()
	reloaded.load_changelog(changelog)
	results["reloaded"] = [reloaded.resolve_name(native(n)) for n, _, _ in EXTRA_NAMES] + [bool(reloaded.is_blocked(name, str(i))) for i in range(7)]
	return json.loads(json.dumps(results))


def run(module):
	folder = tempfile.mkdtemp()
	try:
		open(os.path.join(folder, "changelog.tsv"), "w").close()
		return record(module, folder)
	finally:
		shutil.rmtree(folder)


class TaggerTest(unittest.TestCase):

	@classmethod
	def setUpClass(cls):
		sys.path.insert(0, TAGGER)
		import tagger
		cls.module = tagger
		cls.results = run(tagger)

	def test_same_as_python2_tagger(self):
		with io.open(os.path.join(HERE, "expected.json"), encoding="ascii") as handle:
			expected = json.load(handle)
		self.assertEqual(sorted(expected), sorted(self.results))
		for call in sorted(expected):
			name = call.split(" ")[0]
			self.assertEqual(normalize(name, expected[call]), normalize(name, self.results[call]), call)

	def test_positions_select_the_same_text(self):
		for name in DOCUMENTS:
			self.assertEqual(self.results["matched %s bytes" % name], self.results["matched %s text" % name])
		self.assertEqual(self.results["matched ends_in_greek text"], [EXTRA_NAMES[0][0], EXTRA_NAMES[1][0]])

	def test_jsonld_accepts_text(self):
		tagger = self.module.Tagger()
		tagger.load_names(os.path.join(DATA, "test_entities.tsv"), os.path.join(DATA, "test_names.tsv"))
		for text in DOCUMENTS.values():
			self.assertEqual(tagger.get_jsonld(text, "utf-8", "1", None, TYPES_TO_TAG), tagger.get_jsonld(text.encode("utf8"), "utf-8", "1", None, TYPES_TO_TAG))

	def test_invalid_utf8_keeps_byte_positions(self):
		tagger = self.module.Tagger()
		tagger.load_names(os.path.join(DATA, "test_entities.tsv"), os.path.join(DATA, "test_names.tsv"))
		self.assertEqual([m[:2] for m in tagger.get_matches(b"\xff\xfe CDK1 \xe9", "1", TYPES_TO_TAG)], [(3, 6)])

	def test_bytes_document_id(self):
		tagger = self.module.Tagger()
		tagger.load_names(os.path.join(DATA, "test_entities.tsv"), os.path.join(DATA, "test_names.tsv"))
		tagger.block_name("CDK1", "7")
		self.assertEqual(tagger.get_matches(b"CDK1", b"7", TYPES_TO_TAG), [])
		self.assertEqual(len(tagger.get_matches(b"CDK1", b"8", TYPES_TO_TAG)), 1)

	def test_import_as_package(self):
		# Mamba imports the tagger as tagger.tagger, from the folder above it.
		folder = tempfile.mkdtemp()
		try:
			os.symlink(TAGGER, os.path.join(folder, "tagger"))
			code = "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, %r); import tagger.tagger; tagger.tagger.Tagger()" % folder
			import subprocess
			self.assertEqual(subprocess.call([sys.executable, "-c", code], cwd=folder), 0)
		finally:
			shutil.rmtree(folder)


if __name__ == "__main__":
	if len(sys.argv) == 3 and sys.argv[1] == "--record":
		sys.path.insert(0, os.path.abspath(sys.argv[2]))
		import tagger
		print("Recording from", tagger.__file__)
		with open(os.path.join(HERE, "expected.json"), "w") as handle:
			handle.write(json.dumps(run(tagger), indent=1, sort_keys=True, separators=(",", ": ")) + "\n")
	else:
		unittest.main()
