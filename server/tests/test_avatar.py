"""Profile photo upload: decoding, re-encoding and rejection of bad files (Pillow)."""
import unittest
from io import BytesIO

from PIL import Image
from support import Account, main


def image_bytes(fmt, size=(800, 600), mode="RGB"):
    buffer = BytesIO()
    color = {"RGBA": (200, 30, 30, 128), "RGB": (200, 30, 30), "L": 120}[mode]
    Image.new(mode, size, color).save(buffer, format=fmt)
    return buffer.getvalue()


class AvatarUploadTest(unittest.TestCase):
    def upload(self, account, content, name="photo.png", mime="image/png"):
        return account.post("/api/profile/avatar", files={"file": (name, content, mime)})

    def test_valid_images_are_resized_and_stored_as_jpeg(self):
        account = Account()
        for fmt, mode in (("PNG", "RGBA"), ("JPEG", "RGB"), ("WEBP", "RGB")):
            with self.subTest(fmt=fmt):
                response = self.upload(account, image_bytes(fmt, mode=mode))
                self.assertEqual(response.status_code, 200, response.text)
                avatar_url = response.json()["avatar_url"]
                self.assertTrue(avatar_url.startswith("/uploads/avatar-"))
                stored = main.UPLOAD_DIR / avatar_url.removeprefix("/uploads/")
                with Image.open(stored) as saved:
                    self.assertEqual(saved.format, "JPEG")
                    self.assertEqual(saved.mode, "RGB")
                    self.assertEqual(saved.size, (512, 384))

    def test_replacing_the_photo_removes_the_old_file(self):
        account = Account()
        first = self.upload(account, image_bytes("PNG")).json()["avatar_url"]
        self.upload(account, image_bytes("PNG"))
        self.assertFalse((main.UPLOAD_DIR / first.removeprefix("/uploads/")).exists())

    def test_non_image_is_refused(self):
        response = self.upload(Account(), b"not an image at all", name="x.png")
        self.assertEqual(response.status_code, 415)

    def test_unsupported_format_is_refused(self):
        response = self.upload(Account(), image_bytes("GIF"), name="x.gif", mime="image/gif")
        self.assertEqual(response.status_code, 415)

    def test_too_many_pixels_is_refused(self):
        response = self.upload(Account(), image_bytes("PNG", size=(5000, 4001), mode="L"))
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
