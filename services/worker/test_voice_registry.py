import json
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from voice_registry import resolve_voice

class VoiceTests(unittest.TestCase):
    def test_language_requires_verified_named_assignment(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project, actor = str(uuid4()), str(uuid4())
            (root / "actor.onnx").touch()
            (root / "actor.onnx.json").touch()
            registry = root / "registry.json"
            def assign(value):
                registry.write_text(json.dumps({project:{actor:value}}))
            assign({"model":"actor.onnx","languages":["Nigerian Pidgin"]})
            self.assertEqual(resolve_voice(registry,root,project,actor,"nigerian pidgin"),root / "actor.onnx")
            with self.assertRaisesRegex(ValueError,"requested language"):
                resolve_voice(registry,root,project,actor,"French")
            assign("actor.onnx")
            self.assertEqual(resolve_voice(registry,root,project,actor),root / "actor.onnx")
            with self.assertRaisesRegex(ValueError,"requested language"):
                resolve_voice(registry,root,project,actor,"Nigerian Pidgin")
