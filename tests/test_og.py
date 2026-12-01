import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("generate_og", ROOT / "scripts" / "generate-og.py")
OG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OG)
OPTIMIZER_SPEC = importlib.util.spec_from_file_location("optimize_og", ROOT / "scripts" / "optimize-og.py")
OPTIMIZER = importlib.util.module_from_spec(OPTIMIZER_SPEC)
OPTIMIZER_SPEC.loader.exec_module(OPTIMIZER)


class OpenGraphBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.public = self.root / "public"
        self.dist = self.root / "dist"
        self.public.mkdir()
        self.dist.mkdir()
        self.config_path = self.public / "config.json"
        (self.public / "catalogo.pdf").write_bytes((ROOT / "public" / "catalogo.pdf").read_bytes())
        self.custom_image("og-image.jpg", "#ee3366")
        (self.dist / "index.html").write_text(
            '<!doctype html><html><head><meta name="description" content="legacy">'
            '<meta property="og:title" content="old"><title>catalogo</title></head></html>',
            encoding="utf-8",
        )
        self.old = (OG.ROOT, OG.PUBLIC, OG.DIST, OG.CONFIG_PATH)
        OG.ROOT, OG.PUBLIC, OG.DIST, OG.CONFIG_PATH = self.root, self.public, self.dist, self.config_path

    def tearDown(self):
        OG.ROOT, OG.PUBLIC, OG.DIST, OG.CONFIG_PATH = self.old
        self.temp.cleanup()

    def test_optimizer_replaces_canonical_and_preserves_source(self):
        source_dir = self.root / "temp-og"
        source_dir.mkdir()
        source = source_dir / "provided-image.png"
        Image.new("RGB", (1731, 909), "#1c58a7").save(source, "PNG")
        target = self.public / "og-image.jpg"
        target.write_bytes(b"previous image")
        old = (OPTIMIZER.ROOT, OPTIMIZER.SOURCE_DIR, OPTIMIZER.PUBLIC_DIR, OPTIMIZER.TARGET)
        OPTIMIZER.ROOT, OPTIMIZER.SOURCE_DIR = self.root, source_dir
        OPTIMIZER.PUBLIC_DIR, OPTIMIZER.TARGET = self.public, target
        try:
            source_bytes = source.read_bytes()
            OPTIMIZER.prepare()
            first_bytes = target.read_bytes()
            OPTIMIZER.prepare()
            self.assertEqual(target.read_bytes(), first_bytes)
            self.assertEqual(source.read_bytes(), source_bytes)
            self.assertLess(len(first_bytes), 200_000)
            with Image.open(target) as image:
                self.assertEqual((image.format, image.mode, image.size), ("JPEG", "RGB", (1200, 630)))
                self.assertTrue(image.info.get("icc_profile"))
        finally:
            OPTIMIZER.ROOT, OPTIMIZER.SOURCE_DIR, OPTIMIZER.PUBLIC_DIR, OPTIMIZER.TARGET = old

    def test_optimizer_keeps_existing_target_if_input_is_missing_or_ambiguous(self):
        source_dir = self.root / "temp-og"
        source_dir.mkdir()
        target = self.public / "og-image.jpg"
        original = b"keep the previous image"
        target.write_bytes(original)
        old = (OPTIMIZER.ROOT, OPTIMIZER.SOURCE_DIR, OPTIMIZER.PUBLIC_DIR, OPTIMIZER.TARGET)
        OPTIMIZER.ROOT, OPTIMIZER.SOURCE_DIR = self.root, source_dir
        OPTIMIZER.PUBLIC_DIR, OPTIMIZER.TARGET = self.public, target
        try:
            with self.assertRaises(FileNotFoundError):
                OPTIMIZER.prepare()
            Image.new("RGB", (100, 100), "red").save(source_dir / "one.png")
            Image.new("RGB", (100, 100), "blue").save(source_dir / "two.png")
            with self.assertRaises(ValueError):
                OPTIMIZER.prepare()
            self.assertEqual(target.read_bytes(), original)
        finally:
            OPTIMIZER.ROOT, OPTIMIZER.SOURCE_DIR, OPTIMIZER.PUBLIC_DIR, OPTIMIZER.TARGET = old

    def custom_image(self, name, fill):
        Image.new("RGB", (420, 300), fill).save(self.public / name, "JPEG")

    def configure(self, mode, image="/og-image.jpg", cover=""):
        config = {
            "pdf": "/catalogo.pdf",
            "social": {
                "enabled": True, "siteUrl": "https://catalogo.test", "mode": mode,
                "title": "Ofertas & <catálogo>", "description": "Una descripción",
                "siteName": "Catálogo", "image": image, "cover": cover,
                "imageAlt": "Portada", "headline": "OFERTAS", "tagline": "Ahorro",
                "cta": "VER", "logos": [], "backgroundColor": "#151515",
                "accentColor": "#F8C34E", "locale": "es_UY",
            },
        }
        self.config_path.write_text(json.dumps(config), encoding="utf-8")

    def run_build_generator(self):
        with patch.dict("os.environ", {"URL": "", "DEPLOY_PRIME_URL": ""}):
            OG.main()
        return (self.dist / "index.html").read_text(encoding="utf-8")

    def test_auto_uses_custom_and_hash_is_stable(self):
        self.configure("auto")
        html = self.run_build_generator()
        first = next(self.dist.glob("og-image-*.jpg"))
        same_bytes = first.read_bytes()
        self.assertEqual(self.run_build_generator().count("og:image\""), 1)
        self.assertEqual(first.read_bytes(), same_bytes)
        self.assertIn("https://catalogo.test/" + first.name, html)
        with Image.open(first) as image:
            self.assertEqual(image.size, (1200, 630))
        self.assertLess(first.stat().st_size, 200_000)

    def test_generated_hash_tracks_cover_content(self):
        self.configure("generated")
        self.run_build_generator()
        first_name = next(self.dist.glob("og-image-*.jpg")).name
        self.assertEqual(self.run_build_generator().count("og:image\""), 1)
        self.assertEqual(next(self.dist.glob("og-image-*.jpg")).name, first_name)
        (self.dist / first_name).unlink()
        self.custom_image("alternate.jpg", "#21aa88")
        self.configure("generated", cover="/alternate.jpg")
        self.run_build_generator()
        second_name = next(self.dist.glob("og-image-*.jpg")).name
        self.assertNotEqual(first_name, second_name)
        with Image.open(self.dist / second_name) as image:
            self.assertEqual(image.size, (1200, 630))

    def test_manual_missing_image_omits_image_tags(self):
        self.configure("manual", image="/missing.jpg")
        html = self.run_build_generator()
        self.assertNotIn("og:image", html)
        self.assertNotIn('name="twitter:image"', html)
        self.assertIn("og:url", html)

    def test_manual_escapes_config_and_emits_unique_tags(self):
        self.configure("manual")
        html = self.run_build_generator()
        self.assertIn("Ofertas &amp; &lt;catálogo&gt;", html)
        self.assertEqual(html.count('property="og:title"'), 1)
        self.assertEqual(html.count('rel="canonical"'), 1)


if __name__ == "__main__":
    unittest.main()
